-- ============================================================================
-- DANGER! DANGER! DANGER!
-- TEST-ONLY SCRIPT: docs/danger/reset_for_restore_test.sql
--
-- THIS PERMANENTLY DELETES EVERY ROW IN ALL 10 Paisa Hisaab (ph_*) TABLES,
-- INCLUDING DEFAULT CATEGORIES, DEFAULT WALLETS, TRANSACTIONS, KHATA, NIKASI,
-- AND THE DAY CLOSE AUDIT LOG!
--
-- NEVER RUN THIS ON REAL / LIVE BUSINESS DATA!
-- Do NOT wire this file into the Streamlit app.
-- ============================================================================

DO $$
BEGIN
    RAISE EXCEPTION 'Remove this guard only if you are sure you are on TEST data';
END
$$;

TRUNCATE TABLE
    public.ph_day_close_log,
    public.ph_day_closes,
    public.ph_nikasi_settlements,
    public.ph_transfers,
    public.ph_opening_balances,
    public.ph_transactions,
    public.ph_import_batches,
    public.ph_accounts,
    public.ph_categories,
    public.ph_people
RESTART IDENTITY;
