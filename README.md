# NMIMS VeriEdu - Education Verification Portal

A full-stack web application for SVKM's NMIMS University to manage education verification requests. Supports student applicants, third-party agencies, and university administrators.

## Tech Stack

| Layer | Technology |
|-------|-----------|
| Frontend | React 18, TypeScript, Vite, Tailwind CSS, Shadcn/UI |
| Backend | Python 3.11+, FastAPI, Uvicorn |
| Database | PostgreSQL 14+ |
| Auth | JWT (PyJWT), bcrypt |
| Payments | GrayQuest Payment Gateway |
| File Storage | Local filesystem (backend/uploads/) |

## Project Structure

```
nmims-veriedu/
  frontend/          # React + Vite SPA
    src/
      api/           # Typed API client (one module per backend router)
      components/    # Shared UI, incl. DocumentViewer
      context/       # AuthContext — session state
      hooks/         # useDocumentViewer and friends
      pages/         # One component per route (lazy-loaded)
    nginx/           # nginx config for the Docker website image
    Dockerfile       # Website image: build + nginx
  backend/           # Python FastAPI server
    app/
      routes/        # auth, master, verification, payment, admin
      services/      # fee, email, GrayQuest gateway
      security.py    # Shared upload/identifier/password controls
      rate_limit.py  # Single shared limiter
    tests/           # pytest suite
    Dockerfile       # API image
  docker-compose.yml           # Docker: backend + website (database from DATABASE_URL)
  docker-compose.local-db.yml  # Docker: optional PostgreSQL for development/testing
  .env.docker.example          # Docker Compose settings (copy to .env)
  README.md
  ARCHITECTURE.md
  MODULES.md
```

### Frontend architecture

Routes are **code-split**. Only the landing page is bundled eagerly; the other
14 routes load on demand via `React.lazy`, so a visitor on the login screen does
not download the admin dashboard. The production build emits ~27 chunks with an
entry of roughly 185 kB (≈60 kB gzipped).

Adding a page? Register it in `src/App.tsx` as
`const MyPage = lazy(() => import("./pages/MyPage"))` — the `Suspense` boundary
around `<Routes>` handles the loading state.

## Prerequisites

- **Node.js** 18+ and npm
- **Python** 3.11+
- **PostgreSQL** 14+

## Quick Start

There are two ways to run the portal: the manual setup below (local development or a
traditional server), or [Docker deployment](#docker-deployment) (containers,
recommended for servers).

### 1. Database Setup

```bash
# Create the PostgreSQL database
psql -U postgres -c "CREATE DATABASE nmims;"

# On a server, prefer a dedicated login that owns the database (no superuser needed):
#   psql -U postgres -c "CREATE ROLE nmims_app LOGIN PASSWORD 'choose-a-password';"
#   psql -U postgres -c "CREATE DATABASE nmims OWNER nmims_app;"
```

### 2. Backend Setup

```bash
cd backend

# Create virtual environment
python -m venv venv

# Activate (Windows)
venv\Scripts\activate
# Activate (Linux/Mac)
source venv/bin/activate

# Install dependencies
pip install -r requirements.txt

# Configure environment: copy the example (Windows: copy .env.example .env), then edit it
cp .env.example .env
# On a server set at least DATABASE_URL, ENVIRONMENT=production, the first admin
# (ADMIN_DEFAULT_USERNAME, ADMIN_DEFAULT_EMAIL, ADMIN_DEFAULT_PASSWORD) and a new JWT_SECRET:
#   python -c "import secrets; print(secrets.token_urlsafe(48))"

# Create every table from schema.sql and seed master data, plus the first
# admin from the ADMIN_DEFAULT_* settings in .env (see "Default Credentials").
# Safe to run again: existing tables and data are left as they are.
python -m app.db.seed

# Only for a database created before the September 2026 schema update
# (the seed or the backend says so and names the missing columns): run once
# python -m app.db.upgrade_existing_db

# Start the server
uvicorn app.main:app --reload --port 8000
```

The API will be available at `http://localhost:8000`. Docs at `http://localhost:8000/docs`.

### 3. Frontend Setup

```bash
cd frontend

# Install dependencies
npm install

# Start dev server (proxies /api to backend)
npm run dev
```

The app will be available at `http://localhost:8080`.

### Default Credentials

The seed creates the first super-admin account from these settings in
`backend/.env`, on **first run only** (while the database has no admin account):

