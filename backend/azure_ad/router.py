"""FastAPI router: "Sign in with Microsoft" via the OIDC Authorization Code flow (+PKCE) with MSAL.

    GET  <prefix>/status    -> {"enabled": bool}            frontend shows the button only when true
    GET  <prefix>/login     -> 302 to Microsoft              ?next=/path (relative only) survives the round trip
    GET  <prefix>/callback  -> 302 to the frontend page      #ticket=...&next=...  or  #error=code&message=...
    POST <prefix>/exchange  -> {"ticket": "..."}             returns whatever your login_response() returns

The client secret and Microsoft's tokens never reach the browser: the browser only ever holds a
signed state cookie (10 min) and a signed one-time ticket (2 min) carrying your app's user id.
"""
import asyncio
import inspect
import logging
import secrets
from dataclasses import dataclass, field
from functools import lru_cache
from typing import Any, Awaitable, Callable
from urllib.parse import urlencode

import msal
from fastapi import APIRouter, Depends, HTTPException, Request
from fastapi.responses import RedirectResponse
from pydantic import BaseModel

from .config import AzureADConfig, load_config
from .signing import sign, unsign
from .tickets import MemoryTicketStore, TicketStore

logger = logging.getLogger("azure_ad")

FLOW_MAX_AGE = 600   # seconds the user has to finish the Microsoft sign-in page
TICKET_MAX_AGE = 120  # seconds the frontend has to exchange the ticket


@dataclass(frozen=True)
class AzureADUser:
    """The signed-in Microsoft identity (from the validated ID token)."""
    oid: str                  # stable object id of the user in the tenant — best key to store
    tenant_id: str
    email: str                # lowercased `email`, else `preferred_username` (UPN); may be ""
    name: str
    claims: dict = field(default_factory=dict, repr=False)


class AzureLoginError(Exception):
    """Raise from resolve_user() to refuse a sign-in; `message` is shown to the user."""

    def __init__(self, code: str, message: str):
        super().__init__(message)
        self.code, self.message = code, message


ResolveUser = Callable[[Any, AzureADUser], Awaitable[str]]
LoginResponse = Callable[[Any, str], Awaitable[dict]]


class _NoStoreCache(msal.TokenCache):
    """We only need the ID token once; MSAL's default cache would keep every user's tokens in RAM."""

    def add(self, event, **kwargs):  # noqa: D401
        return None


@lru_cache(maxsize=4)
def _msal_app(client_id: str, client_secret: str, authority: str) -> msal.ConfidentialClientApplication:
    # Construction fetches the tenant's OpenID metadata (network): cached per config.
    return msal.ConfidentialClientApplication(
        client_id, client_credential=client_secret, authority=authority, token_cache=_NoStoreCache())


async def _app_for(cfg: AzureADConfig) -> msal.ConfidentialClientApplication:
    return await asyncio.to_thread(_msal_app, cfg.client_id, cfg.client_secret, cfg.authority)


def _safe_next(next_path: str | None) -> str:
    """Only same-site relative paths — never an open redirect."""
    if not next_path or not next_path.startswith("/") or next_path.startswith("//") or "\\" in next_path:
        return ""
    return next_path[:512]


def _user_from_claims(claims: dict) -> AzureADUser:
    email = (claims.get("email") or claims.get("preferred_username") or claims.get("upn") or "").strip().lower()
    return AzureADUser(oid=claims.get("oid", ""), tenant_id=claims.get("tid", ""), email=email,
                       name=(claims.get("name") or "").strip(), claims=claims)


async def _no_db() -> None:
    return None


