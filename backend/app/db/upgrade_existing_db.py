"""One-time upgrade for a database created from an older schema.sql.

A new database never needs this: schema.sql defines every table and column,
and `python -m app.db.seed` creates them. The application itself makes no
table changes. If it finds the database missing columns it refuses to start
and names them; this script adds exactly those, for databases created before
the September 2026 schema update.

Run once, then start the backend:

    python -m app.db.upgrade_existing_db

Every statement is IF NOT EXISTS, so running it again changes nothing.
"""
import os
import sys

import psycopg2

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
from app.config import DB_HOST, DB_PORT, DB_NAME, DB_USER, DB_PASSWORD
from app.db.schema_check import missing_columns

STATEMENTS = [
    ("verification_requests.forward_reason",
     "ALTER TABLE verification_requests ADD COLUMN IF NOT EXISTS forward_reason TEXT"),
    ("users.password_changed_at",
     "ALTER TABLE users ADD COLUMN IF NOT EXISTS password_changed_at TIMESTAMPTZ"),
    ("agencies.password_changed_at",
     "ALTER TABLE agencies ADD COLUMN IF NOT EXISTS password_changed_at TIMESTAMPTZ"),
    ("admin_users.password_changed_at",
     "ALTER TABLE admin_users ADD COLUMN IF NOT EXISTS password_changed_at TIMESTAMPTZ"),
    ("agencies.fee_exempt",
     "ALTER TABLE agencies ADD COLUMN IF NOT EXISTS fee_exempt BOOLEAN NOT NULL DEFAULT FALSE"),
    ("agencies.fee_exempt_granted_by",
     "ALTER TABLE agencies ADD COLUMN IF NOT EXISTS fee_exempt_granted_by UUID"),
    ("agencies.fee_exempt_granted_at",
     "ALTER TABLE agencies ADD COLUMN IF NOT EXISTS fee_exempt_granted_at TIMESTAMPTZ"),
    ("agencies.fee_exempt_reason",
     "ALTER TABLE agencies ADD COLUMN IF NOT EXISTS fee_exempt_reason TEXT"),
    ("forward_tokens.expires_at",
     "ALTER TABLE forward_tokens ADD COLUMN IF NOT EXISTS expires_at TIMESTAMPTZ"),
    ("revoked_tokens",
     """CREATE TABLE IF NOT EXISTS revoked_tokens (
            jti         TEXT PRIMARY KEY,
            expires_at  TIMESTAMPTZ NOT NULL,
            revoked_at  TIMESTAMPTZ NOT NULL DEFAULT NOW()
        )"""),
    ("idx_revoked_tokens_exp",
     "CREATE INDEX IF NOT EXISTS idx_revoked_tokens_exp ON revoked_tokens(expires_at)"),
    ("password_reset_tokens",
     """CREATE TABLE IF NOT EXISTS password_reset_tokens (
            id          SERIAL PRIMARY KEY,
            email       VARCHAR(200) NOT NULL,
            token       VARCHAR(100) NOT NULL UNIQUE,
            user_type   VARCHAR(30) NOT NULL,
            expires_at  TIMESTAMPTZ NOT NULL,
            used        BOOLEAN NOT NULL DEFAULT FALSE,
            created_at  TIMESTAMPTZ NOT NULL DEFAULT NOW()
        )"""),
]


def main():
    conn = psycopg2.connect(host=DB_HOST, port=DB_PORT, database=DB_NAME, user=DB_USER, password=DB_PASSWORD)
    try:
        with conn.cursor() as cur:
            before = missing_columns(cur)
            for label, sql in STATEMENTS:
                cur.execute(sql)
            # Reviewer links issued before they had an expiry get the standard 30 days.
            cur.execute("UPDATE forward_tokens SET expires_at = created_at + interval '30 days' WHERE expires_at IS NULL")
            after = missing_columns(cur)
        if after:
            conn.rollback()
            print("[FAIL] Still missing after the upgrade: %s" % ", ".join(after))
            print("       This database is older than the upgrade covers; recreate it with python -m app.db.seed.")
            sys.exit(1)
        conn.commit()
        print("[OK] Added: %s" % (", ".join(before) if before else "nothing - the database was already current"))
        print("[OK] Database matches schema.sql. Start the backend normally.")
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


if __name__ == "__main__":
    main()
