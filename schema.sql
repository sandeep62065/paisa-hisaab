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

    IF v_nikasi.direction IS DISTINCT FROM 'Out'
       OR v_nikasi_cat_name IS DISTINCT FROM 'Counter Nikasi / काउंटर निकासी' THEN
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

-- ============================================================================
-- Step 6: Day Close & Lock Triggers
-- ============================================================================

CREATE TABLE IF NOT EXISTS ph_day_closes (
    id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    close_date date NOT NULL UNIQUE,
    wallet_id uuid NOT NULL REFERENCES ph_accounts(id) ON DELETE RESTRICT,
    opening_cash numeric(14, 2) NOT NULL,
    total_in numeric(14, 2) NOT NULL,
    total_out numeric(14, 2) NOT NULL,
    transfers_in numeric(14, 2) NOT NULL,
    transfers_out numeric(14, 2) NOT NULL,
    expected_cash numeric(14, 2) NOT NULL,
    actual_cash numeric(14, 2) NOT NULL CHECK (actual_cash >= 0),
    difference numeric(14, 2) NOT NULL,
    remarks text,
    status text NOT NULL CHECK (status IN ('Closed', 'Reopened')),
    closed_at timestamptz NOT NULL DEFAULT now(),
    reopened_at timestamptz
);

CREATE INDEX IF NOT EXISTS idx_ph_day_closes_status_date
    ON ph_day_closes (status, close_date DESC);

ALTER TABLE ph_day_closes ENABLE ROW LEVEL SECURITY;

CREATE TABLE IF NOT EXISTS ph_day_close_log (
    id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    close_date date NOT NULL,
    action text NOT NULL CHECK (action IN ('Closed', 'Reopened')),
    reason text,
    expected_cash numeric(14, 2) NOT NULL,
    actual_cash numeric(14, 2) NOT NULL,
    difference numeric(14, 2) NOT NULL,
    created_at timestamptz NOT NULL DEFAULT now()
);

CREATE INDEX IF NOT EXISTS idx_ph_day_close_log_date
    ON ph_day_close_log (close_date DESC, created_at DESC);

ALTER TABLE ph_day_close_log ENABLE ROW LEVEL SECURITY;

CREATE OR REPLACE FUNCTION public.ph_protect_day_close_log()
RETURNS trigger
LANGUAGE plpgsql
SET search_path = public
AS $$
BEGIN
    RAISE EXCEPTION 'The Day Close log cannot be changed.';
END;
$$;

DROP TRIGGER IF EXISTS trg_ph_day_close_log_append_only ON public.ph_day_close_log;
CREATE TRIGGER trg_ph_day_close_log_append_only
    BEFORE UPDATE OR DELETE ON public.ph_day_close_log
    FOR EACH ROW EXECUTE FUNCTION public.ph_protect_day_close_log();

CREATE OR REPLACE FUNCTION public.ph_close_day(
    p_close_date date,
    p_wallet_id uuid,
    p_actual_cash numeric,
    p_remarks text DEFAULT NULL
)
RETURNS public.ph_day_closes
LANGUAGE plpgsql
SET search_path = public
AS $$
DECLARE
    v_ist_today date;
    v_wallet public.ph_accounts%ROWTYPE;
    v_existing public.ph_day_closes%ROWTYPE;
    v_prev_date date;
    v_prev_in numeric(14, 2);
    v_prev_out numeric(14, 2);
    v_prev_tr_in numeric(14, 2);
    v_prev_tr_out numeric(14, 2);
    v_opening_cash numeric(14, 2);
    v_day_in numeric(14, 2);
    v_day_out numeric(14, 2);
    v_day_tr_in numeric(14, 2);
    v_day_tr_out numeric(14, 2);
    v_expected numeric(14, 2);
    v_actual numeric(14, 2);
    v_diff numeric(14, 2);
    v_clean_remarks text;
    v_saved public.ph_day_closes%ROWTYPE;
