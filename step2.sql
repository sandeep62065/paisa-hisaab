-- ============================================================================
-- Paisa Hisaab / पैसा हिसाब - Step 2 SQL Migration
-- Safe to run multiple times in Supabase SQL Editor. Does not modify existing data.
-- ============================================================================

-- 1. Add Udhaar categories (safe if already inserted)
INSERT INTO ph_categories (name, direction_type) VALUES
    ('Udhaar Diya / उधार दिया', 'Out'),
    ('Udhaar Wapas Mila / उधार वापस मिला', 'In'),
    ('Udhaar Liya / उधार लिया', 'In'),
    ('Udhaar Chukaya / उधार चुकाया', 'Out')
ON CONFLICT (name) DO NOTHING;

-- 2. Opening Balances table for old dues (never counted in daily In/Out totals)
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

-- Enable Row Level Security (RLS)
ALTER TABLE ph_opening_balances ENABLE ROW LEVEL SECURITY;
