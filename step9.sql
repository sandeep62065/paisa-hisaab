-- ============================================================================
-- Paisa Hisaab / पैसा हिसाब - Step 9 SQL Migration (Atomic Restore from JSON)
-- Safe to run multiple times. Additive only. Does not delete existing data
-- unless called intentionally on an empty/untouched-defaults DB via RPC.
-- ============================================================================

CREATE OR REPLACE FUNCTION public.ph_restore_backup(
    p_payload jsonb,
    p_enabled boolean DEFAULT false
)
RETURNS jsonb
LANGUAGE plpgsql
SET search_path = public
AS $$
DECLARE
    v_tables jsonb;
    v_people jsonb;
    v_categories jsonb;
    v_accounts jsonb;
    v_import_batches jsonb;
    v_transactions jsonb;
    v_opening_balances jsonb;
    v_transfers jsonb;
    v_nikasi_settlements jsonb;
    v_day_closes jsonb;
    v_day_close_log jsonb;

    v_tname text;
    v_req_cat text;
    v_del_id uuid;

    c_people integer := 0;
    c_categories integer := 0;
    c_accounts integer := 0;
    c_import_batches integer := 0;
    c_transactions integer := 0;
    c_opening_balances integer := 0;
    c_transfers integer := 0;
    c_nikasi_settlements integer := 0;
    c_day_closes integer := 0;
    c_day_close_log integer := 0;
