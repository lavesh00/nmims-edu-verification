"""FastAPI Application - NMIMS Education Verification Portal Backend."""
import os
import logging
from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from slowapi import Limiter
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

app.state.limiter = limiter


@app.exception_handler(RateLimitExceeded)
async def rate_limit_handler(request: Request, exc: RateLimitExceeded):
    return JSONResponse(
        status_code=429,
        content={"detail": "Too many requests. Please try again later."},
    )


# CORS — allow configured origins + any ngrok tunnel URL
app.add_middleware(
    CORSMiddleware,
    allow_origins=CORS_ORIGINS,
    allow_origin_regex=r"https://.*\.ngrok-free\.app|https://.*\.ngrok\.io",
    allow_credentials=True,
    allow_methods=["GET", "POST", "PATCH", "DELETE", "OPTIONS"],
    allow_headers=["Authorization", "Content-Type", "ngrok-skip-browser-warning"],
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
    """Run database migrations on startup to ensure schema is up-to-date."""
    try:
        conn = get_raw_conn()
        try:
            with conn.cursor() as cur:
                # Add tracking_number column if it doesn't exist
                cur.execute("""
                    DO $$
                    BEGIN
                        IF NOT EXISTS (
                            SELECT 1 FROM information_schema.columns
                            WHERE table_name = 'verification_requests' AND column_name = 'tracking_number'
                        ) THEN
                            ALTER TABLE verification_requests ADD COLUMN tracking_number VARCHAR(20) UNIQUE;
                            RAISE NOTICE 'Added tracking_number column';
                        END IF;
                    END $$;
                """)
                # GrayQuest payment gateway columns
                gq_columns = [
                    "ALTER TABLE payments ADD COLUMN IF NOT EXISTS gq_application_code VARCHAR(100);",
                    "ALTER TABLE payments ADD COLUMN IF NOT EXISTS gq_order_code VARCHAR(200);",
                    "ALTER TABLE payments ADD COLUMN IF NOT EXISTS gq_reference_id VARCHAR(200);",
                    "ALTER TABLE payments ADD COLUMN IF NOT EXISTS gq_redirection_url TEXT;",
                    "ALTER TABLE payments ADD COLUMN IF NOT EXISTS gq_payment_method VARCHAR(50);",
                    "ALTER TABLE payments ADD COLUMN IF NOT EXISTS gq_payment_code VARCHAR(200);",
                    "ALTER TABLE payments ADD COLUMN IF NOT EXISTS gq_bank_reference_id VARCHAR(200);",
                    "ALTER TABLE payments ADD COLUMN IF NOT EXISTS invoice_number VARCHAR(50);",
                    "ALTER TABLE payments ADD COLUMN IF NOT EXISTS invoice_generated_at TIMESTAMPTZ;",
                ]
                for sql in gq_columns:
                    cur.execute(sql)
                # Payment webhook logs table
                cur.execute("""
                    CREATE TABLE IF NOT EXISTS payment_webhook_logs (
                        id              UUID PRIMARY KEY DEFAULT gen_random_uuid(),
                        event           VARCHAR(100) NOT NULL,
                        reference_id    VARCHAR(200),
                        application_code VARCHAR(100),
                        order_code      VARCHAR(200),
                        payment_status  VARCHAR(50),
                        amount          NUMERIC(10,2),
                        raw_payload     JSONB NOT NULL,
                        source_ip       VARCHAR(45),
                        processed       BOOLEAN NOT NULL DEFAULT FALSE,
                        created_at      TIMESTAMPTZ NOT NULL DEFAULT NOW()
                    );
                """)
                # GrayQuest indexes
                cur.execute("CREATE INDEX IF NOT EXISTS idx_pay_gq_ref ON payments(gq_reference_id);")
                cur.execute("CREATE INDEX IF NOT EXISTS idx_pay_gq_app ON payments(gq_application_code);")
                cur.execute("CREATE INDEX IF NOT EXISTS idx_pay_invoice ON payments(invoice_number);")
                cur.execute("CREATE INDEX IF NOT EXISTS idx_whl_event ON payment_webhook_logs(event);")
                cur.execute("CREATE INDEX IF NOT EXISTS idx_whl_ref ON payment_webhook_logs(reference_id);")
                cur.execute("CREATE INDEX IF NOT EXISTS idx_whl_app ON payment_webhook_logs(application_code);")
                # Forwarded to admin column
                cur.execute("ALTER TABLE verification_requests ADD COLUMN IF NOT EXISTS forwarded_to_admin_id UUID REFERENCES admin_users(id);")
                # Update fee rules to match required amounts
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
