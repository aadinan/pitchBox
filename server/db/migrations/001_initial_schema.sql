-- PitchBox Canonical PostgreSQL 16 DDL Migration (001_initial_schema.sql)
-- Target: PostgreSQL 16 on local Unix domain socket (/var/run/postgresql)

CREATE EXTENSION IF NOT EXISTS "pgcrypto";

-- 1. Turfs
CREATE TABLE IF NOT EXISTS turfs (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    name VARCHAR(100) NOT NULL,
    phone_number VARCHAR(20) NOT NULL,
    hourly_rate_standard NUMERIC(10, 2) DEFAULT 800.00,
    hourly_rate_prime NUMERIC(10, 2) DEFAULT 1200.00,
    rules_markdown TEXT,
    created_at TIMESTAMPTZ DEFAULT NOW()
);

-- 2. Courts
CREATE TABLE IF NOT EXISTS courts (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    turf_id UUID NOT NULL REFERENCES turfs(id) ONDELETE CASCADE,
    name VARCHAR(50) NOT NULL,
    sport VARCHAR(20) DEFAULT 'football',
    pitch_type VARCHAR(20) DEFAULT '7s',
    created_at TIMESTAMPTZ DEFAULT NOW()
);

-- 3. Turf Slots
CREATE TABLE IF NOT EXISTS turf_slots (
    slot_id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    turf_id UUID NOT NULL REFERENCES turfs(id) ON DELETE RESTRICT,
    court_id UUID NOT NULL REFERENCES courts(id) ON DELETE RESTRICT,
    start_time TIMESTAMPTZ NOT NULL,
    end_time TIMESTAMPTZ NOT NULL,
    status VARCHAR(20) NOT NULL DEFAULT 'AVAILABLE'
        CHECK (status IN ('AVAILABLE', 'HELD', 'BOOKED', 'IN_PLAY', 'COMPLETED', 'CANCELLED', 'FORFEITED', 'LATE_OVERDUE', 'NO_SHOW_RELEASED')),
    locked_by_user_id VARCHAR(50),
    hold_expires_at TIMESTAMPTZ,
    hourly_rate NUMERIC(10, 2) DEFAULT 1000.00,
    created_at TIMESTAMPTZ DEFAULT NOW(),
    updated_at TIMESTAMPTZ DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS idx_slots_lookup 
ON turf_slots(turf_id, court_id, start_time, status);

-- 4. Bookings
CREATE TABLE IF NOT EXISTS bookings (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    booking_ref VARCHAR(20) UNIQUE NOT NULL,
    turf_id UUID NOT NULL REFERENCES turfs(id) ON DELETE RESTRICT,
    court_id UUID NOT NULL REFERENCES courts(id) ON DELETE RESTRICT,
    slot_id UUID NOT NULL REFERENCES turf_slots(slot_id) ON DELETE RESTRICT,
    customer_phone VARCHAR(20) NOT NULL,
    customer_name VARCHAR(100),
    advance_paid NUMERIC(10, 2) DEFAULT 100.00,
    balance_due NUMERIC(10, 2) DEFAULT 900.00,
    payment_mode VARCHAR(30),
    checkin_status VARCHAR(20) DEFAULT 'PENDING',
    checkin_at TIMESTAMPTZ,
    settled_at TIMESTAMPTZ,
    created_at TIMESTAMPTZ DEFAULT NOW(),
    updated_at TIMESTAMPTZ DEFAULT NOW()
);

-- 5. Turf Credit Vouchers (Strictly 30-Day Expiry)
CREATE TABLE IF NOT EXISTS turf_credit_vouchers (
    voucher_id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    turf_id UUID NOT NULL REFERENCES turfs(id) ON DELETE CASCADE,
    customer_phone VARCHAR(20) NOT NULL,
    amount NUMERIC(10, 2) NOT NULL DEFAULT 80.00,
    status VARCHAR(20) NOT NULL DEFAULT 'ACTIVE'
        CHECK (status IN ('ACTIVE', 'REDEEMED', 'EXPIRED')),
    expires_at TIMESTAMPTZ NOT NULL DEFAULT (NOW() + INTERVAL '30 days'),
    redeemed_booking_id UUID REFERENCES bookings(id) ON DELETE SET NULL,
    created_at TIMESTAMPTZ DEFAULT NOW(),
    redeemed_at TIMESTAMPTZ
);

CREATE INDEX IF NOT EXISTS idx_vouchers_phone_turf 
ON turf_credit_vouchers(customer_phone, turf_id, status);

-- 6. Owner Auto-Offset Liability Ledger
CREATE TABLE IF NOT EXISTS owner_auto_offset_ledger (
    offset_id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    turf_id UUID NOT NULL REFERENCES turfs(id) ON DELETE RESTRICT,
    booking_id UUID NOT NULL REFERENCES bookings(id) ON DELETE RESTRICT,
    platform_fee_due NUMERIC(10, 2) NOT NULL DEFAULT 20.00,
    offset_status VARCHAR(20) NOT NULL DEFAULT 'OUTSTANDING'
        CHECK (offset_status IN ('OUTSTANDING', 'RECOVERED')),
    recovered_from_booking_id UUID REFERENCES bookings(id) ON DELETE SET NULL,
    created_at TIMESTAMPTZ DEFAULT NOW(),
    recovered_at TIMESTAMPTZ
);

CREATE INDEX IF NOT EXISTS idx_auto_offset_turf_status 
ON owner_auto_offset_ledger(turf_id, offset_status);

-- 7. Pre-KYC Escrow Ledger
CREATE TABLE IF NOT EXISTS turf_escrow_ledger (
    ledger_id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    turf_id UUID NOT NULL REFERENCES turfs(id) ON DELETE RESTRICT,
    booking_id UUID NOT NULL REFERENCES bookings(id) ON DELETE RESTRICT,
    total_collected NUMERIC(10, 2) NOT NULL,
    platform_fee NUMERIC(10, 2) NOT NULL DEFAULT 20.00,
    turf_owner_share NUMERIC(10, 2) NOT NULL DEFAULT 80.00,
    settlement_status VARCHAR(20) NOT NULL DEFAULT 'PENDING_KYC',
    disbursement_ref VARCHAR(100),
    created_at TIMESTAMPTZ DEFAULT NOW(),
    settled_at TIMESTAMPTZ
);

CREATE INDEX IF NOT EXISTS idx_escrow_turf_status 
ON turf_escrow_ledger(turf_id, settlement_status);
