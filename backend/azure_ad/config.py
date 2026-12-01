"""Settings for the Azure AD (Microsoft Entra ID) sign-in template — all from environment variables.

Read on every request (cheap), so a changed .env only needs a process restart and tests can
monkeypatch os.environ.
"""
import os
import re
from dataclasses import dataclass

_GUID = re.compile(r"^[0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{12}$")


@dataclass(frozen=True)
class AzureADConfig:
    tenant_id: str               # Directory (tenant) ID — a GUID; only this tenant's users can sign in
    client_id: str               # Application (client) ID of the app registration
    client_secret: str           # Client secret VALUE (not its ID)
    redirect_uri: str            # this API's <prefix>/callback, exactly as registered in Entra
    frontend_callback_url: str   # frontend page that finishes sign-in (reads the #ticket)
    signing_secret: str          # HMAC key for the state cookie + ticket
    scopes: tuple[str, ...] = ()  # sign-in only: MSAL adds openid/profile/offline_access itself
    authority_host: str = "https://login.microsoftonline.com"

    @property
    def enabled(self) -> bool:
        return all((self.tenant_id, self.client_id, self.client_secret, self.redirect_uri,
                    self.frontend_callback_url, self.signing_secret))

    @property
    def authority(self) -> str:
        return f"{self.authority_host.rstrip('/')}/{self.tenant_id}"

    @property
    def tenant_is_guid(self) -> bool:
        return bool(_GUID.match(self.tenant_id))


def _env(key: str, default: str = "") -> str:
    return os.environ.get(key, default).strip()


def load_config() -> AzureADConfig:
    return AzureADConfig(
        tenant_id=_env("AZURE_AD_TENANT_ID"),
        client_id=_env("AZURE_AD_CLIENT_ID"),
        client_secret=_env("AZURE_AD_CLIENT_SECRET"),
        redirect_uri=_env("AZURE_AD_REDIRECT_URI"),
        frontend_callback_url=_env("AZURE_AD_FRONTEND_CALLBACK_URL"),
        # Falls back to the app's own SECRET_KEY so most apps need no extra secret.
        signing_secret=_env("AZURE_AD_SIGNING_SECRET") or _env("SECRET_KEY"),
        scopes=tuple(s for s in _env("AZURE_AD_SCOPES").split() if s),
        authority_host=_env("AZURE_AD_AUTHORITY_HOST", "https://login.microsoftonline.com"),
    )
