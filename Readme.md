# VendorVault — Contractor & Document Management System

VendorVault keeps contractor records, their PDF documents, approvals, and
document expiry dates in one system.

**Problem it solves:** Contractor documents are often scattered across
folders, chats, and email. Expiry dates get missed, and approvals are hard
to track. VendorVault puts contractors, documents, approvals, and expiry
reminders in one place, so nothing important is lost or forgotten.

**Status:** Deployed. Frontend on Netlify, backend on Render, database and
file storage on Supabase.

- Live app: https://vendorvault-app.netlify.app
- API: https://vendorvault-api.onrender.com

## Features

- **Two roles:** Admin and Contractor, each with its own dashboard.
- **Registration with approval:** A contractor registers, waits on a pending
  page, and the admin approves or rejects the request. The pending page
  checks the status every 5 seconds and updates by itself after approval.
  The contractor then signs in normally and the dashboard opens.
- **Contractor management (admin):** Add, edit, search, approve, reject,
  and delete contractors.
- **Document management:** Upload and download PDF documents with expiry
  dates. Contractors can only see and manage their own documents.
- **Expiry tracking:** Documents are grouped as expired, expiring soon
  (within 30 days), valid, or no expiry date.
- **Automatic in-app notifications:** Expiry reminders are created
  automatically and shown in the notification bell. No email is sent.
  A "Generate Reminders" button is also available to refresh manually.
- **Change password:** Contractors can change their password from their
  profile after entering the current password.
- **Slideable sidebar:** The hamburger button collapses the sidebar to
  icons on desktop and opens it as a drawer on mobile.
- **Faster first sign-in:** The sign-in page silently wakes the backend
  while the user types, so the first login feels faster.

## Tech Stack

- **Frontend:** HTML, CSS, JavaScript (no framework)
- **Backend:** Python, FastAPI, SQLAlchemy, JWT authentication
- **Database:** Supabase PostgreSQL
- **File storage:** Supabase Storage (private bucket)
- **Migrations:** Alembic
- **Hosting:** Netlify (frontend), Render (backend)

## Run Locally

You need Python 3 and your own `.env` file (see Environment Variables
below). Never commit `.env` or share its values.

1. Open a terminal inside the project folder (the folder that contains
   `app`, `frontend`, and `requirements.txt`).
2. Create and activate a virtual environment:

   ```powershell
   python -m venv .venv
   Set-ExecutionPolicy -Scope Process -ExecutionPolicy Bypass
   .venv\Scripts\Activate.ps1
   ```

3. Install the backend packages:

   ```powershell
   python -m pip install -r requirements.txt
   ```

4. Copy your `.env` file into this project folder, beside `app` and
   `frontend`. If your `.env` points to Supabase, the local app uses the
   real database — view and sign-in checks only, do not delete or edit
   real records while testing.
5. Start the backend (keep this terminal open):

   ```powershell
   python -m uvicorn app.main:app --reload --port 8000
   ```

   Check it is running: open http://127.0.0.1:8000/health
6. In a second terminal, start the frontend:

   ```powershell
   cd frontend
   python -m http.server 5500
   ```

7. Open http://127.0.0.1:5500/login.html and sign in.

## Environment Variables

Set these names in your local `.env` file, and in Render's Environment
settings for production. Values are secrets — never commit or share them.

| Name | Purpose |
| --- | --- |
| `DATABASE_URL` | Supabase PostgreSQL connection string. Required; the app refuses to start without it. |
| `SECRET_KEY` | Long random string (at least 32 characters) used to sign login tokens. |
| `SUPABASE_URL` | Supabase project URL, used for document storage. |
| `SUPABASE_SECRET_KEY` | Supabase secret key, used for document storage. |
| `FRONTEND_ORIGINS` | Frontend addresses allowed to call the API, comma-separated. In production use the exact Netlify address, for example `https://vendorvault-app.netlify.app` (no trailing slash, never `*`). Locally: `http://127.0.0.1:5500,http://localhost:5500` |
| `ALLOW_LOCAL_SQLITE` | Local development only. Set to `1` to use a local SQLite file instead of `DATABASE_URL`. Never set this on Render. |
| `ENABLE_API_DOCS` | Optional. Set to `1` locally to open the API docs page. Off by default. |

## Deployment

- **Backend (Render):** Deploy this repository with the start command
  `uvicorn app.main:app --host 0.0.0.0 --port $PORT` and health check
  path `/health`. Set the environment variables above in Render first,
  especially `FRONTEND_ORIGINS` with the exact Netlify address and
  `DATABASE_URL`.
- **Database (Supabase):** Run the migrations once against Supabase:

  ```powershell
  alembic upgrade head
  ```

- **Frontend (Netlify):** Publish the `frontend` folder. No build command
  is needed. Keep the `_headers` file inside `frontend` — it sets the
  security and caching rules.
- After deploying, sign in once and check the dashboard, expiry page, and
  notification bell.

Note: Render's free plan sleeps when idle, so the first request after a
break can take some seconds. The sign-in page wakes the backend early to
reduce this wait.

## Tests

```powershell
python -m pip install pytest httpx
python -m pytest tests/ -q
```

The tests cover sign-in, registration and approval, contractor
add/edit/delete, document upload rules, expiry reminders, notifications,
and change password.

## Project Structure

- `app/` — FastAPI backend: API routes, database models, validation
  schemas, and security helpers.
- `frontend/` — HTML pages, one CSS file, and plain JavaScript files.
- `migrations/` — Alembic database migrations.
- `tests/` — automated API tests.

## Author

Built by **Satyabhama Pani**.
