"""Reusable "Sign in with Microsoft" (Azure AD / Entra ID) for FastAPI. Self-contained: copy this
folder into another app, write a small adapter, include the router. See the template README.md."""
from .config import AzureADConfig, load_config
from .router import AzureADUser, AzureLoginError, create_azure_ad_router
from .tickets import MemoryTicketStore, RedisTicketStore, TicketStore

__all__ = ["AzureADConfig", "AzureADUser", "AzureLoginError", "MemoryTicketStore", "RedisTicketStore",
           "TicketStore", "create_azure_ad_router", "load_config"]
