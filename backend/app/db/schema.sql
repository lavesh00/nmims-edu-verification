-- NMIMS Education Verification Portal - Database Schema
-- Fully Normalized PostgreSQL Schema

CREATE EXTENSION IF NOT EXISTS "pgcrypto";

-- ============================================================
-- 1. MASTER DATA TABLES
-- ============================================================

CREATE TABLE IF NOT EXISTS schools (
    id              SERIAL PRIMARY KEY,
    code            VARCHAR(20) NOT NULL UNIQUE,
    full_name       VARCHAR(255) NOT NULL,
    created_at      TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS campuses (
    id              SERIAL PRIMARY KEY,
    name            VARCHAR(100) NOT NULL UNIQUE,
    created_at      TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS school_campuses (
    id              SERIAL PRIMARY KEY,
    school_id       INTEGER NOT NULL REFERENCES schools(id) ON DELETE CASCADE,
    campus_id       INTEGER NOT NULL REFERENCES campuses(id) ON DELETE CASCADE,
    UNIQUE(school_id, campus_id)
);

CREATE TABLE IF NOT EXISTS programmes (
    id              SERIAL PRIMARY KEY,
    name            VARCHAR(500) NOT NULL,
    school_id       INTEGER NOT NULL REFERENCES schools(id) ON DELETE CASCADE,
    campus_id       INTEGER NOT NULL REFERENCES campuses(id) ON DELETE CASCADE,
    created_at      TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

-- ============================================================
-- 2. ADMIN USERS
-- ============================================================

CREATE TABLE IF NOT EXISTS admin_users (
    id              UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    username        VARCHAR(100) NOT NULL UNIQUE,
    password_hash   VARCHAR(255) NOT NULL,
    full_name       VARCHAR(200),
    email           VARCHAR(200),
    role            VARCHAR(50) NOT NULL DEFAULT 'admin',
    is_active       BOOLEAN NOT NULL DEFAULT TRUE,
    created_at      TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

-- ============================================================
-- 3. STUDENT USERS
-- ============================================================

CREATE TABLE IF NOT EXISTS users (
    id              UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    first_name      VARCHAR(100) NOT NULL,
    last_name       VARCHAR(100) NOT NULL,
    email           VARCHAR(200) NOT NULL UNIQUE,
    phone           VARCHAR(20),
    password_hash   VARCHAR(255) NOT NULL,
    email_verified  BOOLEAN NOT NULL DEFAULT FALSE,
    user_type       VARCHAR(30) NOT NULL DEFAULT 'student',
    is_active       BOOLEAN NOT NULL DEFAULT TRUE,
    created_at      TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at      TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

-- ============================================================
-- 4. THIRD-PARTY AGENCIES
-- ============================================================

CREATE TABLE IF NOT EXISTS agencies (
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
    created_at                  TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at                  TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

-- ============================================================
-- 5. FEE RULES
-- ============================================================

CREATE TABLE IF NOT EXISTS fee_rules (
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

CREATE TABLE IF NOT EXISTS verification_requests (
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
    forwarded_to            TEXT[],
    forwarded_date          TIMESTAMPTZ,
    verified_by             UUID REFERENCES admin_users(id),
    verification_date       TIMESTAMPTZ,
    created_at              TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at              TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

-- ============================================================
-- 7. ATTACHMENTS
-- ============================================================

CREATE TABLE IF NOT EXISTS attachments (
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
-- 8. PAYMENTS
-- ============================================================

CREATE TABLE IF NOT EXISTS payments (
    id                  UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    verification_id     UUID NOT NULL REFERENCES verification_requests(id) ON DELETE CASCADE,
    amount              NUMERIC(10,2) NOT NULL,
    payment_method      VARCHAR(50),
    transaction_id      VARCHAR(200),
    bank_details        VARCHAR(500),
    payment_status      VARCHAR(30) NOT NULL DEFAULT 'pending',
    paid_at             TIMESTAMPTZ,
    created_at          TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at          TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

-- ============================================================
-- 9. INDEXES
-- ============================================================

CREATE INDEX IF NOT EXISTS idx_vr_status ON verification_requests(status);
CREATE INDEX IF NOT EXISTS idx_vr_user ON verification_requests(user_id);
CREATE INDEX IF NOT EXISTS idx_vr_agency ON verification_requests(agency_id);
CREATE INDEX IF NOT EXISTS idx_vr_created ON verification_requests(created_at);
CREATE INDEX IF NOT EXISTS idx_att_vr ON attachments(verification_id);
CREATE INDEX IF NOT EXISTS idx_pay_vr ON payments(verification_id);
CREATE INDEX IF NOT EXISTS idx_agencies_status ON agencies(registration_status);
CREATE INDEX IF NOT EXISTS idx_prog_school ON programmes(school_id);
CREATE INDEX IF NOT EXISTS idx_prog_campus ON programmes(campus_id);
CREATE UNIQUE INDEX IF NOT EXISTS idx_vr_tracking ON verification_requests(tracking_number) WHERE tracking_number IS NOT NULL;
