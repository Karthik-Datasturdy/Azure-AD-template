"""Connects "Sign in with Microsoft" to YOUR app's users.  >>> Edit the 3 places marked CHANGE <<<

How a Microsoft user is matched to one of your users:
  1. By users.azure_oid (Microsoft's permanent id for the person) — every login after the first.
  2. First Microsoft login: by email, then the oid is saved on that user.
  3. No user with that email -> refused (users must exist in your app first).
"""
import os

from sqlalchemy import text

from azure_ad import AzureADUser, AzureLoginError, MemoryTicketStore, RedisTicketStore, create_azure_ad_router

# ── CHANGE 1: your app's imports ─────────────────────────────────────────────────────────────
from app.database import get_db                  # FastAPI dependency that yields an AsyncSession
from app.security import create_access_token     # the function your password login uses for tokens

# ── CHANGE 2: your users table and column names ──────────────────────────────────────────────
USERS_TABLE = "users"
ID, EMAIL, ACTIVE = "id", "email", "is_active"   # ACTIVE = None if the table has no such column


async def _find(db, column: str, value: str):
    active = f", {ACTIVE} AS active" if ACTIVE else ", TRUE AS active"
    sql = f"SELECT {ID} AS id, azure_oid{active} FROM {USERS_TABLE} WHERE {column} = :v"
    return (await db.execute(text(sql), {"v": value})).mappings().first()


async def resolve_user(db, user: AzureADUser) -> str:
    if not user.oid:
        raise AzureLoginError("no_oid", "Microsoft did not return an account id. Please try again.")

    row = await _find(db, "azure_oid", user.oid)
    first_login = row is None
    if first_login:
        if not user.email:
            raise AzureLoginError("no_email", "Your Microsoft account has no email address.")
        row = await _find(db, f"lower({EMAIL})", user.email)       # user.email is already lowercase
        if row is None:
            # Want self-sign-up instead? Insert the user here, commit, and return its id.
            raise AzureLoginError("no_account", f"No account for {user.email}. Ask your administrator.")
        if row["azure_oid"]:
            raise AzureLoginError("account_linked", "This account is linked to a different Microsoft account.")

    if not row["active"]:
        raise AzureLoginError("account_disabled", "Your account is disabled.")
    if first_login:
        await db.execute(text(f"UPDATE {USERS_TABLE} SET azure_oid = :oid WHERE {ID} = :id"),
                         {"oid": user.oid, "id": row["id"]})
        await db.commit()
    return str(row["id"])


async def login_response(db, user_id: str) -> dict:
    # ── CHANGE 3: return exactly what your normal password login returns ────────────────────
    # The frontend callback page receives this object and saves it like a password login.
    return {"access_token": create_access_token(user_id), "token_type": "bearer"}


# One-time sign-in tickets: Redis when REDIS_URL is set (needed with more than one API worker).
_redis_url = os.getenv("REDIS_URL", "").strip()
ticket_store = RedisTicketStore(_redis_url) if _redis_url else MemoryTicketStore()

router = create_azure_ad_router(resolve_user=resolve_user, login_response=login_response,
                                db_dependency=get_db, ticket_store=ticket_store)
