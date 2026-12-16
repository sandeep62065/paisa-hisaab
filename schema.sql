-- ============================================================================
-- Paisa Hisaab / पैसा हिसाब - Supabase PostgreSQL Schema
-- Run this entire script once in your NEW Supabase project's SQL Editor.
-- ============================================================================

-- 1. People table (Staff, Family, Party, Friend, Other)
CREATE TABLE IF NOT EXISTS ph_people (
    id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    name text NOT NULL CHECK (length(btrim(name)) > 0),
    mobile text,
    person_type text NOT NULL DEFAULT 'Other'
        CHECK (person_type IN ('Staff', 'Family', 'Party', 'Friend', 'Other')),
    is_active boolean NOT NULL DEFAULT true,
    created_at timestamptz NOT NULL DEFAULT now()
);

-- 2. Categories table (In / Out / Both)
CREATE TABLE IF NOT EXISTS ph_categories (
    id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    name text NOT NULL UNIQUE CHECK (length(btrim(name)) > 0),
    direction_type text NOT NULL DEFAULT 'Both'
        CHECK (direction_type IN ('In', 'Out', 'Both')),
    is_active boolean NOT NULL DEFAULT true,
    created_at timestamptz NOT NULL DEFAULT now()
);

-- 3. Transactions table (Money coming In and going Out)
CREATE TABLE IF NOT EXISTS ph_transactions (
    id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    txn_date date NOT NULL DEFAULT CURRENT_DATE,
    direction text NOT NULL CHECK (direction IN ('In', 'Out')),
    amount numeric(12, 2) NOT NULL CHECK (amount > 0),
    category_id uuid NOT NULL REFERENCES ph_categories(id) ON DELETE RESTRICT,
    person_id uuid REFERENCES ph_people(id) ON DELETE SET NULL,
    payment_mode text NOT NULL DEFAULT 'Cash'
        CHECK (payment_mode IN ('Cash', 'UPI', 'Bank', 'Other')),
    purpose text,
    remarks text,
    created_at timestamptz NOT NULL DEFAULT now()
);

-- Helpful indexes for fast filtering and sorting
CREATE INDEX IF NOT EXISTS idx_ph_transactions_txn_date
    ON ph_transactions (txn_date DESC, created_at DESC);
CREATE INDEX IF NOT EXISTS idx_ph_transactions_direction
    ON ph_transactions (direction);
CREATE INDEX IF NOT EXISTS idx_ph_transactions_category_id
    ON ph_transactions (category_id);
CREATE INDEX IF NOT EXISTS idx_ph_transactions_person_id
    ON ph_transactions (person_id);

-- Pre-insert default categories (safe to re-run)
INSERT INTO ph_categories (name, direction_type) VALUES
    ('Business / व्यापार', 'Both'),
    ('Ghar Kharch / घर खर्च', 'Out'),
    ('Personal / निजी', 'Out'),
    ('Advance Diya / एडवांस दिया', 'Out'),
    ('Advance Wapas / एडवांस वापस', 'In'),
    ('Purana Hisaab / पुराना हिसाब', 'Both'),
    ('Counter Nikasi / काउंटर निकासी', 'Out'),
    ('Other / अन्य', 'Both'),
    ('Udhaar Diya / उधार दिया', 'Out'),
    ('Udhaar Wapas Mila / उधार वापस मिला', 'In'),
    ('Udhaar Liya / उधार लिया', 'In'),
    ('Udhaar Chukaya / उधार चुकाया', 'Out')
ON CONFLICT (name) DO NOTHING;

-- 4. Opening Balances table for old dues (never counted in daily In/Out totals)
CREATE TABLE IF NOT EXISTS ph_opening_balances (
    id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    person_id uuid NOT NULL REFERENCES ph_people(id) ON DELETE RESTRICT,
    kind text NOT NULL CHECK (kind IN ('Lena', 'Dena')),
    amount numeric(12, 2) NOT NULL CHECK (amount > 0),
    as_of date NOT NULL DEFAULT (now() AT TIME ZONE 'Asia/Kolkata')::date,
    remarks text,
    created_at timestamptz NOT NULL DEFAULT now()
);

CREATE INDEX IF NOT EXISTS idx_ph_opening_balances_person_id
    ON ph_opening_balances (person_id, as_of DESC, created_at DESC);

-- Enable Row Level Security (RLS) on every table.
-- Because our Streamlit server uses the Supabase secret key (sb_secret_...),
-- server-side queries bypass RLS while public/anon browser access stays blocked.
ALTER TABLE ph_people ENABLE ROW LEVEL SECURITY;
ALTER TABLE ph_categories ENABLE ROW LEVEL SECURITY;
ALTER TABLE ph_transactions ENABLE ROW LEVEL SECURITY;
ALTER TABLE ph_opening_balances ENABLE ROW LEVEL SECURITY;
