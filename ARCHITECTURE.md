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
    RazorpayModal.tsx   # Payment redirect handler
  pages/                # Route-based page components
  hooks/                # Custom React hooks
  lib/                  # Utilities (cn, fee calculator)
```

### Data Flow
1. Pages call API functions from `src/api/`
2. API client adds JWT token from localStorage
3. Requests go directly to FastAPI backend (CORS-enabled)
4. Responses update React state / re-render UI

### Authentication
- JWT stored in `localStorage` as `authToken`
- `AuthContext` provides `useAuth()` hook for all components
- Three user types: `student`, `agency`, `admin`
- Token validated on mount via `GET /api/auth/me`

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
    schema.sql         # PostgreSQL DDL
    seed.py            # Migration + seed data script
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

- Passwords hashed with bcrypt (passlib)
- JWT tokens with configurable expiry (HS256)
- JWT_SECRET enforced: must be >= 32 chars in production; app refuses to start otherwise
- Role-based access: student, agency, admin endpoints separated
- Agency accounts require admin approval before activation
- File downloads require authentication (JWT via header or `?token=` query param) or tracking credentials
- Payment status and history endpoints require authenticated user
- Dangerous payment enumeration loops removed (resolve-gq scoped by application_code only)
- File uploads validated for type and size
- CORS restricted to configured origins
- GrayQuest webhook secured via IP whitelist
- Super admin delete operations require confirmation dialog
