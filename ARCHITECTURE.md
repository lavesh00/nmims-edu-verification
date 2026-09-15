# Architecture Overview

## System Architecture

```
                    +------------------+
                    |   Web Browser    |
                    |  (React SPA)     |
                    +--------+---------+
                             |
                        HTTP / REST
                             |
                    +--------+---------+
                    |   Vite Dev Server|  (port 8080)
                    +--------+---------+
                             |
                        HTTP / REST
                             |
                    +--------+---------+
                    |   FastAPI Server |  (port 8000)
                    |   Python 3.11+  |
                    +--------+---------+
                             |
              +--------------+--------------+
              |                             |
    +---------+---------+        +----------+---------+        +-------------------+
    |   PostgreSQL DB   |        |   Local Filesystem |        |  GrayQuest API    |
    |   (nmims)         |        |   (uploads/)       |        |  (Payment GW)     |
    +-------------------+        +--------------------+        +-------------------+
```

## Frontend Architecture

```
frontend/src/
  api/                  # API client layer
    client.ts           # Base fetch wrapper with JWT
    auth.ts             # Auth endpoints
    master.ts           # Master data endpoints (schools, campuses, etc.)
    verificationRequests.ts  # Verification CRUD
    payments.ts         # Payment processing
    admin.ts            # Admin operations
  context/
    AuthContext.tsx      # Authentication state (user, token, login/logout)
  components/
    ui/                 # Shadcn UI component library
    PortalHeader.tsx    # NMIMS branded header
    PortalFooter.tsx    # Footer with disclaimer
  pages/                # Route-based page components
  hooks/                # Custom React hooks
  lib/                  # Utilities (cn, fee calculator)
```

### Data Flow
1. Pages call API functions from `src/api/`
2. The browser attaches the httpOnly session cookie; the API client holds no token
3. Requests go directly to FastAPI backend (CORS-enabled)
4. Responses update React state / re-render UI

### Authentication
- JWT lives in an `httpOnly` cookie set by the server; nothing is kept in `localStorage`
- `AuthContext` provides `useAuth()` hook for all components
- Three user types: `student`, `agency`, `admin`
- Session restored on mount via `GET /api/auth/me`, which returns only the session type plus what the UI branches on (admin `role`; agency `companyName` and `feeExempt`) — no id, name, email or phone
- The agency Profile tab fetches the full registration record on demand from `GET /api/auth/agency/profile`

## Backend Architecture

```
backend/app/
  main.py              # FastAPI app entry, CORS, router mounting
  config.py            # Environment config loader
  database.py          # PostgreSQL connection pool (psycopg2)
  auth.py              # JWT creation/verification, auth dependencies
  models/
    schemas.py         # Pydantic request/response models
  routes/
    auth_routes.py     # POST /api/auth/* (signup, login, admin, agency)
    master_routes.py   # GET /api/master/* (schools, campuses, programmes, fees)
    verification_routes.py  # /api/verification-requests/*
    payment_routes.py  # /api/payments/*
    admin_routes.py    # /api/admin/* (manage requests, agencies, reports)
  services/
    fee_service.py     # Fee calculation from database rules
    email_service.py   # Email notifications (SMTP with console fallback)
    grayquest_service.py  # GrayQuest payment gateway integration
  db/
    schema.sql         # Every table and column (single source of truth)
    seed.py            # Creates tables from schema.sql + seeds master data
    schema_check.py    # Startup refuses a database that lacks schema.sql columns
    upgrade_existing_db.py  # Manual one-time upgrade for pre-Sept-2026 databases
```

### Request Lifecycle
1. Request hits FastAPI router
2. Auth middleware validates JWT, resolves user
3. Controller queries PostgreSQL via psycopg2 pool
4. Response serialized through Pydantic schemas
5. Files served from/stored to `uploads/` directory

### File Upload Strategy
- Files uploaded via multipart form data
- Stored on disk under `uploads/{category}/{uuid}.ext`
- Metadata (original name, MIME type, path) saved in `attachments` table
- Downloads served via FastAPI `FileResponse`

