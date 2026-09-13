"""FastAPI Application - NMIMS Education Verification Portal Backend."""
import os
import logging
from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from starlette.middleware.base import BaseHTTPMiddleware
from slowapi import Limiter
from slowapi.middleware import SlowAPIMiddleware
from slowapi.util import get_remote_address
from slowapi.errors import RateLimitExceeded

from app.config import CORS_ORIGINS, UPLOAD_DIR
from app.database import init_pool, close_pool, get_raw_conn, put_raw_conn
from app.routes.auth_routes import router as auth_router
from app.routes.master_routes import router as master_router
from app.routes.verification_routes import router as verification_router
from app.routes.payment_routes import router as payment_router
from app.routes.admin_routes import router as admin_router

# Configure logging
logging.basicConfig(level=logging.INFO, format="%(asctime)s - %(name)s - %(levelname)s - %(message)s")
logger = logging.getLogger(__name__)

# Rate limiter — 60 requests/minute per IP by default
limiter = Limiter(key_func=get_remote_address, default_limits=["60/minute"])

app = FastAPI(
    title="NMIMS Education Verification Portal API",
    description="Backend API for the NMIMS Online Education Verification Portal",
    version="1.0.0",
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
        return response


app.state.limiter = limiter
app.add_middleware(SlowAPIMiddleware)
app.add_middleware(SecurityHeadersMiddleware)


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
    return {"message": "NMIMS Education Verification Portal API", "version": "1.0.0", "docs": "/docs"}


@app.get("/api/health")
def health_check():
    return {"status": "healthy"}
