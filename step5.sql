-- ============================================================================
-- Paisa Hisaab / पैसा हिसाब - Step 5 SQL Migration (Counter Nikasi Status)
-- Safe to run multiple times. Additive only. Does not modify or delete data.
-- ============================================================================

-- 1. Add protected Nikasi Wapas category (In)
INSERT INTO ph_categories (name, direction_type) VALUES
    ('Nikasi Wapas / निकासी वापस', 'In')
ON CONFLICT (name) DO NOTHING;

-- 2. Counter Nikasi settlements table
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

-- Enable RLS on ph_nikasi_settlements
ALTER TABLE ph_nikasi_settlements ENABLE ROW LEVEL SECURITY;

-- 3. Atomic RPC: Settle a Counter Nikasi entry (Returned or Adjusted)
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

    -- Lock the Counter Nikasi transaction row so concurrent clicks cannot over-settle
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

        SELECT * INTO v_wallet
        FROM public.ph_accounts
        WHERE id = p_wallet_id;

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
            txn_date,
            direction,
            amount,
            category_id,
            person_id,
            account_id,
            payment_mode,
            purpose,
            remarks
        ) VALUES (
            p_settle_date,
            'In',
            v_clean_amount,
            v_return_cat_id,
            v_nikasi.person_id,
            p_wallet_id,
            v_wallet.account_type,
            v_return_purpose,
            v_clean_remarks
        )
        RETURNING id INTO v_return_txn_id;

        INSERT INTO public.ph_nikasi_settlements (
            nikasi_txn_id,
            settle_date,
            settle_type,
            amount,
            wallet_id,
            return_txn_id,
            remarks
        ) VALUES (
            p_nikasi_txn_id,
            p_settle_date,
            'Returned',
            v_clean_amount,
            p_wallet_id,
            v_return_txn_id,
            v_clean_remarks
        )
        RETURNING * INTO v_settlement;
    ELSE
        -- Adjusted: no wallet_id and no transaction created
        INSERT INTO public.ph_nikasi_settlements (
            nikasi_txn_id,
            settle_date,
            settle_type,
            amount,
            wallet_id,
            return_txn_id,
            remarks
        ) VALUES (
            p_nikasi_txn_id,
            p_settle_date,
            'Adjusted',
            v_clean_amount,
            NULL,
            NULL,
            v_clean_remarks
        )
        RETURNING * INTO v_settlement;
    END IF;

    RETURN v_settlement;
END;
$$;

-- 4. Atomic RPC: Undo a Counter Nikasi settlement (delete settlement row first, then linked In txn)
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

    -- Delete settlement row FIRST (required because return_txn_id has ON DELETE RESTRICT)
    DELETE FROM public.ph_nikasi_settlements
    WHERE id = p_settlement_id;

    IF v_settle.return_txn_id IS NOT NULL THEN
        DELETE FROM public.ph_transactions
        WHERE id = v_settle.return_txn_id;
    END IF;

    RETURN p_settlement_id;
END;
$$;

-- Restrict RPC execution strictly to backend secret key (service_role)
REVOKE EXECUTE ON FUNCTION public.ph_settle_nikasi(uuid, date, text, numeric, uuid, text) FROM PUBLIC, anon, authenticated;
GRANT EXECUTE ON FUNCTION public.ph_settle_nikasi(uuid, date, text, numeric, uuid, text) TO service_role;

REVOKE EXECUTE ON FUNCTION public.ph_undo_nikasi_settlement(uuid) FROM PUBLIC, anon, authenticated;
GRANT EXECUTE ON FUNCTION public.ph_undo_nikasi_settlement(uuid) TO service_role;

-- Refresh PostgREST schema cache so new table and RPCs are immediately visible
NOTIFY pgrst, 'reload schema';