BEGIN
    IF NOT COALESCE(p_enabled, false) THEN
        RAISE EXCEPTION 'Restore is disabled. Set ENABLE_RESTORE = "true" in secrets or env to run restore.';
    END IF;

    IF p_payload IS NULL OR jsonb_typeof(p_payload) IS DISTINCT FROM 'object' THEN
        RAISE EXCEPTION 'Invalid restore payload: expected a JSON object.';
    END IF;

    v_tables := p_payload->'tables';
    IF v_tables IS NULL OR jsonb_typeof(v_tables) IS DISTINCT FROM 'object' THEN
        RAISE EXCEPTION 'Invalid restore payload: missing "tables" object.';
    END IF;

    -- Validate all 10 tables exist and are JSON arrays BEFORE locking/deleting anything
    FOREACH v_tname IN ARRAY ARRAY[
        'ph_people',
        'ph_categories',
        'ph_accounts',
        'ph_import_batches',
        'ph_transactions',
        'ph_opening_balances',
        'ph_transfers',
        'ph_nikasi_settlements',
        'ph_day_closes',
        'ph_day_close_log'
    ] LOOP
        IF NOT (v_tables ? v_tname) OR jsonb_typeof(v_tables->v_tname) IS DISTINCT FROM 'array' THEN
            RAISE EXCEPTION 'Invalid restore payload: table "%" must be a JSON array.', v_tname;
        END IF;
    END LOOP;

    v_people := v_tables->'ph_people';
    v_categories := v_tables->'ph_categories';
    v_accounts := v_tables->'ph_accounts';
    v_import_batches := v_tables->'ph_import_batches';
    v_transactions := v_tables->'ph_transactions';
    v_opening_balances := v_tables->'ph_opening_balances';
    v_transfers := v_tables->'ph_transfers';
    v_nikasi_settlements := v_tables->'ph_nikasi_settlements';
    v_day_closes := v_tables->'ph_day_closes';
    v_day_close_log := v_tables->'ph_day_close_log';

    -- Validate minimum categories (including all 9 protected report categories) & Cash wallet BEFORE deleting seeded defaults
    IF jsonb_array_length(v_categories) < 1 THEN
        RAISE EXCEPTION 'Restore payload must include at least one row in ph_categories.';
    END IF;

    FOREACH v_req_cat IN ARRAY ARRAY[
        'Advance Diya / एडवांस दिया',
        'Advance Wapas / एडवांस वापस',
        'Purana Hisaab / पुराना हिसाब',
        'Counter Nikasi / काउंटर निकासी',
        'Udhaar Diya / उधार दिया',
        'Udhaar Wapas Mila / उधार वापस मिला',
        'Udhaar Liya / उधार लिया',
        'Udhaar Chukaya / उधार चुकाया',
        'Nikasi Wapas / निकासी वापस'
    ] LOOP
        IF NOT EXISTS (
            SELECT 1
            FROM jsonb_array_elements(v_categories) AS elem
            WHERE elem->>'name' = v_req_cat
        ) THEN
            RAISE EXCEPTION 'Restore payload is missing required protected category: "%".', v_req_cat;
        END IF;
    END LOOP;

    IF NOT EXISTS (
        SELECT 1
        FROM jsonb_array_elements(v_accounts) AS elem
        WHERE elem->>'account_type' = 'Cash'
    ) THEN
        RAISE EXCEPTION 'Restore payload must include at least one wallet of type "Cash" in ph_accounts.';
    END IF;

    -- Lock all target tables to prevent concurrent writes or double-click races
    LOCK TABLE
        public.ph_people,
        public.ph_categories,
        public.ph_accounts,
        public.ph_import_batches,
        public.ph_transactions,
        public.ph_opening_balances,
        public.ph_transfers,
        public.ph_nikasi_settlements,
        public.ph_day_closes,
        public.ph_day_close_log
    IN SHARE ROW EXCLUSIVE MODE;

    -- Refuse if any operational table already has data
    IF EXISTS (SELECT 1 FROM public.ph_people)
       OR EXISTS (SELECT 1 FROM public.ph_import_batches)
       OR EXISTS (SELECT 1 FROM public.ph_transactions)
       OR EXISTS (SELECT 1 FROM public.ph_opening_balances)
       OR EXISTS (SELECT 1 FROM public.ph_transfers)
       OR EXISTS (SELECT 1 FROM public.ph_nikasi_settlements)
       OR EXISTS (SELECT 1 FROM public.ph_day_closes)
       OR EXISTS (SELECT 1 FROM public.ph_day_close_log) THEN
        RAISE EXCEPTION 'Target database is not empty. Restore is only allowed on an empty database.';
    END IF;

    -- Allow only 0 rows OR untouched schema.sql default categories
    IF EXISTS (
        SELECT 1
        FROM public.ph_categories c
        WHERE NOT (
            c.is_active = true
            AND (c.name, c.direction_type) IN (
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
            )
        )
    ) THEN
        RAISE EXCEPTION 'Target database already has custom or modified categories. Restore refused.';
    END IF;

    -- Allow only 0 rows OR untouched schema.sql default wallets
    IF EXISTS (
        SELECT 1
        FROM public.ph_accounts a
        WHERE NOT (
            a.is_active = true
            AND a.opening_balance = 0
            AND a.opening_date IS NULL
            AND (a.name, a.account_type) IN (
                ('Cash / नकद', 'Cash'),
                ('Bank / बैंक', 'Bank'),
                ('UPI', 'UPI'),
                ('Other / अन्य', 'Other')
            )
        )
    ) THEN
        RAISE EXCEPTION 'Target database already has custom or modified wallets. Restore refused.';
    END IF;

    -- Replace untouched seeded defaults with backup's original IDs (row-by-row PK WHERE satisfies pg_safeupdate)
    FOR v_del_id IN SELECT id FROM public.ph_categories LOOP
        DELETE FROM public.ph_categories WHERE id = v_del_id;
    END LOOP;
    FOR v_del_id IN SELECT id FROM public.ph_accounts LOOP
        DELETE FROM public.ph_accounts WHERE id = v_del_id;
    END LOOP;

    -- Insert in dependency order (ph_day_closes inserted after transactions/transfers/settlements)
    INSERT INTO public.ph_people (id, name, mobile, person_type, is_active, created_at)
    SELECT
        x.id,
        x.name,
        x.mobile,
        COALESCE(x.person_type, 'Other'),
        COALESCE(x.is_active, true),
        COALESCE(x.created_at, now())
    FROM jsonb_to_recordset(v_people) AS x(
        id uuid,
        name text,
        mobile text,
        person_type text,
        is_active boolean,
        created_at timestamptz
    );
    GET DIAGNOSTICS c_people = ROW_COUNT;

    INSERT INTO public.ph_categories (id, name, direction_type, is_active, created_at)
    SELECT
        x.id,
        x.name,
        COALESCE(x.direction_type, 'Both'),
        COALESCE(x.is_active, true),
        COALESCE(x.created_at, now())
    FROM jsonb_to_recordset(v_categories) AS x(
        id uuid,
        name text,
        direction_type text,
        is_active boolean,
        created_at timestamptz
    );
    GET DIAGNOSTICS c_categories = ROW_COUNT;

    INSERT INTO public.ph_accounts (id, name, account_type, opening_balance, opening_date, is_active, created_at)
    SELECT
        x.id,
        x.name,
        x.account_type,
        COALESCE(x.opening_balance, 0)::numeric(14, 2),
        x.opening_date,
        COALESCE(x.is_active, true),
        COALESCE(x.created_at, now())
    FROM jsonb_to_recordset(v_accounts) AS x(
        id uuid,
        name text,
        account_type text,
        opening_balance numeric,
        opening_date date,
        is_active boolean,
        created_at timestamptz
    );
    GET DIAGNOSTICS c_accounts = ROW_COUNT;

    INSERT INTO public.ph_import_batches (id, created_at, file_name, rows_total, rows_imported, rows_skipped, status, undone_at)
    SELECT
        x.id,
        COALESCE(x.created_at, now()),
        x.file_name,
        x.rows_total,
        x.rows_imported,
        x.rows_skipped,
        COALESCE(x.status, 'Imported'),
        x.undone_at
    FROM jsonb_to_recordset(v_import_batches) AS x(
        id uuid,
        created_at timestamptz,
        file_name text,
        rows_total integer,
        rows_imported integer,
        rows_skipped integer,
        status text,
        undone_at timestamptz
    );
    GET DIAGNOSTICS c_import_batches = ROW_COUNT;

    INSERT INTO public.ph_transactions (
        id, txn_date, direction, amount, category_id, person_id, account_id,
        import_batch_id, payment_mode, purpose, remarks, created_at, updated_at
    )
    SELECT
        x.id,
        x.txn_date,
        x.direction,
        x.amount::numeric(12, 2),
        x.category_id,
        x.person_id,
        x.account_id,
        x.import_batch_id,
        COALESCE(x.payment_mode, 'Cash'),
        x.purpose,
        x.remarks,
        COALESCE(x.created_at, now()),
        x.updated_at
    FROM jsonb_to_recordset(v_transactions) AS x(
        id uuid,
        txn_date date,
        direction text,
        amount numeric,
        category_id uuid,
        person_id uuid,
        account_id uuid,
        import_batch_id uuid,
        payment_mode text,
        purpose text,
        remarks text,
        created_at timestamptz,
        updated_at timestamptz
    );
    GET DIAGNOSTICS c_transactions = ROW_COUNT;

    INSERT INTO public.ph_opening_balances (id, person_id, kind, amount, as_of, remarks, created_at)
    SELECT
        x.id,
        x.person_id,
        x.kind,
        x.amount::numeric(12, 2),
        x.as_of,
        x.remarks,
        COALESCE(x.created_at, now())
    FROM jsonb_to_recordset(v_opening_balances) AS x(
        id uuid,
        person_id uuid,
        kind text,
        amount numeric,
        as_of date,
        remarks text,
        created_at timestamptz
    );
    GET DIAGNOSTICS c_opening_balances = ROW_COUNT;

    INSERT INTO public.ph_transfers (id, transfer_date, from_account_id, to_account_id, amount, remarks, created_at)
    SELECT
        x.id,
        x.transfer_date,
        x.from_account_id,
        x.to_account_id,
        x.amount::numeric(12, 2),
        x.remarks,
        COALESCE(x.created_at, now())
    FROM jsonb_to_recordset(v_transfers) AS x(
        id uuid,
        transfer_date date,
        from_account_id uuid,
        to_account_id uuid,
        amount numeric,
        remarks text,
        created_at timestamptz
    );
    GET DIAGNOSTICS c_transfers = ROW_COUNT;

    INSERT INTO public.ph_nikasi_settlements (
        id, nikasi_txn_id, settle_date, settle_type, amount, wallet_id, return_txn_id, remarks, created_at
    )
    SELECT
        x.id,
        x.nikasi_txn_id,
        x.settle_date,
        x.settle_type,
        x.amount::numeric(12, 2),
        x.wallet_id,
        x.return_txn_id,
        x.remarks,
        COALESCE(x.created_at, now())
    FROM jsonb_to_recordset(v_nikasi_settlements) AS x(
        id uuid,
        nikasi_txn_id uuid,
        settle_date date,
        settle_type text,
        amount numeric,
        wallet_id uuid,
        return_txn_id uuid,
        remarks text,
        created_at timestamptz
    );
    GET DIAGNOSTICS c_nikasi_settlements = ROW_COUNT;

    INSERT INTO public.ph_day_closes (
        id, close_date, wallet_id, opening_cash, total_in, total_out,
        transfers_in, transfers_out, expected_cash, actual_cash, difference,
        remarks, status, closed_at, reopened_at
    )
    SELECT
        x.id,
        x.close_date,
        x.wallet_id,
        x.opening_cash::numeric(14, 2),
        x.total_in::numeric(14, 2),
        x.total_out::numeric(14, 2),
        x.transfers_in::numeric(14, 2),
        x.transfers_out::numeric(14, 2),
        x.expected_cash::numeric(14, 2),
        x.actual_cash::numeric(14, 2),
        x.difference::numeric(14, 2),
        x.remarks,
        x.status,
        COALESCE(x.closed_at, now()),
        x.reopened_at
    FROM jsonb_to_recordset(v_day_closes) AS x(
        id uuid,
        close_date date,
        wallet_id uuid,
        opening_cash numeric,
        total_in numeric,
        total_out numeric,
        transfers_in numeric,
        transfers_out numeric,
        expected_cash numeric,
        actual_cash numeric,
        difference numeric,
        remarks text,
        status text,
        closed_at timestamptz,
        reopened_at timestamptz
    );
    GET DIAGNOSTICS c_day_closes = ROW_COUNT;

    INSERT INTO public.ph_day_close_log (
        id, close_date, action, reason, expected_cash, actual_cash, difference, created_at
    )
    SELECT
        x.id,
        x.close_date,
        x.action,
        x.reason,
        x.expected_cash::numeric(14, 2),
        x.actual_cash::numeric(14, 2),
        x.difference::numeric(14, 2),
        COALESCE(x.created_at, now())
    FROM jsonb_to_recordset(v_day_close_log) AS x(
        id uuid,
        close_date date,
        action text,
        reason text,
        expected_cash numeric,
        actual_cash numeric,
        difference numeric,
        created_at timestamptz
    );
    GET DIAGNOSTICS c_day_close_log = ROW_COUNT;

    -- Verify inserted row counts match JSON array lengths (raises & rolls back all on mismatch)
    IF c_people IS DISTINCT FROM jsonb_array_length(v_people)
       OR c_categories IS DISTINCT FROM jsonb_array_length(v_categories)
       OR c_accounts IS DISTINCT FROM jsonb_array_length(v_accounts)
       OR c_import_batches IS DISTINCT FROM jsonb_array_length(v_import_batches)
       OR c_transactions IS DISTINCT FROM jsonb_array_length(v_transactions)
       OR c_opening_balances IS DISTINCT FROM jsonb_array_length(v_opening_balances)
       OR c_transfers IS DISTINCT FROM jsonb_array_length(v_transfers)
       OR c_nikasi_settlements IS DISTINCT FROM jsonb_array_length(v_nikasi_settlements)
       OR c_day_closes IS DISTINCT FROM jsonb_array_length(v_day_closes)
       OR c_day_close_log IS DISTINCT FROM jsonb_array_length(v_day_close_log) THEN
        RAISE EXCEPTION 'Restore row-count verification failed; rolling back entire restore.';
    END IF;

    RETURN jsonb_build_object(
        'ph_people', c_people,
        'ph_categories', c_categories,
        'ph_accounts', c_accounts,
        'ph_import_batches', c_import_batches,
        'ph_transactions', c_transactions,
        'ph_opening_balances', c_opening_balances,
        'ph_transfers', c_transfers,
        'ph_nikasi_settlements', c_nikasi_settlements,
        'ph_day_closes', c_day_closes,
        'ph_day_close_log', c_day_close_log
    );
END;
$$;

REVOKE EXECUTE ON FUNCTION public.ph_restore_backup(jsonb, boolean) FROM PUBLIC, anon, authenticated;
GRANT EXECUTE ON FUNCTION public.ph_restore_backup(jsonb, boolean) TO service_role;

NOTIFY pgrst, 'reload schema';
