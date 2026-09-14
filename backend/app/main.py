"""FastAPI Application - NMIMS Education Verification Portal Backend."""
import os
import logging

import psycopg2
from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from starlette.middleware.base import BaseHTTPMiddleware
from slowapi.middleware import SlowAPIMiddleware
from slowapi.errors import RateLimitExceeded

from app.config import CORS_ORIGINS, UPLOAD_DIR, IS_DEV, ENABLE_API_DOCS
from app.rate_limit import limiter
from app.database import init_pool, close_pool, get_raw_conn, put_raw_conn
from app.routes.auth_routes import router as auth_router
from app.routes.master_routes import router as master_router
from app.routes.verification_routes import router as verification_router
from app.routes.payment_routes import router as payment_router
from app.routes.admin_routes import router as admin_router

# Configure logging
logging.basicConfig(level=logging.INFO, format="%(asctime)s - %(name)s - %(levelname)s - %(message)s")
logger = logging.getLogger(__name__)

# Rate limiting uses the single shared Limiter from app.rate_limit so that
# per-route limits declared in the routers are actually enforced.

app = FastAPI(
    title="NMIMS Education Verification Portal API",
    description="Backend API for the NMIMS Online Education Verification Portal",
    version="1.0.0",
    # Swagger/ReDoc enumerate every endpoint and schema to anonymous callers.
    docs_url="/docs" if ENABLE_API_DOCS else None,
    redoc_url="/redoc" if ENABLE_API_DOCS else None,
    openapi_url="/openapi.json" if ENABLE_API_DOCS else None,
)

class SecurityHeadersMiddleware(BaseHTTPMiddleware):
    async def dispatch(self, request: Request, call_next):
        response = await call_next(request)
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["X-Frame-Options"] = "DENY"
        response.headers["Referrer-Policy"] = "strict-origin-when-cross-origin"
        response.headers["Content-Security-Policy"] = (
            "default-src 'none'; "
            "frame-ancestors 'none';"
        )
        response.headers["Permissions-Policy"] = (
            "accelerometer=(), camera=(), geolocation=(), gyroscope=(), "
            "magnetometer=(), microphone=(), payment=(), usb=()"
        )
        response.headers["Cross-Origin-Opener-Policy"] = "same-origin"
        # Blocks no-cors embedding of API responses by other sites without
        # affecting the CORS-mode fetches the SPA makes.
        response.headers["Cross-Origin-Resource-Policy"] = "same-site"
        # Responses are per-user and frequently carry PII; never let a browser
        # or shared proxy retain them.
        response.headers.setdefault("Cache-Control", "no-store")
        if not IS_DEV:
            response.headers["Strict-Transport-Security"] = (
                "max-age=31536000; includeSubDomains"
            )
        return response


app.state.limiter = limiter
app.add_middleware(SlowAPIMiddleware)
app.add_middleware(SecurityHeadersMiddleware)


@app.exception_handler(psycopg2.errors.InvalidTextRepresentation)
async def invalid_identifier_handler(request: Request, exc: Exception):
    """A malformed identifier is a missing resource, not a server fault.

    Path parameters are strings compared against UUID columns; an unparseable
    one makes PostgreSQL raise rather than return no rows. Answer 404 and keep
    the database error in the log where it belongs.
    """
    logger.info("Malformed identifier in %s %s", request.method, request.url.path)
    return JSONResponse(status_code=404, content={"detail": "Resource not found"})


@app.exception_handler(psycopg2.errors.UniqueViolation)
async def duplicate_record_handler(request: Request, exc: Exception):
    """A lost uniqueness race is a conflict, not a server fault.

    Handlers pre-check for duplicates (email already registered, username
    taken), but two concurrent requests can both pass that check and only the
    database settles it. The loser used to surface as a 500. The constraint
    name is deliberately not echoed back.
    """
    logger.info("Uniqueness conflict on %s %s", request.method, request.url.path)
    return JSONResponse(
        status_code=409,
        content={"detail": "That record already exists. Please try again."},
    )


