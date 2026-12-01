# Azure AD login template — "Sign in with Microsoft"

For apps built with **FastAPI (backend) + Next.js (frontend)**. About 20 minutes.

**What you get:** a "Sign in with Microsoft" button on your login page. People sign in with their
work Microsoft account (including MFA), and your app logs them in as **their existing user**. Your
normal login, users, roles and tokens stay as they are.

**How it works, in short:** the button sends the user to your API → API sends them to Microsoft →
Microsoft sends them back to your API → API finds the matching user → frontend gets your normal
login token. The client secret stays on the server and never goes to the browser.

```
azure-ad-template/
├── README.md                         ← this file
├── backend/
│   ├── azure_ad/                     ← copy as is (do not edit)
│   ├── azure_sso.py                  ← copy and EDIT 3 marked places
│   ├── add_azure_oid.sql             ← adds the azure_oid column (plain SQL)  ─┐ use ONE
│   ├── alembic_add_azure_oid.py      ← the same change, as an Alembic file    ─┘ of these
│   ├── tests/test_azure_ad.py        ← copy, run it to check the setup
│   └── env.example                   ← lines to add to backend/.env
└── frontend/
    ├── components/azure-ad/          ← copy as is (do not edit)
    ├── app/azure-ad.css              ← copy as is
    ├── app/login/azure/page.tsx      ← copy and EDIT 1 marked place
    └── env.example                   ← frontend/.env.local (just the API URL)
```

---

## Step 1: Create the app in Azure (get 3 values)

Azure portal → **Microsoft Entra ID** → **App registrations** → **New registration**

1. **Name:** your app name, for example `My App (local)`.
2. **Who can use it:** *Accounts in this organizational directory only (Single tenant)*.
3. **Redirect URI:** choose **Web** (not "SPA") and enter your **API** address + `/auth/azure/callback`:
   `http://localhost:8000/auth/azure/callback`
4. Click **Register**. On the **Overview** page copy:
   - **Application (client) ID** → `AZURE_AD_CLIENT_ID`
   - **Directory (tenant) ID** → `AZURE_AD_TENANT_ID`
5. Go to **Certificates & secrets** → **New client secret** → **Add**. Copy the **Value** right away
   (it is shown only once) → `AZURE_AD_CLIENT_SECRET`. Note when it expires.

Nothing else is needed in Azure. (The default *User.Read* permission is enough.)

---

## Step 2: Backend

**2.1 Copy the files** into your backend folder (the one with `main.py`):

| Copy this | To |
|---|---|
| `backend/azure_ad/` (whole folder) | `backend/azure_ad/` |
| `backend/azure_sso.py` | `backend/azure_sso.py` |
| `backend/tests/test_azure_ad.py` | `backend/tests/test_azure_ad.py` |

**2.2 Install the Microsoft library:**

```bash
uv add msal          # or: pip install msal   (and add "msal" to requirements.txt)
```

**2.3 Add the database column.** A new column `azure_oid` on your users table stores each user's
permanent Microsoft id, filled in on their first Microsoft login. Both files below make the same
change; use **one**:
- **Your project uses Alembic:** copy `alembic_add_azure_oid.py` into `alembic/versions/`, set
  `TABLE` (your users table name) and `down_revision` (your latest revision, shown by
  `alembic heads`), then run `alembic upgrade head`.
- **No Alembic:** run `add_azure_oid.sql` on your database (PostgreSQL; SQL Server and MySQL
  versions are in the file).

> **Your users table has a different name** (for example `accounts` or `app_user`)?
> Use the same name in these places:
>
> | File | Change |
> |---|---|
> | `azure_sso.py` | `USERS_TABLE = "users"`, and the column names `ID`, `EMAIL`, `ACTIVE` if yours differ |
> | `alembic_add_azure_oid.py` | `TABLE = "users"` |
> | `add_azure_oid.sql` | the word `users` in the 2 lines |
>
> Example: your table is `accounts` with columns `account_id`, `email_address` and no "active"
> column → `USERS_TABLE = "accounts"`, `ID = "account_id"`, `EMAIL = "email_address"`, `ACTIVE = None`,
> and `TABLE = "accounts"` in the migration.

**2.4 Edit `backend/azure_sso.py`.** There are 3 places marked `CHANGE`:
1. **Imports:** your `get_db` (the dependency that gives an async SQLAlchemy session) and the
   function your password login uses to create a token.
2. **Table/columns:** your users table name, id, email and "is active" column (see the box above).
3. **`login_response`:** return **the same object your password login returns**, for example
   `{"access_token": ..., "token_type": "bearer"}`, or `{"token": ..., "user": {...}}`.

