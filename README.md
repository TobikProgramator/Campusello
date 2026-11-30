# Campusello

A Czech-first student budgeting app with a Vue 3 + TypeScript client and a FastAPI + SQLite API.

## Project structure

```text
client/
  src/
    components/       # Shared UI, including transaction entry
    layouts/          # Persistent responsive application shell
    router/           # Vue Router routes
    services/         # Axios API client and formatting helpers
    stores/           # Pinia auth, profile, transaction and preference stores
    types/            # Shared client-side API types
    views/            # Dashboard, transactions, budgets, reports, settings
server/
  app/
    auth.py           # Password hashing and JWT authentication
    database.py       # SQLAlchemy engine and session setup
    main.py           # FastAPI application and API endpoints
    models.py         # SQLAlchemy entities
    schemas.py        # Pydantic request/response schemas
    seed.py           # Czech starter categories
```

## Run locally

Start the API from `server/`:

```bash
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
APP_ENV=development uvicorn app.main:app --reload
```

`APP_ENV=development` marks local development: without a safe `JWT_SECRET` the
API generates a random one on every start (and reload), so you have to sign in
again. In any other environment, including every Render service, the API refuses
to start if `JWT_SECRET` is missing or fails a basic safety check (at least 32
characters, at least 10 distinct ones, not a published example). The check does
not verify randomness, so predictable keys can pass it. Always generate the key
with `python -c "import secrets; print(secrets.token_urlsafe(48))"`.

Run the server tests from `server/` with `python -m unittest discover -s tests`.

Start the client from `client/` in another terminal:

```bash
npm install
npm run dev
```

The client runs at `http://localhost:5173`; the API and interactive docs are at
`http://localhost:8000` and `http://localhost:8000/docs`. SQLite is stored in
`server/budget.db`.

### Google OAuth Configuration

Campusello uses Google OAuth via Google Identity Services for authentication.

1. Go to [Google Cloud Console](https://console.cloud.google.com/) > **APIs & Services** > **Credentials**.
2. Create an **OAuth 2.0 Client ID** of type **Web application**.
3. Under **Authorized JavaScript origins**, add:
   - `http://localhost:5173` (and your production frontend URL when deployed)
4. Set the Client ID in:
   - `client/.env`: `VITE_GOOGLE_CLIENT_ID=your-client-id.apps.googleusercontent.com`
   - `server/.env`: `GOOGLE_CLIENT_ID=your-client-id.apps.googleusercontent.com`

## Install on a phone

Campusello is an installable PWA. To install it as a standalone app, first
serve the built client and API over HTTPS and make sure `VITE_API_URL` points to
the HTTPS API URL. Set `CORS_ORIGINS` to include the exact HTTPS client origin,
then build and serve the client:

```bash
# Terminal 1: run from the project root
cd server
# Set these to your deployment's HTTPS URLs
export CORS_ORIGINS="https://campusello.example.com"
# Generate once, store it privately and reuse it across restarts
export JWT_SECRET="$(python -c 'import secrets; print(secrets.token_urlsafe(48))')"
uvicorn app.main:app --host 0.0.0.0 --port 8000

# Terminal 2: run from the project root; use your HTTPS API URL
cd client
VITE_API_URL="https://api.example.com/api" npm run build
npm run preview
```

Put an HTTPS reverse proxy or hosting platform in front of the client and API
and use its public URLs in `VITE_API_URL` and `CORS_ORIGINS`.

Open the HTTPS client URL on the phone while online. On Android, use the
browser menu and choose **Install app** or **Add to Home screen**. On iPhone,
open the URL in Safari, tap **Share**, then **Add to Home Screen**. Launch
Campusello from the new home-screen icon. The PWA caches the application
shell; account data still requires a connection to the API.

### Deploy on Render

Push this project to a GitHub repository, then create a **Blueprint** in Render
and connect that repository. Render reads `render.yaml` to create the HTTPS
client and API services, configure their connection, and mount persistent
storage for the SQLite database and uploaded profile photos. The API service
uses a persistent disk, which requires a paid Render plan.

After deployment, Render displays the client URL ending in `.onrender.com`.
Open that HTTPS URL on your phone to install Campusello. Keep both services
running; the frontend and account data depend on the API service. Do not change
`JWT_SECRET` after deployment, or existing login tokens will stop working.

For a same-Wi-Fi development preview, use `npm run dev -- --host 0.0.0.0`,
`APP_ENV=development uvicorn app.main:app --host 0.0.0.0`, and set `CORS_ORIGINS` to include
`http://<computer-LAN-IP>:5173`. The client automatically targets port 8000 on
the same host. Open `http://<computer-LAN-IP>:5173` on the phone to preview;
HTTP LAN access is not sufficient for installing a PWA, which requires HTTPS
(except on localhost).

Set a private `JWT_SECRET` environment variable before deploying; there is no
built-in value. Passwords are hashed with Argon2 and API
routes require a bearer token. Existing single-profile data is assigned to the
first account registered after this update.

The daily spending limit is `(current wallet balance - recurring bills not
marked paid this month) / remaining calendar days, including today`. Transactions
use positive amounts; their `type` determines whether they increase or decrease
the manually maintained wallet balance, split into Card and Cash. Card and
Revolut transactions adjust Card; Hotovost transactions adjust Cash. Editing
or deleting a transaction adjusts the corresponding sub-balance by its net
difference. Shared seeded category
names are read-only; transactions, budgets, wallet balances, recurring payments
and student profiles are scoped to the signed-in account.