def create_azure_ad_router(
    *,
    resolve_user: ResolveUser,
    login_response: LoginResponse,
    db_dependency: Callable | None = None,
    prefix: str = "/auth/azure",
    cookie_name: str = "azure_ad_flow",
    config_loader: Callable[[], AzureADConfig] = load_config,
    ticket_store: TicketStore | None = None,
) -> APIRouter:
    """resolve_user(db, AzureADUser) -> your user id (str); raise AzureLoginError to refuse.
    login_response(db, user_id) -> the JSON your frontend stores (e.g. {"token":..., "user":...}).
    db_dependency: a FastAPI dependency (e.g. get_db) whose value is passed as `db`; commit
    inside resolve_user if it creates rows.
    ticket_store: makes tickets single-use. Pass RedisTicketStore(...) when the API runs more
    than one process; the default MemoryTicketStore only covers a single process."""
    router = APIRouter(prefix=prefix, tags=["auth: azure ad"])
    db_dep = db_dependency or _no_db
    store = ticket_store or MemoryTicketStore()

    def _cfg() -> AzureADConfig:
        cfg = config_loader()
        if not cfg.enabled:
            raise HTTPException(status_code=404, detail="Microsoft sign-in is not configured")
        return cfg

    def _to_frontend(cfg: AzureADConfig, **params: str) -> RedirectResponse:
        resp = RedirectResponse(f"{cfg.frontend_callback_url}#{urlencode(params)}", status_code=302)
        resp.delete_cookie(cookie_name, path="/")
        return resp

    def _fail(cfg: AzureADConfig, code: str, message: str) -> RedirectResponse:
        return _to_frontend(cfg, error=code, message=message)

    @router.get("/status")
    async def status():
        return {"enabled": config_loader().enabled}

    @router.get("/login")
    async def login(next: str | None = None, login_hint: str | None = None):
        cfg = _cfg()
        app = await _app_for(cfg)
        flow = app.initiate_auth_code_flow(
            list(cfg.scopes), redirect_uri=cfg.redirect_uri, prompt="select_account", login_hint=login_hint or None)
        resp = RedirectResponse(flow["auth_uri"], status_code=302)
        resp.set_cookie(
            cookie_name, sign({"flow": flow, "next": _safe_next(next)}, cfg.signing_secret, "flow"),
            max_age=FLOW_MAX_AGE, httponly=True, samesite="lax", path="/",
            secure=cfg.redirect_uri.lower().startswith("https://"))
        return resp

    @router.get("/callback")
    async def callback(request: Request, db=Depends(db_dep)):
        cfg = _cfg()
        state = unsign(request.cookies.get(cookie_name), cfg.signing_secret, "flow", FLOW_MAX_AGE)
        if not state:
            return _fail(cfg, "session_expired", "The sign-in took too long or cookies are blocked. Please try again.")
        params = dict(request.query_params)
        if "error" in params:
            logger.info("azure_ad: Microsoft returned %s: %s", params.get("error"), params.get("error_description"))
            msg = "Sign-in was cancelled." if params["error"] == "access_denied" else "Microsoft could not sign you in."
            return _fail(cfg, params["error"], msg)

        app = await _app_for(cfg)
        try:
            result = await asyncio.to_thread(app.acquire_token_by_auth_code_flow, state["flow"], params)
        except ValueError:  # state mismatch / replayed or forged response
            return _fail(cfg, "state_mismatch", "The sign-in response did not match this browser. Please try again.")
        if "error" in result or "id_token_claims" not in result:
            logger.warning("azure_ad: token redemption failed: %s %s", result.get("error"), result.get("error_description"))
            return _fail(cfg, "token_error", "Microsoft sign-in failed. Please try again.")

        user = _user_from_claims(result["id_token_claims"])
        if cfg.tenant_is_guid and user.tenant_id.lower() != cfg.tenant_id.lower():
            return _fail(cfg, "wrong_tenant", "This Microsoft account is not from the allowed organization.")
        try:
            user_id = await resolve_user(db, user)
        except AzureLoginError as e:
            return _fail(cfg, e.code, e.message)

        ticket = sign({"uid": str(user_id), "jti": secrets.token_urlsafe(16)}, cfg.signing_secret, "ticket")
        return _to_frontend(cfg, ticket=ticket, next=state.get("next") or "")

    class _Exchange(BaseModel):
        ticket: str

    @router.post("/exchange")
    async def exchange(body: _Exchange, db=Depends(db_dep)):
        cfg = _cfg()
        data = unsign(body.ticket, cfg.signing_secret, "ticket", TICKET_MAX_AGE)
        if not data or not data.get("uid") or not data.get("jti"):
            raise HTTPException(status_code=401, detail="Sign-in link expired. Please sign in again.")
        if not await store.claim(data["jti"], TICKET_MAX_AGE):
            raise HTTPException(status_code=401, detail="This sign-in link was already used. Please sign in again.")
        out = login_response(db, data["uid"])
        return await out if inspect.isawaitable(out) else out

    return router