BEGIN
    IF p_close_date IS NULL THEN
        RAISE EXCEPTION 'Close date is required.';
    END IF;
    v_ist_today := (now() AT TIME ZONE 'Asia/Kolkata')::date;
    IF p_close_date > v_ist_today THEN
        RAISE EXCEPTION 'Close date (%) cannot be in the future (IST today is %).', p_close_date, v_ist_today;
    END IF;

    IF p_wallet_id IS NULL THEN
        RAISE EXCEPTION 'Cash wallet is required.';
    END IF;
    SELECT * INTO v_wallet FROM public.ph_accounts WHERE id = p_wallet_id;
    IF NOT FOUND THEN
        RAISE EXCEPTION 'Selected wallet not found.';
    END IF;
    IF v_wallet.account_type IS DISTINCT FROM 'Cash' THEN
        RAISE EXCEPTION 'Only a wallet of type Cash can be used for Day Close.';
    END IF;

    IF v_wallet.opening_date IS NOT NULL AND p_close_date < v_wallet.opening_date THEN
        RAISE EXCEPTION 'This date is before the wallet''s opening date, nothing to close.';
    END IF;

    IF p_actual_cash IS NULL THEN
        RAISE EXCEPTION 'Actual counted cash is required.';
    END IF;
    v_actual := round(p_actual_cash::numeric, 2);
    IF v_actual < 0 THEN
        RAISE EXCEPTION 'Actual cash cannot be negative.';
    END IF;

    SELECT * INTO v_existing
    FROM public.ph_day_closes
    WHERE close_date = p_close_date
    FOR UPDATE;

    IF FOUND AND v_existing.status = 'Closed' THEN
        RAISE EXCEPTION 'This date (%) is already closed. Reopen it first if you need to re-close.', p_close_date;
    END IF;

    v_prev_date := p_close_date - 1;

    SELECT
        COALESCE(SUM(CASE WHEN direction = 'In' THEN amount ELSE 0 END), 0)::numeric(14, 2),
        COALESCE(SUM(CASE WHEN direction = 'Out' THEN amount ELSE 0 END), 0)::numeric(14, 2)
    INTO v_prev_in, v_prev_out
    FROM public.ph_transactions
    WHERE account_id = p_wallet_id
      AND txn_date <= v_prev_date
      AND (v_wallet.opening_date IS NULL OR txn_date >= v_wallet.opening_date);

    SELECT
        COALESCE(SUM(CASE WHEN to_account_id = p_wallet_id THEN amount ELSE 0 END), 0)::numeric(14, 2),
        COALESCE(SUM(CASE WHEN from_account_id = p_wallet_id THEN amount ELSE 0 END), 0)::numeric(14, 2)
    INTO v_prev_tr_in, v_prev_tr_out
    FROM public.ph_transfers
    WHERE transfer_date <= v_prev_date
      AND (v_wallet.opening_date IS NULL OR transfer_date >= v_wallet.opening_date);

    v_opening_cash := (
        COALESCE(v_wallet.opening_balance, 0) + v_prev_in - v_prev_out + v_prev_tr_in - v_prev_tr_out
    )::numeric(14, 2);

    SELECT
        COALESCE(SUM(CASE WHEN direction = 'In' THEN amount ELSE 0 END), 0)::numeric(14, 2),
        COALESCE(SUM(CASE WHEN direction = 'Out' THEN amount ELSE 0 END), 0)::numeric(14, 2)
    INTO v_day_in, v_day_out
    FROM public.ph_transactions
    WHERE account_id = p_wallet_id
      AND txn_date = p_close_date
      AND (v_wallet.opening_date IS NULL OR txn_date >= v_wallet.opening_date);

    SELECT
        COALESCE(SUM(CASE WHEN to_account_id = p_wallet_id THEN amount ELSE 0 END), 0)::numeric(14, 2),
        COALESCE(SUM(CASE WHEN from_account_id = p_wallet_id THEN amount ELSE 0 END), 0)::numeric(14, 2)
    INTO v_day_tr_in, v_day_tr_out
    FROM public.ph_transfers
    WHERE transfer_date = p_close_date
      AND (v_wallet.opening_date IS NULL OR transfer_date >= v_wallet.opening_date);

    v_expected := (v_opening_cash + v_day_in - v_day_out + v_day_tr_in - v_day_tr_out)::numeric(14, 2);
    v_diff := (v_actual - v_expected)::numeric(14, 2);
    v_clean_remarks := NULLIF(btrim(COALESCE(p_remarks, '')), '');

    IF v_diff <> 0 AND v_clean_remarks IS NULL THEN
        RAISE EXCEPTION 'Remarks are required when actual cash differs from expected cash (difference: %).', v_diff;
    END IF;

    INSERT INTO public.ph_day_closes (
        close_date, wallet_id, opening_cash, total_in, total_out,
        transfers_in, transfers_out, expected_cash, actual_cash,
        difference, remarks, status, closed_at, reopened_at
    ) VALUES (
        p_close_date, p_wallet_id, v_opening_cash, v_day_in, v_day_out,
        v_day_tr_in, v_day_tr_out, v_expected, v_actual,
        v_diff, v_clean_remarks, 'Closed', now(), NULL
    )
    ON CONFLICT (close_date) DO UPDATE SET
        wallet_id = EXCLUDED.wallet_id,
        opening_cash = EXCLUDED.opening_cash,
        total_in = EXCLUDED.total_in,
        total_out = EXCLUDED.total_out,
        transfers_in = EXCLUDED.transfers_in,
        transfers_out = EXCLUDED.transfers_out,
        expected_cash = EXCLUDED.expected_cash,
        actual_cash = EXCLUDED.actual_cash,
        difference = EXCLUDED.difference,
        remarks = EXCLUDED.remarks,
        status = 'Closed',
        closed_at = now(),
        reopened_at = NULL
    RETURNING * INTO v_saved;

    INSERT INTO public.ph_day_close_log (
        close_date, action, reason, expected_cash, actual_cash, difference
    ) VALUES (
        p_close_date, 'Closed', v_clean_remarks, v_expected, v_actual, v_diff
    );

    RETURN v_saved;
END;
$$;

