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
    ('Udhaar Chukaya / उधार चुकाया', 'Out'),
    ('Nikasi Wapas / निकासी वापस', 'In')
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

-- 7. Counter Nikasi settlements table (Step 5)
CREATE TABLE IF NOT EXISTS ph_nikasi_settlements (
    id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    nikasi_txn_id uuid NOT NULL REFERENCES ph_transactions(id) ON DELETE RESTRICT,
    settle_date date NOT NULL DEFAULT (now() AT TIME ZONE 'Asia/Kolkata')::date,
    settle_type text NOT NULL CHECK (settle_type IN ('Returned', 'Adjusted')),
    amount numeric(12, 2) NOT NULL CHECK (amount > 0),
    wallet_id uuid REFERENCES ph_accounts(id) ON DELETE RESTRICT,
    return_txn_id uuid REFERENCES ph_transactions(id) ON DELETE RESTRICT,
    remarks text,
    created_at timestamptz NOT NULL DEFAULT now(),
    CONSTRAINT chk_ph_nikasi_settlement_wallet CHECK (
        (settle_type = 'Returned' AND wallet_id IS NOT NULL)
        OR (settle_type = 'Adjusted' AND wallet_id IS NULL)
    )
);

CREATE INDEX IF NOT EXISTS idx_ph_nikasi_settlements_nikasi_txn_id
    ON ph_nikasi_settlements (nikasi_txn_id, settle_date DESC, created_at DESC);

CREATE INDEX IF NOT EXISTS idx_ph_nikasi_settlements_return_txn_id
    ON ph_nikasi_settlements (return_txn_id);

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
ALTER TABLE ph_nikasi_settlements ENABLE ROW LEVEL SECURITY;

-- Atomic RPCs for Counter Nikasi settlement and undo (Step 5)
CREATE OR REPLACE FUNCTION public.ph_settle_nikasi(
    p_nikasi_txn_id uuid,
    p_settle_date date,
    p_settle_type text,
    p_amount numeric,
    p_wallet_id uuid DEFAULT NULL,
    p_remarks text DEFAULT NULL
)
RETURNS public.ph_nikasi_settlements
LANGUAGE plpgsql
SET search_path = public
AS $$
DECLARE
    v_nikasi public.ph_transactions%ROWTYPE;
    v_nikasi_cat_name text;
    v_return_cat_id uuid;
    v_wallet public.ph_accounts%ROWTYPE;
    v_ist_today date;
    v_settled numeric(12, 2);
    v_pending numeric(12, 2);
    v_clean_amount numeric(12, 2);
    v_clean_remarks text;
    v_return_purpose text;
    v_return_txn_id uuid;
    v_settlement public.ph_nikasi_settlements%ROWTYPE;
