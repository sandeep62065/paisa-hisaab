# Step 5 Checklist (Counter Nikasi Status) — Paisa Hisaab / पैसा हिसाब

- [x] **DONE** — `step5.sql` (additive only, safe to run twice, RLS enabled, no data deleted): `Nikasi Wapas / निकासी वापस` (`In`) category + `ph_nikasi_settlements` table + atomic Postgres RPCs (`ph_settle_nikasi`, `ph_undo_nikasi_settlement`) with `FOR UPDATE` row locking and `service_role` execute grant
- [x] **DONE** — Status & pending calculation (`db.py:compute_nikasi_entry_status`): `Pending`, `Partly settled`, `Settled`; over-settlement blocked both in `db.py` and in `ph_settle_nikasi`
- [x] **DONE** — `Returned` settlement creates linked `Nikasi Wapas` `In` transaction in selected wallet with same person (`return_txn_id`), updating wallet balance and daily `In` total without affecting Khata
- [x] **DONE** — `Adjusted` settlement creates no transaction and does not affect wallet balance or daily In/Out totals
- [x] **DONE** — `Nikasi Wapas / निकासी वापस` added to `PROTECTED_REPORT_CATEGORIES` (cannot be renamed or deactivated)
- [x] **DONE** — Date rules enforced in both `db.py` and `ph_settle_nikasi` and `pages/counter_nikasi.py`: settlement date >= Nikasi entry date and <= IST today
- [x] **DONE** — Atomic Undo (`ph_undo_nikasi_settlement`): deletes settlement row first, then linked `In` transaction (if `Returned`), all in one Postgres transaction
- [x] **DONE** — Counter Nikasi page (`pages/counter_nikasi.py`): per-entry Status/Settled/Pending, date/person/wallet/status filters, grand & per-person totals (taken, returned, adjusted, pending), Settle & Undo forms, Excel/CSV export with status columns
- [x] **DONE** — Data protection: editing or deleting settled Counter Nikasi entries or linked `Nikasi Wapas` transactions blocked in `db.py` and `pages/transactions.py`
- [x] **DONE** — Import Undo protection (`db.py:undo_import_batch`): blocks undo if any batch transaction has a Nikasi settlement or is a linked return transaction
- [x] **DONE** — Backup page (`pages/backup.py`) Excel (8 sheets) and JSON (8 tables) include `ph_nikasi_settlements`
- [x] **DONE** — Step 5 pytest tests added (status, date rules, atomic RPC/double-click, undo order, import undo block, edit/delete blocks) & full suite passes (19/19)
- [x] **DONE** — `docs/PROMPT_LOG.md` updated under "Step 5 Nikasi Status", `docs/CHECKLIST_STEP5.md` created, local git committed `"Step 5 nikasi status"` and tagged `step5-nikasi-status` (not pushed to GitHub)
