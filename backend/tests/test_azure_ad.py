"""Checks the copied azure_ad module works in your backend. No database, no real Microsoft.

Run from the backend folder:   pytest tests/test_azure_ad.py -q      (or: uv run pytest ...)
"""
import time
from urllib.parse import parse_qs, urlparse

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

import azure_ad.router as az
from azure_ad import AzureADConfig, AzureLoginError, MemoryTicketStore, create_azure_ad_router
from azure_ad.signing import sign, unsign

TENANT = "11111111-2222-3333-4444-555555555555"
FRONT = "http://front.test/login/azure"
CFG = AzureADConfig(tenant_id=TENANT, client_id="client", client_secret="secret",
                    redirect_uri="http://api.test/auth/azure/callback", frontend_callback_url=FRONT,
                    signing_secret="test-secret")
USERS = {"asha@contoso.com": "user-1"}   # pretend database: email -> user id


class FakeMicrosoft:
    claims: dict = {}

    def initiate_auth_code_flow(self, scopes, redirect_uri=None, **kw):
        return {"state": "st", "nonce": "n", "code_verifier": "v", "redirect_uri": redirect_uri,
                "scope": scopes, "auth_uri": "https://login.microsoftonline.com/t/authorize?state=st"}

    def acquire_token_by_auth_code_flow(self, flow, params):
        if params.get("state") != flow["state"]:
            raise ValueError("state mismatch")
        return {"id_token_claims": self.claims}


@pytest.fixture
def http(monkeypatch):
    fake = FakeMicrosoft()

    async def app_for(cfg):
        return fake
    monkeypatch.setattr(az, "_app_for", app_for)

    async def resolve_user(db, user):
        if user.email not in USERS:
            raise AzureLoginError("no_account", "No account")
        return USERS[user.email]

    async def login_response(db, user_id):
        return {"access_token": f"token-for-{user_id}"}

    app = FastAPI()
    app.include_router(create_azure_ad_router(resolve_user=resolve_user, login_response=login_response,
                                              config_loader=lambda: CFG, ticket_store=MemoryTicketStore()))
    client = TestClient(app, follow_redirects=False)
    client.fake = fake
    return client


def sign_in(http, email, tid=TENANT):
    http.fake.claims = {"oid": "oid-1", "tid": tid, "preferred_username": email, "name": "Asha"}
    r = http.get("/auth/azure/login", params={"next": "/home"})
    assert r.status_code == 302 and r.headers["location"].startswith("https://login.microsoftonline.com/")
    cookie = r.cookies.get("azure_ad_flow")
    r = http.get("/auth/azure/callback", params={"code": "c", "state": "st"},
                 headers={"Cookie": f"azure_ad_flow={cookie}"})
    assert r.status_code == 302 and r.headers["location"].startswith(FRONT + "#")
    return {k: v[0] for k, v in parse_qs(urlparse(r.headers["location"]).fragment).items()}


def test_status_reports_enabled(http):
    assert http.get("/auth/azure/status").json() == {"enabled": True}


def test_full_sign_in_and_ticket_is_single_use(http):
    frag = sign_in(http, "asha@contoso.com")
    assert frag["next"] == "/home"
    first = http.post("/auth/azure/exchange", json={"ticket": frag["ticket"]})
    assert first.status_code == 200 and first.json() == {"access_token": "token-for-user-1"}
    assert http.post("/auth/azure/exchange", json={"ticket": frag["ticket"]}).status_code == 401


def test_unknown_user_and_other_tenant_are_refused(http):
    assert sign_in(http, "stranger@contoso.com")["error"] == "no_account"
    assert sign_in(http, "asha@contoso.com", tid="99999999-0000-0000-0000-000000000000")["error"] == "wrong_tenant"


def test_callback_without_cookie_is_refused(http):
    r = http.get("/auth/azure/callback", params={"code": "c", "state": "st"})
    assert "error=session_expired" in r.headers["location"]


def test_signed_values_cannot_be_forged_or_reused_after_expiry(monkeypatch):
    tok = sign({"uid": "u"}, "k", "ticket")
    assert unsign(tok, "k", "ticket", 60) == {"uid": "u"}
    assert unsign(tok, "wrong-key", "ticket", 60) is None
    assert unsign(tok, "k", "flow", 60) is None
    now = time.time()
    monkeypatch.setattr(time, "time", lambda: now + 61)
    assert unsign(tok, "k", "ticket", 60) is None


def test_next_cannot_redirect_to_another_site():
    assert az._safe_next("/dashboard") == "/dashboard"
    assert az._safe_next("//evil.com") == az._safe_next("https://evil.com") == ""