@app.exception_handler(RateLimitExceeded)
async def rate_limit_handler(request: Request, exc: RateLimitExceeded):
    return JSONResponse(
        status_code=429,
        content={"detail": "Too many requests. Please try again later."},
    )


# CORS — allow only explicitly configured origins
app.add_middleware(
    CORSMiddleware,
    allow_origins=CORS_ORIGINS,
    allow_credentials=True,
    allow_methods=["GET", "POST", "PATCH", "DELETE", "OPTIONS"],
    allow_headers=["Authorization", "Content-Type"],
)

# Mount routers
app.include_router(auth_router)
app.include_router(master_router)
app.include_router(verification_router)
app.include_router(payment_router)
app.include_router(admin_router)

# Create upload directories
os.makedirs(os.path.join(UPLOAD_DIR, "degree_certificates"), exist_ok=True)
os.makedirs(os.path.join(UPLOAD_DIR, "marksheets"), exist_ok=True)
os.makedirs(os.path.join(UPLOAD_DIR, "approved_documents"), exist_ok=True)
os.makedirs(os.path.join(UPLOAD_DIR, "rejection_documents"), exist_ok=True)
os.makedirs(os.path.join(UPLOAD_DIR, "incorporation_certificates"), exist_ok=True)
os.makedirs(os.path.join(UPLOAD_DIR, "id_proofs"), exist_ok=True)


# The official NMIMS list names the law school by campus: "Kirit P. Mehta School
# of Law" in Mumbai, "School of Law" in Bengaluru, Navi Mumbai, Indore, Hyderabad
# and Chandigarh -- the same split the portal already makes for engineering,
# commerce, pharmacy, science and economics. Earlier data kept one school for all
# six campuses. This separates them once: the existing school keeps Mumbai (code
# KPMSOL), a new "School of Law" (code SOL) takes the other five campuses with
# their programmes, and requests filed against those campuses or programmes
# follow. Data only, and it does nothing unless the old layout is still present.
_SPLIT_SCHOOL_OF_LAW = """
DO $$
DECLARE
    kpm INTEGER;
    law INTEGER;
    other_campuses INTEGER[];
BEGIN
    SELECT id INTO kpm FROM schools
     WHERE code = 'SOL' AND full_name = 'Kirit P. Mehta School of Law';
    IF kpm IS NULL
       OR EXISTS (SELECT 1 FROM schools WHERE full_name = 'School of Law')
       OR EXISTS (SELECT 1 FROM schools WHERE code = 'KPMSOL') THEN
        RETURN;
    END IF;

    SELECT array_agg(id) INTO other_campuses FROM campuses
     WHERE name IN ('Bangalore', 'Navi Mumbai', 'Indore', 'Hyderabad', 'Chandigarh');

    UPDATE schools SET code = 'KPMSOL' WHERE id = kpm;
    INSERT INTO schools (code, full_name) VALUES ('SOL', 'School of Law') RETURNING id INTO law;

    INSERT INTO school_campuses (school_id, campus_id)
    SELECT law, c.id FROM campuses c
     WHERE c.id = ANY(other_campuses) OR c.name = 'Unknown / Campus Not Known'
    ON CONFLICT (school_id, campus_id) DO NOTHING;

    UPDATE programmes SET school_id = law
     WHERE school_id = kpm AND campus_id = ANY(other_campuses);

    UPDATE verification_requests SET school_id = law
     WHERE school_id = kpm
       AND (campus_id = ANY(other_campuses)
            OR programme_id IN (SELECT id FROM programmes WHERE school_id = law));

    DELETE FROM school_campuses
     WHERE school_id = kpm AND campus_id = ANY(other_campuses);
END $$;
"""