**2.5 Add the route** in `backend/main.py` (2 lines):

```python
from azure_sso import router as azure_ad_router
app.include_router(azure_ad_router)
```

Also check your `CORSMiddleware` `allow_origins` includes your frontend address
(e.g. `http://localhost:3000`). It usually does already.

**2.6 Add the settings** in `backend/.env`. Copy the lines from `backend/env.example` and fill in the
3 values from Step 1. You need `SECRET_KEY` (most apps have it) or `AZURE_AD_SIGNING_SECRET`.

**2.7 Run the test:**

```bash
cd backend
uv run pytest tests/test_azure_ad.py -q      # or: pytest tests/test_azure_ad.py -q
```

You should see `6 passed`. It uses a fake Microsoft and no database, so it only proves the files
are copied and installed correctly.

**2.8 Restart the API**, then open `http://localhost:8000/auth/azure/status` in the browser.
You should see `{"enabled":true}`. If it shows `false`, one of the 5 settings is empty.

---

## Step 3: Frontend

**3.1 Copy the files** into your Next.js app:

| Copy this | To |
|---|---|
| `frontend/components/azure-ad/` (whole folder) | `components/azure-ad/` |
| `frontend/app/azure-ad.css` | `app/azure-ad.css` |
| `frontend/app/login/azure/page.tsx` | `app/login/azure/page.tsx` |

(If your app doesn't use the `@/` import alias, change `@/components/azure-ad/...` to a relative path.)

**3.2 Load the CSS:** in `app/layout.tsx` add:

```tsx
import './azure-ad.css';
```

**3.3 Add the button** to your login page, under your existing login form:

```tsx
import MicrosoftSignInButton from '@/components/azure-ad/MicrosoftSignInButton';

<MicrosoftSignInButton />
```

The button shows only when the backend reports Microsoft sign-in is set up (Step 2.8).

**3.4 Edit `app/login/azure/page.tsx`.** One place is marked `CHANGE`: save the login exactly like
your password login does (same localStorage key / cookie / auth context call), and choose where to
go afterwards.

**3.5 Check `frontend/.env.local`** has `NEXT_PUBLIC_API_URL` pointing at your API (see
`frontend/env.example`). **Never** put the client secret in the frontend.

**3.6 Restart the frontend** (`npm run dev`).

---

## Step 4: Try it

1. Open your login page and click **Sign in with Microsoft**.
2. Sign in with a work account whose email **already exists as a user in your app**.
3. You come back logged in. ✅ **Azure AD is integrated.**

The first Microsoft login matches the user **by email** and saves their Microsoft id. After that the
user is always matched **by that id**, so it keeps working even if their email changes.

---

## Going to production

Add a second redirect URI in Azure (**Authentication** → **Add URI**), or create a separate app
registration for production, then set these in the production `backend/.env`:

```ini
AZURE_AD_REDIRECT_URI=https://myapp.example.com/api/auth/azure/callback   # exactly as in Azure
AZURE_AD_FRONTEND_CALLBACK_URL=https://myapp.example.com/login/azure
REDIS_URL=redis://...       # recommended when the API runs more than one worker
```

- Use **https** in production.
- If nginx serves your API under `/api`, the redirect URI must include `/api`.
- Put a reminder in your calendar before the client secret expires.
- Keep your normal password login for admins, in case Microsoft login breaks.

---

## Common problems

| What you see | What to do |
|---|---|
| No Microsoft button | Open `<api>/auth/azure/status`. If `false`, fill in all 5 `AZURE_AD_*` settings and restart the API |
| Microsoft says **AADSTS50011** (redirect URI mismatch) | `AZURE_AD_REDIRECT_URI` must match Azure **exactly**: http/https, port, `/api`, no trailing `/` |
| Microsoft says **AADSTS7000215**, or the app says "Microsoft sign-in failed" | Wrong or expired secret. Use the secret **Value**, not the "Secret ID", or create a new secret |
| "No account for …" | That email isn't a user in your app yet. Create the user first |
| "linked to a different Microsoft account" | The user was linked to another Microsoft account before. Clear `azure_oid` for that user to re-link |
| "The sign-in took too long or cookies are blocked" | Try again within 10 minutes; allow cookies for the API address |
| "This sign-in link was already used" | The callback page was refreshed. Just sign in again |
| "not from the allowed organization" | `AZURE_AD_TENANT_ID` must be the tenant **ID** (a GUID), and the account must be from that tenant |
| CORS error in the browser console | Add the frontend address to `allow_origins` in the backend |
| `ModuleNotFoundError: msal` | Run Step 2.2 again, then restart the API |