## Database Schema (Normalized)

```
schools ─────┐
             ├──> school_campuses (junction)
campuses ────┘
             │
programmes ──┘ (FK: school_id, campus_id)

users ───────────> verification_requests <─────── agencies
                          │
                   attachments (FK: verification_id)
                   payments (FK: verification_id)

admin_users ──────> agencies.approved_by
                    verification_requests.verified_by

fee_rules (configuration table for fee calculation)
```

### Key Tables
| Table | Purpose |
|-------|---------|
| schools | 24 NMIMS schools (SBM, MPSTME, etc.) |
| campuses | 8 campuses (Mumbai, Shirpur, Bangalore, etc.) |
| programmes | 400+ programmes linked to school + campus |
| users | Student accounts |
| agencies | Third-party agency registrations with approval workflow |
| admin_users | University staff accounts |
| verification_requests | Main application records |
| attachments | Uploaded file metadata |
| payments | Payment transaction records |
| fee_rules | Configurable fee slabs |

## Security

### Authentication & sessions
- Passwords hashed with bcrypt; minimum 8 characters, maximum 128 (bcrypt reads only 72 bytes).
- JWT (HS256) via PyJWT, delivered in an `httpOnly`, `SameSite=Lax`, `Secure` (non-dev) cookie. The SPA keeps no token in `localStorage`. The accepted algorithm is pinned, so a token declaring `none` or a different `alg` is rejected.
- `JWT_SECRET` must be >= 32 chars in production or the app refuses to start.
- Tokens carry only `sub`, `type`, `iat`, `jti` and `exp` — no email or username. An `httpOnly` cookie is hidden from page scripts but its claims are merely base64-encoded and readable in DevTools. A password reset stamps `password_changed_at` and every token minted before it is rejected; logout adds the token's `jti` to a revocation list until it would expire anyway. Both a reset and a logout therefore end the session server-side, not just in the browser that asked.
- Per-route rate limits on login, signup, password reset, agency registration and every unauthenticated endpoint, on top of a global 60/min per IP.

### Authorization
- Every security decision is made server-side. The React UI's role checks are UX only.
- Role-separated dependencies: `get_current_user` / `get_current_agency` / `get_current_admin`.
- Destructive and tenant-wide operations (delete agency, delete user, all admin-account and master-data management) require `role == "super_admin"`, enforced by `_require_super_admin`.
- Object-level ownership is asserted on every request-scoped and payment-scoped endpoint, including `POST /api/payments/initiate`. Ownership means the owning row (`user_id` / `agency_id`) — never a self-asserted attribute such as a matching email address, since signup verifies no address.
- **Entitlements are granted, not declared.** The zero-fee "Government" request type comes from `agencies.fee_exempt`, which only `PATCH /api/admin/agencies/{id}/fee-exemption` (super admin, reason required, attributed and timestamped) can set. It is never inferred from `agency_type`, which the applicant types on the public registration form.
- Public tracking access requires tracking number + applicant email. Reviewer access is proof-of-possession only: the per-reviewer `forward_token` from the forwarding email is mandatory and expires after 30 days. There is no email-only fallback — being listed in `forwarded_to` grants nothing.
- Tracking numbers are generated with `secrets`, not `random` — they function as a credential.