def _run_auto_migrations():
    """Ensure fee rules have correct amounts."""
    try:
        conn = get_raw_conn()
        try:
            with conn.cursor() as cur:
                cur.execute("""
                    DO $$
                    BEGIN
                        UPDATE fee_rules SET base_amount = 4000.00 WHERE request_type = 'Regular' AND min_years_ago = 0 AND max_years_ago = 3 AND base_amount != 4000.00;
                        UPDATE fee_rules SET base_amount = 5000.00 WHERE request_type = 'Regular' AND min_years_ago = 4 AND max_years_ago = 5 AND base_amount != 5000.00;
                        UPDATE fee_rules SET base_amount = 6000.00 WHERE request_type = 'Regular' AND min_years_ago = 6 AND max_years_ago = 10 AND base_amount != 6000.00;
                        UPDATE fee_rules SET base_amount = 8000.00 WHERE request_type = 'Regular' AND min_years_ago = 11 AND base_amount != 8000.00;
                        UPDATE fee_rules SET base_amount = 10000.00 WHERE request_type = 'Urgent' AND base_amount != 10000.00;
                    END $$;
                """)
                cur.execute("ALTER TABLE verification_requests ADD COLUMN IF NOT EXISTS forward_reason TEXT;")
                # Password-change timestamps let us invalidate JWTs that were
                # issued before a password reset (see app.auth.assert_token_fresh).
                cur.execute("ALTER TABLE users ADD COLUMN IF NOT EXISTS password_changed_at TIMESTAMPTZ;")
                cur.execute("ALTER TABLE agencies ADD COLUMN IF NOT EXISTS password_changed_at TIMESTAMPTZ;")
                cur.execute("ALTER TABLE admin_users ADD COLUMN IF NOT EXISTS password_changed_at TIMESTAMPTZ;")
                # Fee exemption is an entitlement, so it must be a deliberate
                # admin grant — never inferred from the self-declared agency_type
                # the applicant typed into the public registration form.
                cur.execute("ALTER TABLE agencies ADD COLUMN IF NOT EXISTS fee_exempt BOOLEAN NOT NULL DEFAULT FALSE;")
                cur.execute("ALTER TABLE agencies ADD COLUMN IF NOT EXISTS fee_exempt_granted_by UUID;")
                cur.execute("ALTER TABLE agencies ADD COLUMN IF NOT EXISTS fee_exempt_granted_at TIMESTAMPTZ;")
                cur.execute("ALTER TABLE agencies ADD COLUMN IF NOT EXISTS fee_exempt_reason TEXT;")
                # Deliberately NOT backfilled from agency_type: doing so would
                # carry the old self-service waiver forward. Surface them instead.
                cur.execute(
                    "SELECT count(*) AS n FROM agencies "
                    "WHERE LOWER(COALESCE(agency_type,'')) = 'government body' AND fee_exempt = FALSE;"
                )
                _pending = cur.fetchone()
                if _pending and _pending[0]:
                    logger.warning(
                        "%s agency account(s) self-declared agency_type='Government Body' but have no "
                        "fee exemption. Fees now apply to them until a super admin grants the exemption "
                        "explicitly via PATCH /api/admin/agencies/{id}/fee-exemption.",
                        _pending[0],
                    )

                # Session revocation list, so logout actually ends a session.
                cur.execute("""
                    CREATE TABLE IF NOT EXISTS revoked_tokens (
                        jti         TEXT PRIMARY KEY,
                        expires_at  TIMESTAMPTZ NOT NULL,
                        revoked_at  TIMESTAMPTZ NOT NULL DEFAULT NOW()
                    );
                """)
                cur.execute("CREATE INDEX IF NOT EXISTS idx_revoked_tokens_exp ON revoked_tokens(expires_at);")
                # A revoked token is only interesting until it would expire anyway.
                cur.execute("DELETE FROM revoked_tokens WHERE expires_at < NOW();")

                # Reviewer forward tokens are bearer credentials — give them an expiry.
                cur.execute("ALTER TABLE forward_tokens ADD COLUMN IF NOT EXISTS expires_at TIMESTAMPTZ;")
                cur.execute(
                    "UPDATE forward_tokens SET expires_at = created_at + interval '30 days' "
                    "WHERE expires_at IS NULL;"
                )
                # "Unknown / Campus Not Known" — a real sentinel campus row,
                # linked to every school, so applicants who don't know their
                # campus can still submit a request.
                cur.execute(
                    "INSERT INTO campuses (name) VALUES ('Unknown / Campus Not Known') "
                    "ON CONFLICT (name) DO NOTHING;"
                )
                cur.execute("""
                    INSERT INTO school_campuses (school_id, campus_id)
                    SELECT s.id, c.id FROM schools s, campuses c
                    WHERE c.name = 'Unknown / Campus Not Known'
                    ON CONFLICT (school_id, campus_id) DO NOTHING;
                """)

                # Master data corrections from the official NMIMS course list
                # (seed.py carries the same data for fresh installs). Data only,
                # and each statement is a no-op once it has been applied.
                #
                # "Bachelor of Science (Animation & VFX)" is listed under the
                # School of Design; the original seed filed it under SDSOS. Move
                # the row while nothing references it; otherwise leave it for the
                # requests that use it and add the School of Design entry.
                cur.execute("""
                    UPDATE programmes p
                    SET school_id = sd.id
                    FROM schools sd, schools ss, campuses c
                    WHERE sd.code = 'SODesign' AND ss.code = 'SDSOS' AND c.name = 'Mumbai'
                      AND p.school_id = ss.id AND p.campus_id = c.id
                      AND p.name = 'Bachelor of Science (Animation & VFX)'
                      AND NOT EXISTS (SELECT 1 FROM programmes x
                                      WHERE x.school_id = sd.id AND x.name = p.name)
                      AND NOT EXISTS (SELECT 1 FROM verification_requests vr
                                      WHERE vr.programme_id = p.id);
                """)
                cur.execute("""
                    INSERT INTO programmes (name, school_id, campus_id)
                    SELECT 'Bachelor of Science (Animation & VFX)', sd.id, c.id
                    FROM schools sd, campuses c
                    WHERE sd.code = 'SODesign' AND c.name = 'Mumbai'
                      AND NOT EXISTS (SELECT 1 FROM programmes x
                                      WHERE x.school_id = sd.id AND x.campus_id = c.id
                                        AND x.name = 'Bachelor of Science (Animation & VFX)');
                """)
                cur.execute(
                    "UPDATE schools SET full_name = 'School of Branding and Advertising' "
                    "WHERE code = 'SOBA' AND full_name = 'School of Branding & Advertising';"
                )
                # The list names SBM Hyderabad's "Post Graduate Diploma in
                # Management - Executive" twice, once spelled "...Management(Executive)",
                # so the dropdown showed the same programme twice. Drop the second
                # spelling only while the first exists and no request uses it.
                cur.execute("""
                    DELETE FROM programmes p
                    USING schools s, campuses c
                    WHERE s.code = 'SBM' AND c.name = 'Hyderabad'
                      AND p.school_id = s.id AND p.campus_id = c.id
                      AND p.name = 'Post Graduate Diploma in Management(Executive)'
                      AND EXISTS (SELECT 1 FROM programmes x
                                  WHERE x.school_id = s.id AND x.campus_id = c.id
                                    AND x.name = 'Post Graduate Diploma in Management - Executive')
                      AND NOT EXISTS (SELECT 1 FROM verification_requests vr
                                      WHERE vr.programme_id = p.id);
                """)
                cur.execute(_SPLIT_SCHOOL_OF_LAW)
            conn.commit()
            logger.info("Auto-migrations completed successfully.")
        except Exception as e:
            conn.rollback()
            logger.warning(f"Auto-migration warning: {e}")
        finally:
            put_raw_conn(conn)
    except Exception as e:
        logger.warning(f"Could not run auto-migrations: {e}")


@app.on_event("startup")
def startup():
    logger.info("Starting up - initializing database pool...")
    init_pool()
    logger.info("Database pool initialized.")
    _run_auto_migrations()


@app.on_event("shutdown")
def shutdown():
    logger.info("Shutting down - closing database pool...")
    close_pool()
    logger.info("Database pool closed.")


@app.get("/")
def root():
    # Only advertise the docs path when the docs are actually served — pointing
    # at a 404 is noise, and naming it at all is a hint worth withholding.
    body = {"message": "NMIMS Education Verification Portal API"}
    if ENABLE_API_DOCS:
        body["docs"] = "/docs"
    return body


@app.get("/api/health")
def health_check():
    return {"status": "healthy"}