| Setting | Used for | If left empty |
|---|---|---|
| `ADMIN_DEFAULT_USERNAME` | Sign-in username | `admin` |
| `ADMIN_DEFAULT_FULL_NAME` | Name shown in the admin list | `System Administrator` |
| `ADMIN_DEFAULT_EMAIL` | Where "Forgot Password?" reset links are sent. Use a mailbox you control. | No email: password reset is unavailable for this account |
| `ADMIN_DEFAULT_PASSWORD` | Sign-in password, 8–128 characters | A random password is generated and printed once |

An invalid value stops the seed with a message naming the setting. Changing
these after the account exists has no effect: they are read only while there is
no admin account, so re-running the seed never adds a second super admin.

Clear `ADMIN_DEFAULT_PASSWORD` once the account exists; a value left there is
stale and misleading. Further admins, each with their own username, name, email,
password and role, are created by a super admin under Admin Dashboard → Admins.
To reset a forgotten admin password without email, update the row directly with
a fresh bcrypt hash and set `password_changed_at = NOW()` (which also invalidates
any existing session for that account).

Students and agencies register through the UI. Agency accounts additionally
require admin approval before they can sign in.

## Key Features

- **Student Verification Flow**: Apply for document verification, upload marksheets and degree certificates, pay fees, track status
- **Third-Party Agency Flow**: Register with full business details, admin approval required, submit verification requests on behalf of students
- **Admin Dashboard**: Review and approve/reject payment and verification requests, generate verification documents, manage agency registrations, download reports
- **In-Portal Document Viewer**: Marksheets, degree certificates, verification confirmations, rejection letters, invoices and agency ID proofs open in a viewer inside the portal (PDFs and images render inline; other formats offer a download)
- **GrayQuest Payment Integration**: Real payment gateway with webhook support, status polling, and invoice generation
- **Fee Calculation**: Dynamic fee based on passing year and request type (Regular/Urgent), 18% GST included
- **Master Data**: 24+ NMIMS schools, 8 campuses, 370+ programmes seeded from official course list
- **Analytics Dashboard**: KPI cards, charts, and date filters for verification statistics
- **Super Admin Controls**: Admin and agency management with delete capability and confirmation dialogs
- **Fee Exemptions**: A super admin can mark an agency fee-exempt (government bodies, MoU partners). Requires a written reason and is recorded against the granting admin. Agencies cannot self-declare this.

## Environment Variables

### Backend (`backend/.env`)

Copy `backend/.env.example` to `backend/.env` and update the values:

```env
# ── Database ──
DATABASE_URL=postgresql://postgres:postgres@localhost:5432/nmims

# ── JWT Authentication ──
JWT_SECRET=<strong-random-secret-min-32-chars>   # REQUIRED: >=32 chars, app refuses to start without it in production
JWT_ALGORITHM=HS256
JWT_EXPIRATION_HOURS=24
ENVIRONMENT=development           # Unrecognised values are treated as production (fail-closed)

# ── File Uploads ──
UPLOAD_DIR=./uploads
MAX_FILE_SIZE=10485760          # 10 MB in bytes

# ── CORS ──
CORS_ORIGINS=http://localhost:8080,http://localhost:5173

# ── Email / SMTP ──
SMTP_ENABLED=false              # Set to "true" to send real emails
SMTP_HOST=smtp.gmail.com
SMTP_PORT=587
SMTP_USER=your-email@gmail.com
SMTP_PASSWORD=your-app-password # For Gmail, use an App Password (not your regular password)
SMTP_FROM_NAME=NMIMS Verification Portal
SMTP_FROM_EMAIL=your-email@gmail.com

# ── GrayQuest Payment Gateway ──
GQ_BASE_URL=https://erp-api-stage.graydev.tech
GQ_API_KEY=<your-gq-api-key>
GQ_AUTH_HEADER=Basic <base64-encoded-credentials>
GQ_SLUG=svkm-nmims-all-vile-parle
GQ_WEBHOOK_URL=<your-production-webhook-url>
GQ_WEBHOOK_ALLOWED_IPS=<ips-or-cidrs>          # Required in production (e.g. 203.0.113.0/24)
GQ_WEBHOOK_SECRET=<shared-secret>              # Required in production (HMAC verification)

# ── Frontend URL (for email links and payment redirects) ──
# Must be an absolute http(s) URL — the app refuses to start otherwise.
FRONTEND_URL=http://localhost:8080

# ── API docs ──
ENABLE_API_DOCS=false             # Swagger/ReDoc/openapi.json; defaults to on only in development

# ── Rate limiting ──
RATE_LIMIT_STORAGE_URI=           # e.g. redis://localhost:6379/0 — required if you run >1 uvicorn worker
RATE_LIMIT_DEFAULT=60/minute      # global per-IP ceiling; per-route limits on auth/public endpoints are fixed in code

# ── First admin account (first seed only; see "Default Credentials") ──
ADMIN_DEFAULT_USERNAME=admin
ADMIN_DEFAULT_FULL_NAME="System Administrator"
ADMIN_DEFAULT_EMAIL=<mailbox-you-control>      # receives admin password-reset links
ADMIN_DEFAULT_PASSWORD=<8-128 characters>      # clear it once the account exists
```

