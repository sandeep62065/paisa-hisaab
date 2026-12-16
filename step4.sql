-- ============================================================================
-- Paisa Hisaab / पैसा हिसाब - Step 4 SQL Migration (Excel / CSV Import)
-- Safe to run multiple times. Additive only. Does not delete or drop data.
-- ============================================================================

-- 1. Import batches history table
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

-- Enable RLS on ph_import_batches
ALTER TABLE ph_import_batches ENABLE ROW LEVEL SECURITY;

-- 2. Add nullable import_batch_id and updated_at to ph_transactions
ALTER TABLE ph_transactions
    ADD COLUMN IF NOT EXISTS import_batch_id uuid REFERENCES ph_import_batches(id) ON DELETE SET NULL;

ALTER TABLE ph_transactions
    ADD COLUMN IF NOT EXISTS updated_at timestamptz;

CREATE INDEX IF NOT EXISTS idx_ph_transactions_import_batch_id
    ON ph_transactions (import_batch_id);
