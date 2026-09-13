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
  backend/           # Python FastAPI server
  README.md
  ARCHITECTURE.md
  MODULES.md
```

## Prerequisites

- **Node.js** 18+ and npm
- **Python** 3.11+
- **PostgreSQL** 14+

## Quick Start

### 1. Database Setup

```bash
# Create the PostgreSQL database
psql -U postgres -c "CREATE DATABASE nmims;"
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

# Configure environment
# Edit .env if needed (defaults: db=nmims, user=postgres, password=postgres)

# Run database migration and seed data
python -m app.db.seed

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

The seed script creates an `admin` super-admin account. The password is read from the `ADMIN_DEFAULT_PASSWORD` environment variable; if unset, a random password is generated and printed to the console on first run.

Students and agencies can register via the UI.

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
```

> **Email notes:**
> - When `SMTP_ENABLED=false` (default), all emails are printed to the server console instead of being sent. This is useful during development.
> - To send real emails, set `SMTP_ENABLED=true` and provide valid SMTP credentials.
> - **For Gmail:** Go to [Google Account > Security > App Passwords](https://myaccount.google.com/apppasswords) to generate an App Password. You must have 2-Step Verification enabled. Use the generated 16-character password as `SMTP_PASSWORD`.
> - The portal sends emails for: approval notifications, rejection notifications, tracking info with invoice link, forwarding requests to reviewers, and password reset links.

### Frontend (`frontend/.env`)
```env
VITE_API_URL=http://localhost:8000/api
```

## API Documentation

Once the backend is running, visit `http://localhost:8000/docs` for interactive Swagger API documentation.

## Scripts

### Backend
- `uvicorn app.main:app --reload` - Start dev server
- `python -m app.db.seed` - Run migrations and seed data
- `python -m pytest tests/` - Run the test suite (includes the security regression tests)

### Production launch

```bash
uvicorn app.main:app --host 0.0.0.0 --port 8000 --no-server-header
```

> **Do not** pass `--forwarded-allow-ips="*"`. Uvicorn would then trust the
> `X-Forwarded-For` header from any client, letting an attacker spoof their IP
> and bypass both rate limiting and the GrayQuest webhook IP allowlist. Leave it
> at the default, or set it to your reverse proxy's address only.

### Frontend
- `npm run dev` - Start dev server
- `npm run build` - Production build
- `npm run lint` - Run ESLint
