-- NMIMS Education Verification Portal - Database Schema
-- Fully Normalized PostgreSQL Schema (Fresh Install)

CREATE EXTENSION IF NOT EXISTS "pgcrypto";

-- ============================================================
-- 1. MASTER DATA TABLES
-- ============================================================

DROP TABLE IF EXISTS forward_tokens CASCADE;
DROP TABLE IF EXISTS payment_webhook_logs CASCADE;
DROP TABLE IF EXISTS payments CASCADE;
DROP TABLE IF EXISTS attachments CASCADE;
DROP TABLE IF EXISTS verification_requests CASCADE;
DROP TABLE IF EXISTS fee_rules CASCADE;
DROP TABLE IF EXISTS agencies CASCADE;
DROP TABLE IF EXISTS users CASCADE;
DROP TABLE IF EXISTS admin_users CASCADE;
DROP TABLE IF EXISTS programmes CASCADE;
DROP TABLE IF EXISTS school_campuses CASCADE;
DROP TABLE IF EXISTS campuses CASCADE;
DROP TABLE IF EXISTS schools CASCADE;

CREATE TABLE schools (
    id              SERIAL PRIMARY KEY,
    code            VARCHAR(20) NOT NULL UNIQUE,
    full_name       VARCHAR(255) NOT NULL,
    created_at      TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE TABLE campuses (
    id              SERIAL PRIMARY KEY,
    name            VARCHAR(100) NOT NULL UNIQUE,
    created_at      TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE TABLE school_campuses (
    id              SERIAL PRIMARY KEY,
    school_id       INTEGER NOT NULL REFERENCES schools(id) ON DELETE CASCADE,
    campus_id       INTEGER NOT NULL REFERENCES campuses(id) ON DELETE CASCADE,
    UNIQUE(school_id, campus_id)
);

CREATE TABLE programmes (
    id              SERIAL PRIMARY KEY,
    name            VARCHAR(500) NOT NULL,
    school_id       INTEGER NOT NULL REFERENCES schools(id) ON DELETE CASCADE,
    campus_id       INTEGER NOT NULL REFERENCES campuses(id) ON DELETE CASCADE,
    created_at      TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

-- ============================================================
-- 2. ADMIN USERS
-- ============================================================

CREATE TABLE admin_users (
    id              UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    username        VARCHAR(100) NOT NULL UNIQUE,
    password_hash   VARCHAR(255) NOT NULL,
    full_name       VARCHAR(200),
    email           VARCHAR(200),
    role            VARCHAR(50) NOT NULL DEFAULT 'admin',
    is_active       BOOLEAN NOT NULL DEFAULT TRUE,
    password_changed_at TIMESTAMPTZ,  -- tokens issued before this are rejected
    created_at      TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

-- ============================================================
-- 3. STUDENT USERS
-- ============================================================

CREATE TABLE users (
    id              UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    first_name      VARCHAR(100) NOT NULL,
    last_name       VARCHAR(100) NOT NULL,
    email           VARCHAR(200) NOT NULL UNIQUE,
    phone           VARCHAR(20),
    password_hash   VARCHAR(255) NOT NULL,
    email_verified  BOOLEAN NOT NULL DEFAULT FALSE,
    user_type       VARCHAR(30) NOT NULL DEFAULT 'student',
    is_active       BOOLEAN NOT NULL DEFAULT TRUE,
    password_changed_at TIMESTAMPTZ,  -- tokens issued before this are rejected
    created_at      TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at      TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

-- ============================================================
-- 4. THIRD-PARTY AGENCIES
-- ============================================================

CREATE TABLE agencies (
    id                          UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    legal_name                  VARCHAR(300) NOT NULL,
    agency_type                 VARCHAR(100),
    year_of_establishment       INTEGER,
    registration_license_number VARCHAR(200),
    country_of_registration     VARCHAR(100) DEFAULT 'India',
    registered_address          TEXT,
    operational_address         TEXT,
    website_url                 VARCHAR(500),
    gst_number                  VARCHAR(30),
    pan_number                  VARCHAR(20),
    contact_first_name          VARCHAR(100) NOT NULL,
    contact_last_name           VARCHAR(100) NOT NULL,
    contact_designation         VARCHAR(200),
    contact_email               VARCHAR(200) NOT NULL UNIQUE,
    contact_mobile              VARCHAR(20) NOT NULL,
    contact_alternate_phone     VARCHAR(20),
    password_hash               VARCHAR(255) NOT NULL,
    email_verified              BOOLEAN NOT NULL DEFAULT FALSE,
    registration_status         VARCHAR(20) NOT NULL DEFAULT 'Pending',
    approved_by                 UUID REFERENCES admin_users(id),
    approval_date               TIMESTAMPTZ,
    rejection_remarks           TEXT,
    is_active                   BOOLEAN NOT NULL DEFAULT FALSE,
    password_changed_at         TIMESTAMPTZ,  -- tokens issued before this are rejected
    -- Fee exemption is granted by a super admin, never self-declared at registration.
    fee_exempt                  BOOLEAN NOT NULL DEFAULT FALSE,
    fee_exempt_granted_by       UUID,
    fee_exempt_granted_at       TIMESTAMPTZ,
    fee_exempt_reason           TEXT,
    created_at                  TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at                  TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

-- ============================================================
-- 5. FEE RULES
-- ============================================================

CREATE TABLE fee_rules (
    id              SERIAL PRIMARY KEY,
    request_type    VARCHAR(20) NOT NULL,
    min_years_ago   INTEGER,
    max_years_ago   INTEGER,
    base_amount     NUMERIC(10,2) NOT NULL,
    gst_percentage  NUMERIC(5,2) NOT NULL DEFAULT 18.00,
    is_active       BOOLEAN NOT NULL DEFAULT TRUE,
    created_at      TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

-- ============================================================
-- 6. VERIFICATION REQUESTS
-- ============================================================

CREATE TABLE verification_requests (
    id                      UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    tracking_number         VARCHAR(20) UNIQUE,
    requester_type          VARCHAR(30) NOT NULL DEFAULT 'student',
    user_id                 UUID REFERENCES users(id),
    agency_id               UUID REFERENCES agencies(id),
    first_name              VARCHAR(100) NOT NULL,
    last_name               VARCHAR(100) NOT NULL,
    student_number          VARCHAR(100) NOT NULL,
    school_id               INTEGER REFERENCES schools(id),
    campus_id               INTEGER REFERENCES campuses(id),
    programme_id            INTEGER REFERENCES programmes(id),
    stream                  VARCHAR(200),
    semester                VARCHAR(50),
    year_of_passing         VARCHAR(20),
    cgpa                    VARCHAR(20),
    contact_number          VARCHAR(20),
    receiver_email          VARCHAR(200),
    request_type            VARCHAR(20) NOT NULL DEFAULT 'Regular',
    base_amount             NUMERIC(10,2) NOT NULL DEFAULT 0,
    gst_amount              NUMERIC(10,2) NOT NULL DEFAULT 0,
    amount_payable          NUMERIC(10,2) NOT NULL DEFAULT 0,
    application_status      VARCHAR(50) NOT NULL DEFAULT 'Pending',
    status                  VARCHAR(50) NOT NULL DEFAULT 'PENDING_PAYMENT',
    rejection_reason        TEXT,
    is_resubmission         BOOLEAN NOT NULL DEFAULT FALSE,
    resubmission_count      INTEGER NOT NULL DEFAULT 0,
    resubmission_reason     TEXT,
    previous_rejection_reason TEXT,
    forwarded_to            TEXT[],
    forwarded_to_admin_id   UUID REFERENCES admin_users(id),
    forwarded_date          TIMESTAMPTZ,
    forward_reason          TEXT,
    reviewer_comment        TEXT,
    reviewer_comment_by     TEXT,
    reviewer_comment_date   TIMESTAMPTZ,
    draft_name              TEXT,
    verified_by             UUID REFERENCES admin_users(id),
    verification_date       TIMESTAMPTZ,
    created_at              TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at              TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

-- ============================================================
-- 7. ATTACHMENTS
-- ============================================================

CREATE TABLE attachments (
    id                  UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    verification_id     UUID REFERENCES verification_requests(id) ON DELETE CASCADE,
    agency_id           UUID REFERENCES agencies(id) ON DELETE CASCADE,
    file_category       VARCHAR(50) NOT NULL,
    original_name       VARCHAR(500) NOT NULL,
    stored_name         VARCHAR(500) NOT NULL,
    mime_type           VARCHAR(100) NOT NULL,
    file_size           BIGINT,
    file_path           VARCHAR(1000) NOT NULL,
    uploaded_by_type    VARCHAR(20),
    uploaded_by_id      UUID,
    created_at          TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

-- ============================================================
-- 8. PAYMENTS (includes GrayQuest gateway fields)
-- ============================================================

CREATE TABLE payments (
    id                      UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    verification_id         UUID NOT NULL REFERENCES verification_requests(id) ON DELETE CASCADE,
    amount                  NUMERIC(10,2) NOT NULL,
    payment_method          VARCHAR(50),
    transaction_id          VARCHAR(200),
    bank_details            VARCHAR(500),
    payment_status          VARCHAR(30) NOT NULL DEFAULT 'pending',
    paid_at                 TIMESTAMPTZ,
    -- GrayQuest gateway fields
    gq_application_code     VARCHAR(100),
    gq_order_code           VARCHAR(200),
    gq_reference_id         VARCHAR(200),
    gq_redirection_url      TEXT,
    gq_payment_method       VARCHAR(50),
    gq_payment_code         VARCHAR(200),
    gq_bank_reference_id    VARCHAR(200),
    invoice_number          VARCHAR(50),
    invoice_generated_at    TIMESTAMPTZ,
    created_at              TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at              TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

-- ============================================================
-- 9. PAYMENT WEBHOOK LOGS (GrayQuest webhook payloads)
-- ============================================================

CREATE TABLE payment_webhook_logs (
    id                  UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    event               VARCHAR(100) NOT NULL,
    reference_id        VARCHAR(200),
    application_code    VARCHAR(100),
    order_code          VARCHAR(200),
    payment_status      VARCHAR(50),
    amount              NUMERIC(10,2),
    raw_payload         JSONB NOT NULL,
    source_ip           VARCHAR(45),
    processed           BOOLEAN NOT NULL DEFAULT FALSE,
    created_at          TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

-- ============================================================
-- 10. REVIEWER FORWARD TOKENS
-- ============================================================

CREATE TABLE forward_tokens (
    id              SERIAL PRIMARY KEY,
    token           TEXT NOT NULL UNIQUE,
    verification_id UUID NOT NULL REFERENCES verification_requests(id) ON DELETE CASCADE,
    email           TEXT NOT NULL,
    created_at      TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    expires_at      TIMESTAMPTZ   -- reviewer links stop working after this
);

CREATE INDEX idx_fwd_tokens_vid_email ON forward_tokens(verification_id, LOWER(email));

-- ============================================================
-- 11. REVOKED SESSION TOKENS (logout)
-- ============================================================

CREATE TABLE revoked_tokens (
    jti         TEXT PRIMARY KEY,
    expires_at  TIMESTAMPTZ NOT NULL,
    revoked_at  TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE INDEX idx_revoked_tokens_exp ON revoked_tokens(expires_at);

-- ============================================================
-- 12. PASSWORD RESET TOKENS
-- ============================================================

CREATE TABLE password_reset_tokens (
    id          SERIAL PRIMARY KEY,
    email       VARCHAR(200) NOT NULL,
    token       VARCHAR(100) NOT NULL UNIQUE,
    user_type   VARCHAR(30) NOT NULL,
    expires_at  TIMESTAMPTZ NOT NULL,
    used        BOOLEAN NOT NULL DEFAULT FALSE,
    created_at  TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

-- ============================================================
-- 13. INDEXES
-- ============================================================

-- Verification requests
CREATE INDEX idx_vr_status ON verification_requests(status);
CREATE INDEX idx_vr_user ON verification_requests(user_id);
CREATE INDEX idx_vr_agency ON verification_requests(agency_id);
CREATE INDEX idx_vr_created ON verification_requests(created_at);
CREATE UNIQUE INDEX idx_vr_tracking ON verification_requests(tracking_number) WHERE tracking_number IS NOT NULL;

-- Attachments
CREATE INDEX idx_att_vr ON attachments(verification_id);

-- Payments
CREATE INDEX idx_pay_vr ON payments(verification_id);
CREATE INDEX idx_pay_gq_ref ON payments(gq_reference_id);
CREATE INDEX idx_pay_gq_app ON payments(gq_application_code);
CREATE INDEX idx_pay_invoice ON payments(invoice_number);

-- Agencies
CREATE INDEX idx_agencies_status ON agencies(registration_status);

-- Programmes
CREATE INDEX idx_prog_school ON programmes(school_id);
CREATE INDEX idx_prog_campus ON programmes(campus_id);

-- Payment webhook logs
CREATE INDEX idx_whl_event ON payment_webhook_logs(event);
CREATE INDEX idx_whl_ref ON payment_webhook_logs(reference_id);
CREATE INDEX idx_whl_app ON payment_webhook_logs(application_code);
