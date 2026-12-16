# Step 4 Checklist (Excel / CSV Import) — Paisa Hisaab / पैसा हिसाब

- [x] **DONE** — `step4.sql` (additive only, safe to run twice, RLS enabled, no data deleted): `ph_import_batches` table + `ph_transactions.import_batch_id` + `ph_transactions.updated_at`
- [x] **DONE** — Template download (`importer.py:build_import_template_bytes`): `.xlsx` with `Entries` (2 sample rows) and live `Instructions` (Hindi+English, live categories & wallets)
- [x] **DONE** — Upload `.xlsx` or `.csv` (max 2000 rows per file)
- [x] **DONE** — Flexible date parsing (`dd-mm-yyyy`, `dd/mm/yyyy`, `yyyy-mm-dd`, Excel dates, future date rejected), direction parsing (`In`/`Out`/`आया`/`गया`), case & space-insensitive matching for Category/Person/Wallet
- [x] **DONE** — Step 1 Preview (nothing saved yet): per-row `OK` / `ERROR` / `POSSIBLE DUPLICATE`, counts + import Total In/Out, download error rows Excel
- [x] **DONE** — Validation rules: non-future date, amount > 0, valid direction, category active & direction match, wallet default Cash if blank, person required for Advance/Udhaar/Counter Nikasi, unknown person error unless "Create missing people automatically" is ticked (listed in preview first as type `Other`)
- [x] **DONE** — Wallet opening-date warning shown when rows predate wallet `opening_date`
- [x] **DONE** — Duplicates skipped by default, with checkbox to import anyway
- [x] **DONE** — Step 2 Confirm: required "I have taken a backup" checkbox, "Import N rows" all-or-nothing save tagged with `import_batch_id`
- [x] **DONE** — Explicit notice & isolation: `ph_opening_balances` is never touched by import
- [x] **DONE** — Import History & Undo (`db.py:undo_import_batch`): deletes batch rows and marks `Undone` (with confirmation); blocks undo if any row was edited (`updated_at`), deleted, or locked later
- [x] **DONE** — Backup page (`pages/backup.py`) Excel (7 sheets) and JSON (7 tables) include `ph_import_batches`
- [x] **DONE** — Step 4 pytest tests added & full suite passes (16/16)
- [x] **DONE** — `docs/PROMPT_LOG.md` updated under "Step 4 Import", `docs/CHECKLIST_STEP4.md` created, local git committed `"Step 4 import"` and tagged `step4-import` (not pushed to GitHub)
