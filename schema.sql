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

-- 3. Wallets / Accounts table
CREATE TABLE IF NOT EXISTS ph_accounts (
    id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    name text NOT NULL UNIQUE CHECK (length(btrim(name)) > 0),
    account_type text NOT NULL CHECK (account_type IN ('Cash', 'Bank', 'UPI', 'Other')),
    opening_balance numeric(14, 2) NOT NULL DEFAULT 0,
    opening_date date,
    is_active boolean NOT NULL DEFAULT true,
    created_at timestamptz NOT NULL DEFAULT now()
);

-- 3b. Import Batches table (Step 4)
CREATE TABLE IF NOT EXISTS ph_import_batches (
    id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    created_at timestamptz NOT NULL DEFAULT now(),
    file_name text NOT NULL CHECK (length(btrim(file_name)) > 0),
    rows_total integer NOT NULL CHECK (rows_total >= 0),
    rows_imported integer NOT NULL CHECK (rows_imported >= 0),
    rows_skipped integer NOT NULL CHECK (rows_skipped >= 0),
    status text NOT NULL DEFAULT 'Imported'
        CHECK (status IN ('Imported', 'Undone')),
    undone_at timestamptz
);

CREATE INDEX IF NOT EXISTS idx_ph_import_batches_created_at
    ON ph_import_batches (created_at DESC);

-- 4. Transactions table (Money coming In and going Out)
CREATE TABLE IF NOT EXISTS ph_transactions (
    id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    txn_date date NOT NULL DEFAULT CURRENT_DATE,
    direction text NOT NULL CHECK (direction IN ('In', 'Out')),
    amount numeric(12, 2) NOT NULL CHECK (amount > 0),
    category_id uuid NOT NULL REFERENCES ph_categories(id) ON DELETE RESTRICT,
    person_id uuid REFERENCES ph_people(id) ON DELETE SET NULL,
    account_id uuid REFERENCES ph_accounts(id) ON DELETE RESTRICT,
    import_batch_id uuid REFERENCES ph_import_batches(id) ON DELETE SET NULL,
    payment_mode text NOT NULL DEFAULT 'Cash'
        CHECK (payment_mode IN ('Cash', 'UPI', 'Bank', 'Other')),
    purpose text,
    remarks text,
    created_at timestamptz NOT NULL DEFAULT now(),
    updated_at timestamptz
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
CREATE INDEX IF NOT EXISTS idx_ph_transactions_account_id
    ON ph_transactions (account_id);
CREATE INDEX IF NOT EXISTS idx_ph_transactions_import_batch_id
    ON ph_transactions (import_batch_id);

-- Pre-insert default wallets (safe to re-run)
INSERT INTO ph_accounts (name, account_type) VALUES
    ('Cash / नकद', 'Cash'),
    ('Bank / बैंक', 'Bank'),
    ('UPI', 'UPI'),
    ('Other / अन्य', 'Other')
ON CONFLICT (name) DO NOTHING;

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

-- 6. Wallet Transfers table (never counted as In/Out or Counter Nikasi)
CREATE TABLE IF NOT EXISTS ph_transfers (
    id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    transfer_date date NOT NULL DEFAULT (now() AT TIME ZONE 'Asia/Kolkata')::date,
    from_account_id uuid NOT NULL REFERENCES ph_accounts(id) ON DELETE RESTRICT,
    to_account_id uuid NOT NULL REFERENCES ph_accounts(id) ON DELETE RESTRICT,
    amount numeric(12, 2) NOT NULL CHECK (amount > 0),
    remarks text,
    created_at timestamptz NOT NULL DEFAULT now(),
    CONSTRAINT chk_ph_transfers_different_accounts CHECK (from_account_id <> to_account_id)
);

CREATE INDEX IF NOT EXISTS idx_ph_transfers_date
    ON ph_transfers (transfer_date DESC, created_at DESC);
CREATE INDEX IF NOT EXISTS idx_ph_transfers_from
    ON ph_transfers (from_account_id);
CREATE INDEX IF NOT EXISTS idx_ph_transfers_to
    ON ph_transfers (to_account_id);

-- Enable Row Level Security (RLS) on every table.
-- Because our Streamlit server uses the Supabase secret key (sb_secret_...),
-- server-side queries bypass RLS while public/anon browser access stays blocked.
ALTER TABLE ph_people ENABLE ROW LEVEL SECURITY;
ALTER TABLE ph_categories ENABLE ROW LEVEL SECURITY;
ALTER TABLE ph_transactions ENABLE ROW LEVEL SECURITY;
ALTER TABLE ph_opening_balances ENABLE ROW LEVEL SECURITY;
ALTER TABLE ph_accounts ENABLE ROW LEVEL SECURITY;
ALTER TABLE ph_transfers ENABLE ROW LEVEL SECURITY;
ALTER TABLE ph_import_batches ENABLE ROW LEVEL SECURITY;
