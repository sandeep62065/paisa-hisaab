-- ============================================================================
-- Paisa Hisaab / पैसा हिसाब - Step 3 SQL Migration (Wallets & Transfers)
-- Safe to run multiple times. Additive only. Does not delete or drop data.
-- ============================================================================

-- 1. Wallets / Accounts table
CREATE TABLE IF NOT EXISTS ph_accounts (
    id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    name text NOT NULL UNIQUE CHECK (length(btrim(name)) > 0),
    account_type text NOT NULL CHECK (account_type IN ('Cash', 'Bank', 'UPI', 'Other')),
    opening_balance numeric(14, 2) NOT NULL DEFAULT 0,
    opening_date date,
    is_active boolean NOT NULL DEFAULT true,
    created_at timestamptz NOT NULL DEFAULT now()
);

-- Pre-insert default wallets (safe to re-run)
INSERT INTO ph_accounts (name, account_type) VALUES
    ('Cash / नकद', 'Cash'),
    ('Bank / बैंक', 'Bank'),
    ('UPI', 'UPI'),
    ('Other / अन्य', 'Other')
ON CONFLICT (name) DO NOTHING;

-- Enable RLS on ph_accounts
ALTER TABLE ph_accounts ENABLE ROW LEVEL SECURITY;

-- 2. Add nullable account_id to ph_transactions (keep payment_mode intact)
ALTER TABLE ph_transactions
    ADD COLUMN IF NOT EXISTS account_id uuid REFERENCES ph_accounts(id) ON DELETE RESTRICT;

CREATE INDEX IF NOT EXISTS idx_ph_transactions_account_id
    ON ph_transactions (account_id);

-- Backfill existing rows where account_id is still NULL using payment_mode
UPDATE ph_transactions t
SET account_id = a.id
FROM ph_accounts a
WHERE t.account_id IS NULL
  AND a.name = CASE COALESCE(t.payment_mode, 'Other')
      WHEN 'Cash' THEN 'Cash / नकद'
      WHEN 'Bank' THEN 'Bank / बैंक'
      WHEN 'UPI'  THEN 'UPI'
      ELSE 'Other / अन्य'
  END;

-- 3. Wallet Transfers table (never counted as In/Out or Counter Nikasi)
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

-- Enable RLS on ph_transfers
ALTER TABLE ph_transfers ENABLE ROW LEVEL SECURITY;
