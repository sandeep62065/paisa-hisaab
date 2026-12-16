# Step 3 Checklist (Wallets) — Paisa Hisaab / पैसा हिसाब

- [x] **DONE** — `step3.sql` (safe to run twice, additive only, RLS enabled, no data deleted, `payment_mode` kept): `ph_accounts` + 4 default wallets, `ph_transactions.account_id` backfill from `payment_mode`, `ph_transfers` with `from <> to` & `amount > 0`
- [x] **DONE** — Verification SQL queries documented for before/after row count and `account_id IS NULL` check
- [x] **DONE** — Wallet balance rule in one tested function (`db.py:compute_wallet_balance`): `opening_balance + In - Out + transfers_in - transfers_out`, respecting `opening_date` cut-off (or all entries if empty) and `as_of_date`, ignoring `ph_opening_balances`, keeping transfers out of In/Out/Counter Nikasi/daily totals
- [x] **DONE** — Wallets / वॉलेट page (`pages/wallets.py`): active wallet cards, grand total, "balance as on" date picker (IST default)
- [x] **DONE** — Wallets / वॉलेट page: Set opening balance + opening date form with clear cut-off warning
- [x] **DONE** — Wallets / वॉलेट page: Add, edit, deactivate wallets; block deleting wallets that have entries (`db.py:wallet_has_entries`, `delete_account`)
- [x] **DONE** — Wallets / वॉलेट page: Per-wallet date-wise statement with running balance, date filters, and Excel/CSV export
- [x] **DONE** — Wallets / वॉलेट page: Cash check / नकद मिलान (display-only expected vs actual vs difference, no auto-adjustment)
- [x] **DONE** — Transfer / ट्रांसफर page (`pages/transfer.py`): add, edit, delete (with confirmation) transfers between different wallets, date/wallet filters, Excel/CSV export
- [x] **DONE** — Quick Entry, Transactions (filter + edit), and Counter Nikasi updated to use Wallet dropdown (default Cash), wallet required, `payment_mode` kept in sync
- [x] **DONE** — Backup page (Excel 6 sheets + JSON 6 tables) includes `ph_accounts` and `ph_transfers`
- [x] **DONE** — Pytest tests added for balance rule, backfill mapping, and transfer/wallet validation; full suite passes
- [x] **DONE** — `docs/PROMPT_LOG.md` updated under "Step 3 Wallets", `docs/CHECKLIST_STEP3.md` created, git committed & tagged `step3-wallets`