### Data handling
- Failed requests write nothing: `get_db` commits only on success and rolls back on any exception.
- A resubmission corrects a rejected application; it cannot re-point a paid request at a different candidate (the SAP/registration number is immutable) and is capped at 3.
- Malformed identifiers are 404s, not 500s: path parameters are validated as UUIDs, with a global handler mapping any residual cast error. Lost uniqueness races return 409 rather than surfacing a constraint violation.
- Uploads are validated by extension allowlist, read in chunks with a hard size cap, and stored under a server-generated UUID name. The stored MIME type is derived from the validated extension, never from the client's `Content-Type`.
- Downloads resolve through `resolve_upload_path`, which refuses to escape the upload root, and are always served as `Content-Disposition: attachment` with a sanitized filename.
- **Documents are previewed in-portal without relaxing any of that.** The SPA fetches the bytes and renders them from an object URL (`DocumentViewer`), so no stored file is ever served as a top-level document the browser would navigate to and execute. Only PDFs and images render; everything else falls back to a download.
- Email addresses are validated before being used as SMTP recipients or as an auth factor, which keeps CR/LF out of mail headers.
- Client-facing errors are generic; full detail goes to the server log only.
- **Responses carry only what the receiving screen reads.** Serializers are explicit allowlists, not row dumps:
  - Login and `/auth/me` return the session type plus the admin `role` or the agency `companyName`/`feeExempt` — no account id, name, email, username or phone. The admin list marks the caller's own row with a server-computed `isSelf`, so the client never needs its own id.
  - An agency's PAN, GST number, addresses and phone numbers come from `/auth/agency/profile` when the Profile tab opens; the admin agency *list* omits them and the per-agency *detail* view carries them.
  - Payment gateway identifiers (transaction, order, reference and bank-reference ids, payment id) appear only in the admin review view (`include_internal=True`). Applicants, agencies and public tracking see amount and status; the owner payment endpoints return receipt-level fields; the unauthenticated `verify-status` / `resolve-gq` return only what the confirmation page shows.
  - Hashing or encoding displayed values is not used as a control: the UI needs them readable, and an encoded copy of data the caller may not see would still be a leak. Data a screen does not need is simply not sent.

### Transport & headers
- `Content-Security-Policy: default-src 'none'; frame-ancestors 'none'`, `X-Frame-Options: DENY`, `X-Content-Type-Options: nosniff`, `Referrer-Policy: strict-origin-when-cross-origin`, `Permissions-Policy`, `Cross-Origin-Opener-Policy`, `Cross-Origin-Resource-Policy`, `Cache-Control: no-store`, and HSTS outside development.
- CORS is restricted to an explicit origin allowlist; `*` is rejected because it would be reflected on credentialed requests.
- Swagger / ReDoc / `openapi.json` are disabled outside development.

### Payments
- The GrayQuest webhook requires the source IP to be allowlisted (single addresses or CIDR ranges) **and** a valid HMAC signature (both mandatory in production).
- A capture event is ignored unless the reported amount covers the server-calculated amount, so a short-pay cannot unlock the service.
- Fee amounts and `request_type` are always resolved server-side; `Government` (fee-exempt) is derived from the agency's registration record and can never be self-declared.

### Deployment notes
- Docker (`docker-compose.yml`): the backend container runs as a non-root user with uploads in a volume; the website container (nginx) serves the SPA and proxies `/api`, so the browser uses one origin. Uvicorn trusts `X-Forwarded-For` only from nginx's fixed address on the internal network, and nginx only from `TRUSTED_PROXY`. PostgreSQL in Docker (`docker-compose.local-db.yml`) is for development and testing. See README, "Docker deployment".
- The application never changes tables. `schema.sql` defines every table and column; `python -m app.db.seed` creates them on a new database. On startup the backend compares the database with `schema.sql` and refuses to start, naming the missing columns, if they differ. A database created before the September 2026 schema update is brought up to date once with `python -m app.db.upgrade_existing_db`.
- Uvicorn trusts `X-Forwarded-*` only from `--forwarded-allow-ips` (default `127.0.0.1`). **Never set it to `*`** on an internet-facing deployment: it would let any client spoof its IP and bypass both rate limiting and the webhook IP allowlist.
- `GQ_WEBHOOK_ALLOWED_IPS` is matched against the real TCP peer address. Behind a reverse proxy, list the proxy's address.
- Run uvicorn with `--no-server-header` to stop advertising the server build.
- Rate limiting uses per-process memory by default. Set `RATE_LIMIT_STORAGE_URI` (e.g. `redis://host:6379/0`) before running more than one worker, or every limit is multiplied by the worker count.
- The security headers above apply to API responses. The static SPA needs its own — `frontend/vercel.json` carries them for Vercel; for nginx/IIS, mirror that header set and include `frame-src 'self' blob:` so the in-portal document viewer can render PDFs.