BEGIN
    IF p_nikasi_txn_id IS NULL THEN
        RAISE EXCEPTION 'Counter Nikasi entry id is required.';
    END IF;
    IF p_settle_date IS NULL THEN
        RAISE EXCEPTION 'Settlement date is required.';
    END IF;
    IF p_settle_type NOT IN ('Returned', 'Adjusted') THEN
        RAISE EXCEPTION 'Settlement type must be Returned or Adjusted.';
    END IF;

    v_clean_amount := round(COALESCE(p_amount, 0)::numeric, 2);
    IF v_clean_amount <= 0 THEN
        RAISE EXCEPTION 'Settlement amount must be greater than 0.';
    END IF;

    SELECT * INTO v_nikasi
    FROM public.ph_transactions
    WHERE id = p_nikasi_txn_id
    FOR UPDATE;

    IF NOT FOUND THEN
        RAISE EXCEPTION 'Counter Nikasi entry not found.';
    END IF;

    SELECT name INTO v_nikasi_cat_name
    FROM public.ph_categories
    WHERE id = v_nikasi.category_id;

    IF v_nikasi.direction <> 'Out' OR v_nikasi_cat_name <> 'Counter Nikasi / काउंटर निकासी' THEN
        RAISE EXCEPTION 'Selected transaction is not a Counter Nikasi Out entry.';
    END IF;

    v_ist_today := (now() AT TIME ZONE 'Asia/Kolkata')::date;
    IF p_settle_date < v_nikasi.txn_date THEN
        RAISE EXCEPTION 'Settlement date (%) cannot be before Counter Nikasi date (%).', p_settle_date, v_nikasi.txn_date;
    END IF;
    IF p_settle_date > v_ist_today THEN
        RAISE EXCEPTION 'Settlement date (%) cannot be in the future (IST today is %).', p_settle_date, v_ist_today;
    END IF;

    SELECT COALESCE(SUM(amount), 0)::numeric(12, 2) INTO v_settled
    FROM public.ph_nikasi_settlements
    WHERE nikasi_txn_id = p_nikasi_txn_id;

    v_pending := (v_nikasi.amount - v_settled)::numeric(12, 2);
    IF v_clean_amount > v_pending THEN
        RAISE EXCEPTION 'Settlement amount (%) exceeds pending amount (%).', v_clean_amount, v_pending;
    END IF;

    v_clean_remarks := NULLIF(btrim(COALESCE(p_remarks, '')), '');

    IF p_settle_type = 'Returned' THEN
        IF p_wallet_id IS NULL THEN
            RAISE EXCEPTION 'Wallet is required when settlement type is Returned.';
        END IF;

        SELECT * INTO v_wallet FROM public.ph_accounts WHERE id = p_wallet_id;
        IF NOT FOUND THEN
            RAISE EXCEPTION 'Selected wallet not found.';
        END IF;

        SELECT id INTO v_return_cat_id
        FROM public.ph_categories
        WHERE name = 'Nikasi Wapas / निकासी वापस';
        IF NOT FOUND THEN
            RAISE EXCEPTION 'Category "Nikasi Wapas / निकासी वापस" not found.';
        END IF;

        v_return_purpose := CASE
            WHEN NULLIF(btrim(COALESCE(v_nikasi.purpose, '')), '') IS NOT NULL
                THEN 'Nikasi Wapas (' || btrim(v_nikasi.purpose) || ')'
            ELSE 'Nikasi Wapas / निकासी वापस'
        END;

        INSERT INTO public.ph_transactions (
            txn_date, direction, amount, category_id, person_id, account_id, payment_mode, purpose, remarks
        ) VALUES (
            p_settle_date, 'In', v_clean_amount, v_return_cat_id, v_nikasi.person_id, p_wallet_id, v_wallet.account_type, v_return_purpose, v_clean_remarks
        )
        RETURNING id INTO v_return_txn_id;

        INSERT INTO public.ph_nikasi_settlements (
            nikasi_txn_id, settle_date, settle_type, amount, wallet_id, return_txn_id, remarks
        ) VALUES (
            p_nikasi_txn_id, p_settle_date, 'Returned', v_clean_amount, p_wallet_id, v_return_txn_id, v_clean_remarks
        )
        RETURNING * INTO v_settlement;
    ELSE
        INSERT INTO public.ph_nikasi_settlements (
            nikasi_txn_id, settle_date, settle_type, amount, wallet_id, return_txn_id, remarks
        ) VALUES (
            p_nikasi_txn_id, p_settle_date, 'Adjusted', v_clean_amount, NULL, NULL, v_clean_remarks
        )
        RETURNING * INTO v_settlement;
    END IF;

    RETURN v_settlement;
END;
$$;

CREATE OR REPLACE FUNCTION public.ph_undo_nikasi_settlement(
    p_settlement_id uuid
)
RETURNS uuid
LANGUAGE plpgsql
SET search_path = public
AS $$
DECLARE
    v_settle public.ph_nikasi_settlements%ROWTYPE;
BEGIN
    IF p_settlement_id IS NULL THEN
        RAISE EXCEPTION 'Settlement id is required.';
    END IF;

    SELECT * INTO v_settle
    FROM public.ph_nikasi_settlements
    WHERE id = p_settlement_id
    FOR UPDATE;

    IF NOT FOUND THEN
        RAISE EXCEPTION 'Settlement record not found.';
    END IF;

    DELETE FROM public.ph_nikasi_settlements WHERE id = p_settlement_id;

    IF v_settle.return_txn_id IS NOT NULL THEN
        DELETE FROM public.ph_transactions WHERE id = v_settle.return_txn_id;
    END IF;

    RETURN p_settlement_id;
END;
$$;

REVOKE EXECUTE ON FUNCTION public.ph_settle_nikasi(uuid, date, text, numeric, uuid, text) FROM PUBLIC, anon, authenticated;
GRANT EXECUTE ON FUNCTION public.ph_settle_nikasi(uuid, date, text, numeric, uuid, text) TO service_role;

REVOKE EXECUTE ON FUNCTION public.ph_undo_nikasi_settlement(uuid) FROM PUBLIC, anon, authenticated;
GRANT EXECUTE ON FUNCTION public.ph_undo_nikasi_settlement(uuid) TO service_role;
