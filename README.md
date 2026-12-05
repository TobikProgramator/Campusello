<div align="center">

<img src="client/public/icons/campusello-192.png" alt="Campusello logo" width="96" height="96" />

# Campusello

**A student budgeting app that tells you how much you can spend today and still make it to payday.**

Czech-first · installable PWA · works on phone and desktop

<br />

<a href="#tech-stack"><img src="https://skillicons.dev/icons?i=vue,ts,vite,tailwind,pinia,py,fastapi,sqlite&perline=8" alt="Tech stack: Vue, TypeScript, Vite, Tailwind CSS, Pinia, Python, FastAPI, SQLite" /></a>

<br /><br />

![Vue](https://img.shields.io/badge/Vue-3.5-4FC08D?logo=vuedotjs&logoColor=white)
![TypeScript](https://img.shields.io/badge/TypeScript-5.7-3178C6?logo=typescript&logoColor=white)
![Vite](https://img.shields.io/badge/Vite-6-646CFF?logo=vite&logoColor=white)
![Tailwind CSS](https://img.shields.io/badge/Tailwind_CSS-3.4-06B6D4?logo=tailwindcss&logoColor=white)
![FastAPI](https://img.shields.io/badge/FastAPI-0.115+-009688?logo=fastapi&logoColor=white)
![Python](https://img.shields.io/badge/Python-3.12-3776AB?logo=python&logoColor=white)
![SQLAlchemy](https://img.shields.io/badge/SQLAlchemy-2.0-D71F00?logo=sqlalchemy&logoColor=white)
![PWA](https://img.shields.io/badge/PWA-installable-5A0FC8?logo=pwa&logoColor=white)
![Render](https://img.shields.io/badge/Deploy-Render-46E3B7?logo=render&logoColor=white)

</div>

---

<p align="center">
  <img src="docs/screenshots/dashboard.png" alt="Campusello dashboard with wallets, daily spending limit and daily budgets" width="100%" />
</p>

## Why Campusello

Student money comes in irregular chunks: a part-time job, a scholarship, pocket money from home. Rent and the transit pass leave in big fixed chunks. Campusello turns all of that into one number you can act on: **how much you can spend today**, so the money lasts until the end of the month.

```text
daily limit = (wallet balance − unpaid fixed bills + expected income) / days left this month
```

## Features

| | |
|---|---|
| 💸 **Daily spending limit** | Recalculated after every transaction, with a "Will I make it to payday?" forecast based on your current pace. |
| 👛 **Multiple wallets** | Bank account, cash, Revolut, anything you like. Every transaction is tied to a wallet by id, so renaming one never moves money between them. |
| 🎯 **Budgets per category** | Monthly limits turned into daily allowances, with progress bars for groceries, the canteen and going out. |
| 🔁 **Fixed bills and income** | Rent, transit pass, subscriptions and wages. Mark them paid with one tap and the transaction is booked for you. |
| 🐷 **Savings goals** | Track progress towards an Erasmus semester or a new laptop. |
| 📊 **Reports** | Day, week, month, year or all time: cash flow, spending by category, income sources, weekday habits, biggest expenses. |
| 💶 **CZK / EUR** | Switch currencies using the daily rate published by the Czech National Bank (ČNB). |
| 🔔 **Push notifications** | Daily-limit warnings and bill reminders, configured per device, with quiet hours. |
| 📱 **Installable PWA** | Add it to your phone's home screen. Light and dark mode, touch-friendly charts. |
| 📤 **Export** | Download your transactions as CSV or JSON. |

## Screenshots

<table>
  <tr>
    <td width="50%"><img src="docs/screenshots/reports.png" alt="Monthly report with income, expenses and daily chart" /><p align="center"><sub><b>Reports</b> with cash flow and category breakdowns</sub></p></td>
    <td width="50%"><img src="docs/screenshots/budgets.png" alt="Monthly budgets per category with progress bars" /><p align="center"><sub><b>Budgets</b>, categories and fixed bills</sub></p></td>
  </tr>
  <tr>
    <td width="50%"><img src="docs/screenshots/transactions.png" alt="Transaction list with search and filters" /><p align="center"><sub><b>Transactions</b> with search and filters</sub></p></td>
    <td width="50%"><img src="docs/screenshots/dashboard-dark.png" alt="Dashboard in dark mode" /><p align="center"><sub><b>Dark mode</b></sub></p></td>
  </tr>
</table>

<p align="center">
  <img src="docs/screenshots/mobile-dark.png" alt="Campusello on a phone in dark mode" width="280" />
  <br /><sub><b>On a phone</b>, installed as a PWA</sub>
</p>

<sub>Screenshots use a made-up demo student.</sub>

## Tech stack

| Layer | Technology |
|---|---|
| **Frontend** | Vue 3 (Composition API) · TypeScript · Vite · Tailwind CSS · Pinia · Vue Router · Axios · Lucide icons |
| **PWA** | vite-plugin-pwa (Workbox) · Web Push with VAPID keys |
| **Backend** | FastAPI · Pydantic 2 · SQLAlchemy 2 · Uvicorn |
| **Database** | SQLite on a persistent disk, migrated automatically at startup |
| **Auth** | Google Identity Services · JWT (HS256) · Argon2 password hashing |
| **Hosting** | Render Blueprint (`render.yaml`): static site + Python web service |

```mermaid
flowchart LR
    subgraph Browser["📱 Browser / installed PWA"]
        UI["Vue 3 + Pinia"]
        SW["Service worker"]
    end
    subgraph API["⚡ FastAPI"]
        Auth["Auth · JWT · rate limits"]
        Routes["Wallets · transactions · budgets · reports"]
        Push["Web Push"]
    end
    DB[("🗄️ SQLite")]
    Google["Google Sign-In"]
    CNB["ČNB exchange rates"]

    UI -- "REST /api" --> Routes
    UI --> Google
    Google -- "ID token" --> Auth
    Routes --> DB
    Auth --> DB
    Routes --> CNB
    Push -- notifications --> SW
```

## Getting started

**Requirements:** Python 3.12, Node.js 20 or newer.

### 1. API

```bash
cd server
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
APP_ENV=development uvicorn app.main:app --reload
```

The API runs at <http://localhost:8000> and its interactive docs at <http://localhost:8000/docs>. Data is stored in `server/budget.db`.

### 2. Client

```bash
cd client
npm install
npm run dev
```

Open <http://localhost:5173>. To sign in you need a Google OAuth client ID; see [Google sign-in](#google-sign-in).

### 3. Tests

```bash
cd server
pip install -r requirements-dev.txt
python -m unittest discover -s tests
```

The server tests cover wallet and transaction mutations, rollback when a change fails partway, cross-user access, database migrations through a real startup, the sign-in rules and throttling. `npm run build` in `client/` type-checks and builds the frontend.

## Configuration

Copy `server/.env.example` to `server/.env` and `client/.env.example` to `client/.env`.

| Variable | Where | Purpose |
|---|---|---|
| `JWT_SECRET` | server | Signs login tokens. **Required** outside local development. Generate it with `python -c "import secrets; print(secrets.token_urlsafe(48))"`. |
| `ALLOWED_EMAILS` | server | Comma-separated e-mails that may register and sign in. |
| `ALLOW_PUBLIC_REGISTRATION` | server | `true` lets anyone register. Set this **or** `ALLOWED_EMAILS`, not both. |
| `GOOGLE_CLIENT_ID` | server | Google sign-in only accepts tokens issued for this client ID. Without it, Google sign-in is off. |
| `CORS_ORIGINS` | server | Comma-separated origins of the client. |
| `DATABASE_URL` | server | Defaults to `sqlite:///server/budget.db`. |
| `UPLOAD_DIR`, `VAPID_KEYS_FILE` | server | Where profile photos and the Web Push keys are stored. |
| `APP_ENV=development` | server | Local development only: allows a missing `JWT_SECRET` (a random one is generated on each start) and open registration. |
| `VITE_GOOGLE_CLIENT_ID` | client | The same Google client ID, for the sign-in button. |
| `VITE_API_URL` | client | API base URL, e.g. `https://api.example.com/api`. Defaults to port 8000 on the same host. |

Outside local development the API **refuses to start** with a missing or known-unsafe `JWT_SECRET`, or without an access rule (`ALLOWED_EMAILS` or `ALLOW_PUBLIC_REGISTRATION`). The secret check rejects short and published keys but cannot prove that a key is random, so always generate it as shown above.

### Google sign-in

1. In [Google Cloud Console](https://console.cloud.google.com/), open **APIs & Services → Credentials** and create an **OAuth 2.0 Client ID** of type **Web application**.
2. Under **Authorized JavaScript origins**, add `http://localhost:5173` and your production client URL.
3. Put the client ID in `client/.env` as `VITE_GOOGLE_CLIENT_ID` and in `server/.env` as `GOOGLE_CLIENT_ID`.

A Google account can only sign in, or be linked to an existing account with the same e-mail, when Google reports the e-mail as verified.

## Deploy on Render

1. Push the repository to GitHub.
2. In Render, create a **Blueprint** and connect the repository. `render.yaml` creates the static client, the API and a persistent disk for the database and profile photos. The disk requires a paid Render plan.
3. Set `GOOGLE_CLIENT_ID` on the API service and `VITE_GOOGLE_CLIENT_ID` on the client. `JWT_SECRET` is generated for you; don't change it later, or everyone is signed out.

Then open the `.onrender.com` client URL on your phone and install it: **Install app** in Chrome on Android, or **Share → Add to Home Screen** in Safari on iPhone. Installing requires HTTPS; a plain-HTTP LAN preview works in the browser but can't be installed.

## Security

- **Fails closed:** no built-in JWT key and no open registration by accident; the API won't start without either.
- **Passwords** hashed with Argon2. Every failed login gets the same answer, whether or not the account exists.
- **Throttling** of login, registration and Google sign-in, answering `429` with `Retry-After`. The counters live in the API process, so they reset on restart.
- **Google tokens** are checked against this app's own client ID, and the e-mail must be verified.
- **Every record is scoped to its owner**, and each wallet balance change happens in the same database transaction as the change that causes it.
- **One-off data migrations** copy the SQLite file to a `.bak` first.

## Project structure

```text
client/                 Vue 3 + TypeScript PWA
  src/
    components/         Shared UI: modals, selects, transaction entry
    layouts/            Responsive app shell: sidebar on desktop, tab bar on mobile
    router/             Routes (Czech URLs: /transakce, /rozpocty, /prehledy…)
    services/           Axios API client, caching, formatting
    stores/             Pinia stores: auth, transactions, preferences, notifications
    views/              Dashboard, transactions, budgets, reports, settings, profile
server/                 FastAPI API
  app/
    main.py             Endpoints and startup migrations
    models.py           SQLAlchemy models
    schemas.py          Pydantic request and response schemas
    auth.py             JWT, password hashing, Google token verification
    access.py           Who may register and sign in
    ratelimit.py        Sign-in throttling
    wallet_links.py     Linking transactions to wallets
    push.py             Web Push delivery
    seed.py             Default Czech categories
  tests/                unittest suite
render.yaml             Render Blueprint
```

## Upgrading an existing database

The API migrates older databases at startup, so there are no manual steps:

- **Categories:** each user gets their own editable copy of the default categories. A leftover unique index on category names from early versions is replaced first.
- **Wallet links:** existing transactions are linked to their wallet by name (aliases `Karta`/`Hlavní účet` and `Hotovost` included). Balances, labels and amounts are not changed. Rows with no single matching wallet are left unlinked; the API refuses to edit or delete them until a wallet is assigned with `PUT /api/transactions/{id}/wallet`, which moves no money. The startup log reports how many rows were linked and how many need review.

---

<div align="center">
<sub>Built by <a href="https://github.com/TobikProgramator">@TobikProgramator</a> · Vue + FastAPI</sub>
</div>
