# Step 2 Checklist — Paisa Hisaab / पैसा हिसाब

- [x] **DONE** — `step2.sql` (safe to run multiple times, preserves existing data): adds 4 Udhaar categories + `ph_opening_balances` table with RLS enabled
- [x] **DONE** — Opening balances never counted in daily In/Out totals (`fetch_today_summary` & `ph_transactions` untouched)
- [x] **DONE** — Khata / उधार खाता page: separate `Lena hai` and `Dena hai` per person (never netted)
- [x] **DONE** — Khata / उधार खाता page: Grand totals at top + `Only Pending` filter
- [x] **DONE** — Khata / उधार खाता page: Negative balances clearly marked as extra returned / extra paid
- [x] **DONE** — Khata / उधार खाता page: Person selection shows date-wise chronological history with running balances + Excel export
- [x] **DONE** — Khata / उधार खाता page: `Purana Hisaab` displayed separately (not mixed into Lena/Dena balances)
- [x] **DONE** — Khata / उधार खाता page: Add, Edit, and Delete (with confirmation) form for Opening Balances
- [x] **DONE** — Counter Nikasi / काउंटर निकासी page: counts `Out` entries only, date & person filters, entries with reason, person-wise totals, grand total, Excel export
- [x] **DONE** — Person required for all Advance, Udhaar, and Counter Nikasi entries (Quick Entry + Edit + `db.py` validation)
- [x] **DONE** — Warning listing existing Advance/Udhaar/Counter Nikasi entries without a person
- [x] **DONE** — Report categories (including `Purana Hisaab`) locked against rename, direction change, or deactivation (`db.py` + `pages/categories.py`)
- [x] **DONE** — Paginated fetching (`_fetch_all_paginated`, 1000 rows per batch) for totals, reports, and Backup
- [x] **DONE** — `ph_opening_balances` included in Backup page & Excel export
- [x] **DONE** — India time (`Asia/Kolkata`) used for "Today" and default dates including `as_of`