> **Email notes:**
> - When `SMTP_ENABLED=false` (default), all emails are printed to the server console instead of being sent. This is useful during development.
> - To send real emails, set `SMTP_ENABLED=true` and provide valid SMTP credentials.
> - **For Gmail:** Go to [Google Account > Security > App Passwords](https://myaccount.google.com/apppasswords) to generate an App Password. You must have 2-Step Verification enabled. Use the generated 16-character password as `SMTP_PASSWORD`.
> - The portal sends emails for: approval notifications, rejection notifications, tracking info with invoice link, forwarding requests to reviewers, and password reset links.

### Docker Compose (`.env`, Docker deployment only)

Copy `.env.docker.example` to `.env` next to `docker-compose.yml`. Application
settings stay in `backend/.env`; this file only configures the containers.

| Variable | Default | Purpose |
|---|---|---|
| `HTTP_PORT` | `8080` | Port on the server where the website and `/api` are served |
| `HTTP_BIND` | `0.0.0.0` | `127.0.0.1` makes the port reachable only from a proxy on the same server |
| `TRUSTED_PROXY` | `127.0.0.1` | Address of the HTTPS proxy allowed to pass visitors' addresses ([details](#4-https-and-visitor-addresses)) |
| `DOCKER_SUBNET`, `DOCKER_GATEWAY`, `DOCKER_IP_RANGE`, `NGINX_IP` | `172.28.5.0/24`, `172.28.5.1`, `172.28.5.128/25`, `172.28.5.10` | Internal Docker network; change together only if the range is already in use |
| `POSTGRES_DB`, `POSTGRES_USER`, `POSTGRES_PASSWORD` | `nmims`, `nmims_app`, none | PostgreSQL in Docker (`docker-compose.local-db.yml` only) |

### Frontend (`frontend/.env`)
```env
VITE_API_URL=http://localhost:8000/api
```

## API Documentation

With the backend running in development, interactive Swagger docs are at
`http://localhost:8000/docs` (ReDoc at `/redoc`, schema at `/openapi.json`).

These are **disabled outside development**, since they enumerate every endpoint
and schema to anonymous callers. Set `ENABLE_API_DOCS=true` to turn them on
deliberately in another environment.

## Scripts

### Backend
- `uvicorn app.main:app --reload` - Start dev server
- `python -m app.db.seed` - Create all tables from `schema.sql` and seed master data (new database)
- `python -m app.db.upgrade_existing_db` - One-time upgrade of a database created before the September 2026 schema update
- `python -m pytest tests/` - Run the test suite

### Frontend
- `npm run dev` - Start dev server (Vite, port 8080)
- `npm run build` - Production build into `frontend/dist/`
- `npm run preview` - Serve the production build locally
- `npm run lint` - Run ESLint
- `npx tsc --noEmit -p tsconfig.app.json` - Type-check without emitting

## Testing

```bash
cd backend && python -m pytest tests/ -q      # full suite
cd frontend && npx tsc --noEmit -p tsconfig.app.json && npm run lint
```

The backend suite covers PDF generation plus a regression set that pins
previously-fixed issues — object ownership, role gating, session revocation, fee
entitlement, upload validation and identifier handling. It needs no database:
the DB dependency is overridden in the fixtures.

If you change how a response is shaped or who may call an endpoint, add a case
there so the boundary stays pinned.

## Docker deployment

The Docker setup runs two containers:

- **backend**: the FastAPI API, running as a non-root user. Uploaded certificates,
  ID proofs and generated letters are kept in the `uploads` volume.
- **frontend**: nginx serving the built React app. It forwards `/api` to the
  backend, so the browser talks to a single address and no CORS setup is needed.
  It sends the same security headers as `vercel.json`, and every page can be
  refreshed.

The database is not one of these containers; see [Choose the database](#2-choose-the-database).
The manual method ([Quick Start](#quick-start), [Deploying the backend](#deploying-the-backend),
[Deploying the frontend](#deploying-the-frontend)) still works and is unchanged.

**Requirements**

- Docker Engine 24+ with Docker Compose v2 (the `docker compose` command; the old
  `docker-compose` v1 is not supported)
- about 3 GB of free disk space for images and build cache
- HTTPS in front of the site in production: session cookies are `Secure`, so
  browsers keep a login only over HTTPS (or on `localhost`)

| File | Purpose |
|---|---|
| `docker-compose.yml` | Backend and website; the database comes from `DATABASE_URL` |
| `docker-compose.local-db.yml` | Optional PostgreSQL in Docker, for development and testing |
| `.env.docker.example` | Docker Compose settings: port, HTTPS proxy, network, Docker database. Copy to `.env` |
| `backend/Dockerfile`, `frontend/Dockerfile`, `frontend/nginx/` | Image definitions and the nginx configuration |

`.env` and `backend/.env` are ignored by git and never copied into the images.

### 1. Configure

From the repository root:

```bash
cp .env.docker.example .env
cp backend/.env.example backend/.env
```

In `backend/.env` set, as for a manual deployment ([Environment Variables](#environment-variables)):

- `ENVIRONMENT=production`
- `JWT_SECRET`: a new random value, e.g. from `openssl rand -base64 48`
- `FRONTEND_URL` and `CORS_ORIGINS`: the site's public address, e.g. `https://verification.example.edu`
- `DATABASE_URL`: see the next step
- the first admin: `ADMIN_DEFAULT_USERNAME`, `ADMIN_DEFAULT_FULL_NAME`, `ADMIN_DEFAULT_EMAIL`, `ADMIN_DEFAULT_PASSWORD`
- the SMTP and GrayQuest settings

`UPLOAD_DIR` is set by Docker Compose. In `.env`, `HTTP_PORT` (default `8080`) is the
port the site is served on.

### 2. Choose the database

**Production: an existing PostgreSQL 14+**, either a managed service or a separately
administered server. Put its address in `DATABASE_URL` in `backend/.env`:

- On another machine: `postgresql://USER:PASSWORD@db.example.internal:5432/nmims`
- On this same server: use `host.docker.internal` as the host, e.g.
  `postgresql://USER:PASSWORD@host.docker.internal:5432/nmims`. Inside a container
  `localhost` is the container itself. PostgreSQL must listen on the Docker bridge
  address (`listen_addresses`, usually `172.17.0.1` or `*`) and `pg_hba.conf` must
  allow the Docker network (`172.28.5.0/24` by default).

The commands below then use plain `docker compose`.

**Development and testing: PostgreSQL in Docker.** It is quick to create and to throw
away, but production use needs careful management of data persistence: the data
lives only in the `pgdata` volume, so backups, PostgreSQL upgrades and monitoring are
your responsibility, and `docker compose down -v` deletes it. To use it, set
`POSTGRES_PASSWORD` in `.env` (letters, digits, `-` and `_`) and pass both compose
files to every command:

```bash
docker compose -f docker-compose.yml -f docker-compose.local-db.yml build
docker compose -f docker-compose.yml -f docker-compose.local-db.yml run --rm backend python -m app.db.seed
docker compose -f docker-compose.yml -f docker-compose.local-db.yml up -d
```

`DATABASE_URL` in `backend/.env` is then ignored and the backend connects to the `db`
container. The database port is not published outside Docker.

### 3. Build, create the tables, start

```bash
docker compose build
docker compose run --rm backend python -m app.db.seed
docker compose up -d
```

- The first build downloads base images and dependencies and takes a few minutes.
- The seed creates the tables from `schema.sql`, the master data and the first admin.
  It is safe to run again. The backend refuses to start until the database has been
  seeded, and its log names the missing columns.
- `docker compose ps` should show `backend` and `frontend` as `healthy` within a minute.
- Open `http://SERVER:8080` (or your `HTTP_PORT`).

### 4. HTTPS and visitor addresses

The containers serve plain HTTP on `HTTP_PORT`. Put the server's HTTPS proxy (nginx,
Apache, IIS or a load balancer) in front of it, forwarding every path to
`http://127.0.0.1:HTTP_PORT` (or the server's address) with the `Host`,
`X-Forwarded-For` and `X-Forwarded-Proto` headers.

So that rate limiting and the GrayQuest webhook allowlist see each visitor's real
address, set these in `.env`:

| Your setup | `HTTP_BIND` | `TRUSTED_PROXY` |
|---|---|---|
| HTTPS proxy on the same server | `127.0.0.1` | the `DOCKER_GATEWAY` value (`172.28.5.1`) |
| HTTPS proxy or load balancer on another machine | `0.0.0.0` (firewall the port to that machine) | that machine's IP address |
| No proxy, e.g. an internal test | `0.0.0.0` | `127.0.0.1` |

Only the `TRUSTED_PROXY` address may pass `X-Forwarded-For`; the header is ignored from
anyone else, so visitors cannot fake their address. `GQ_WEBHOOK_ALLOWED_IPS` is
matched against the resulting visitor address. Apply changes with `docker compose up -d`.

### 5. Updating to a new version

```bash
git pull
docker compose build
docker compose up -d
```

Uploaded files and database data are kept. If the backend then refuses to start
because the database is missing columns, run
`docker compose run --rm backend python -m app.db.upgrade_existing_db` once and
`docker compose up -d` again.

### 6. Everyday commands

| Task | Command |
|---|---|
| Status | `docker compose ps` |
| Logs | `docker compose logs -f backend` (or `frontend`) |
| Restart | `docker compose restart` |
| Stop (keeps data and uploads) | `docker compose down` |
| Back up uploaded documents | `docker run --rm -v nmims-verification_uploads:/data:ro -v "$PWD":/backup alpine tar czf /backup/uploads-$(date +%F).tar.gz -C /data .` |
| Back up the Docker database (local-db only) | `docker compose -f docker-compose.yml -f docker-compose.local-db.yml exec -T db sh -c 'pg_dump -U "$POSTGRES_USER" "$POSTGRES_DB"' > nmims-$(date +%F).sql` |

Never run `docker compose down -v` on a live server: `-v` deletes the uploads volume
and the Docker database.

### Troubleshooting

- **The backend keeps restarting.** Check `docker compose logs backend`. "The database
  is missing ... column(s)" means the seed (new database) or `upgrade_existing_db`
  (older database) has not been run. A connection error usually means `DATABASE_URL`
  says `localhost`; use `host.docker.internal` or the database server's address.
- **"Pool overlaps with other one on this address space"** when starting: another
  Docker network already uses `172.28.5.0/24`. Choose a free range and change
  `DOCKER_SUBNET`, `DOCKER_GATEWAY`, `DOCKER_IP_RANGE` and `NGINX_IP` together in
  `.env`. A second copy of the stack on the same server also needs its own range,
  its own `HTTP_PORT` and its own project name (`docker compose -p <name> ...`).
- **Logging in does not stay signed in.** The site must be served over HTTPS.
- **The site loads but data does not.** Run `docker compose ps`: the website waits for
  the backend to be healthy. Then check the backend logs.

## Deploying the backend

Manual deployment without Docker. For containers, see [Docker deployment](#docker-deployment).

```bash
uvicorn app.main:app --host 0.0.0.0 --port 8000 --no-server-header
```

Set `ENVIRONMENT=production` (anything unrecognised is treated as production, so
a typo fails safe rather than silently relaxing cookie flags and the webhook
allowlist).

`DATABASE_URL` accepts `postgresql://` or `postgres://`, an omitted port and
options such as `?sslmode=require`; percent-encode `/`, `#` or `?` in the
password (`/` as `%2F`). The backend refuses to start with the placeholder
`JWT_SECRET` from `.env.example`, and refuses a database that does not match
`schema.sql` - the log names the missing columns and the command that fixes them.

> **Do not** pass `--forwarded-allow-ips="*"`. Uvicorn would then trust the
> `X-Forwarded-For` header from any client, letting an attacker spoof their IP
> and bypass both rate limiting and the GrayQuest webhook IP allowlist. Leave it
> at the default, or set it to your reverse proxy's address only.

Running more than one worker? Point `RATE_LIMIT_STORAGE_URI` at Redis first —
in-memory counters are per-process, so N workers multiply every limit by N.

## Deploying the frontend

`npm run build` produces a static bundle in `frontend/dist/`. Serve that
directory with any static web server or CDN — it needs no Node runtime.

Two things to get right:

**1. Build with the correct API URL.** `VITE_API_URL` is baked in at build time,
not read at runtime. Vite's `.env.local` overrides `.env` in *every* mode,
including `build`, so a local-development override will silently end up in a
production bundle. Remove or rename `frontend/.env.local` before building for
deployment, then confirm (the Docker image builds with `VITE_API_URL=/api` and never
copies `.env.local`, so this does not apply there):

```bash
grep -o 'https\?://[^"]*/api' dist/assets/index-*.js   # expect your production API URL
```

**2. Serve the built assets, not the dev server.** Never run `npm run dev` in
production: it serves raw `.tsx` source, the React Refresh runtime, and an HMR
websocket. A correct production deployment returns 404 for `/@vite/client`,
`/@react-refresh` and `/src/*`.

Single-page routing needs a catch-all rewrite to `/index.html` so deep links such
as `/admin/dashboard` resolve. `frontend/vercel.json` carries this (plus security
headers) for Vercel; mirror it in nginx with `try_files $uri /index.html;`.