CREATE OR REPLACE FUNCTION public.ph_reopen_day(
    p_close_date date,
    p_reason text
)
RETURNS public.ph_day_closes
LANGUAGE plpgsql
SET search_path = public
AS $$
DECLARE
    v_clean_reason text;
    v_existing public.ph_day_closes%ROWTYPE;
    v_saved public.ph_day_closes%ROWTYPE;
BEGIN
    IF p_close_date IS NULL THEN
        RAISE EXCEPTION 'Close date is required.';
    END IF;
    v_clean_reason := btrim(COALESCE(p_reason, ''));
    IF length(v_clean_reason) < 5 THEN
        RAISE EXCEPTION 'A reason of at least 5 characters is required to reopen a closed day.';
    END IF;

    SELECT * INTO v_existing
    FROM public.ph_day_closes
    WHERE close_date = p_close_date
    FOR UPDATE;

    IF NOT FOUND OR v_existing.status IS DISTINCT FROM 'Closed' THEN
        RAISE EXCEPTION 'Only a Closed date can be reopened (% is not Closed).', p_close_date;
    END IF;

    UPDATE public.ph_day_closes
    SET status = 'Reopened',
        reopened_at = now()
    WHERE id = v_existing.id
    RETURNING * INTO v_saved;

    INSERT INTO public.ph_day_close_log (
        close_date, action, reason, expected_cash, actual_cash, difference
    ) VALUES (
        p_close_date, 'Reopened', v_clean_reason,
        v_existing.expected_cash, v_existing.actual_cash, v_existing.difference
    );

    RETURN v_saved;
END;
$$;

CREATE OR REPLACE FUNCTION public.ph_enforce_day_not_closed()
RETURNS trigger
LANGUAGE plpgsql
SET search_path = public
AS $$
DECLARE
    v_old_date date;
    v_new_date date;
BEGIN
    IF TG_TABLE_NAME = 'ph_transactions' THEN
        IF TG_OP IN ('UPDATE', 'DELETE') THEN v_old_date := OLD.txn_date; END IF;
        IF TG_OP IN ('INSERT', 'UPDATE') THEN v_new_date := NEW.txn_date; END IF;
    ELSIF TG_TABLE_NAME = 'ph_transfers' THEN
        IF TG_OP IN ('UPDATE', 'DELETE') THEN v_old_date := OLD.transfer_date; END IF;
        IF TG_OP IN ('INSERT', 'UPDATE') THEN v_new_date := NEW.transfer_date; END IF;
    ELSIF TG_TABLE_NAME = 'ph_nikasi_settlements' THEN
        IF TG_OP IN ('UPDATE', 'DELETE') THEN v_old_date := OLD.settle_date; END IF;
        IF TG_OP IN ('INSERT', 'UPDATE') THEN v_new_date := NEW.settle_date; END IF;
    END IF;

    IF v_old_date IS NOT NULL AND EXISTS (
        SELECT 1 FROM public.ph_day_closes WHERE close_date = v_old_date AND status = 'Closed'
    ) THEN
        RAISE EXCEPTION 'This date (%) is closed. Reopen the day first on the Day Close page.', v_old_date;
    END IF;

    IF v_new_date IS NOT NULL AND v_new_date IS DISTINCT FROM v_old_date AND EXISTS (
        SELECT 1 FROM public.ph_day_closes WHERE close_date = v_new_date AND status = 'Closed'
    ) THEN
        RAISE EXCEPTION 'This date (%) is closed. Reopen the day first on the Day Close page.', v_new_date;
    END IF;

    IF TG_OP = 'DELETE' THEN
        RETURN OLD;
    END IF;
    RETURN NEW;
END;
$$;

DROP TRIGGER IF EXISTS trg_ph_transactions_day_lock ON public.ph_transactions;
CREATE TRIGGER trg_ph_transactions_day_lock
    BEFORE INSERT OR UPDATE OR DELETE ON public.ph_transactions
    FOR EACH ROW EXECUTE FUNCTION public.ph_enforce_day_not_closed();

DROP TRIGGER IF EXISTS trg_ph_transfers_day_lock ON public.ph_transfers;
CREATE TRIGGER trg_ph_transfers_day_lock
    BEFORE INSERT OR UPDATE OR DELETE ON public.ph_transfers
    FOR EACH ROW EXECUTE FUNCTION public.ph_enforce_day_not_closed();

DROP TRIGGER IF EXISTS trg_ph_nikasi_settlements_day_lock ON public.ph_nikasi_settlements;
CREATE TRIGGER trg_ph_nikasi_settlements_day_lock
    BEFORE INSERT OR UPDATE OR DELETE ON public.ph_nikasi_settlements
    FOR EACH ROW EXECUTE FUNCTION public.ph_enforce_day_not_closed();

REVOKE EXECUTE ON FUNCTION public.ph_close_day(date, uuid, numeric, text) FROM PUBLIC, anon, authenticated;
GRANT EXECUTE ON FUNCTION public.ph_close_day(date, uuid, numeric, text) TO service_role;

REVOKE EXECUTE ON FUNCTION public.ph_reopen_day(date, text) FROM PUBLIC, anon, authenticated;
GRANT EXECUTE ON FUNCTION public.ph_reopen_day(date, text) TO service_role;
