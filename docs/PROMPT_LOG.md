# Prompt Log — Paisa Hisaab / पैसा हिसाब

> **Note:** The Step 1 and Step 2 entries below are **reconstructed** from this conversation history. No secrets, keys, URLs, or passwords are stored in this log.

---

## Initial Setup & Preferences (Reconstructed)
- **User Goal:** Build a project to track complete personal and business money accounts ("mere paiso ka pura hisaab").
- **Chosen Preferences:**
  - Language & Currency: Hinglish + Hindi/English labels, Indian Rupee (`Rs` / `₹`) with Indian digit grouping.
  - Database: Cloud database (Supabase) with multi-device sync and password login.
  - Rollout: Build Step 1 first, then add remaining features (Udhaar/Len-Den, Budgets/Charts, etc.) step-by-step when asked.

---

## Step 1 Prompt (Reconstructed)
- Build a NEW, separate Streamlit web app called **"Paisa Hisaab / पैसा हिसाब"** for a small business owner in India (separate folder, code, password, and Supabase project).
- **Design Rules:**
  - Track only money coming IN and going OUT (no bank balances or wallet accounts).
  - Single owner data entry optimized for fast batch entry from a paper notebook.
  - Use `supabase-py` server-side with `SUPABASE_SECRET_KEY` (RLS enabled on all `ph_` tables). Read `SUPABASE_URL`, `SUPABASE_SECRET_KEY`, `APP_PASSWORD` from `st.secrets` first, falling back to environment variables. Template-only `.streamlit/secrets.toml` excluded in `.gitignore`.
  - Form resets only via `on_click` callbacks or pre-widget reset flags.
- **Scope:**
  1. Project structure: `app.py`, `db.py`, `ui.py`, `pages/`, `requirements.txt`, `README.md` (Windows beginner instructions).
  2. `schema.sql` with RLS on `ph_people`, `ph_categories` (8 default categories), and `ph_transactions`.
  3. Password login (`APP_PASSWORD`) with 5-attempt lockout and Logout button.
  4. **Quick Entry / तेज़ एंट्री**: In/Out toggle, date, amount, direction-filtered category, optional person (+ inline add), purpose, payment mode (default Cash), **Save** and **Save & Add Next**, live Today In/Out/Net, Last 5 entries, validation, duplicate-insert guard.
  5. **Transactions / सभी एंट्री**: Filters, edit/delete with confirmation, bottom totals, Export to Excel. *(CSV export added later during Safety & Cleanup.)*
  6. **People / लोग** & **Categories / श्रेणियाँ**: Add, edit, deactivate.
  7. **Backup / बैकअप**: One-click multi-sheet Excel backup with weekly reminder note. *(JSON backup added later during Safety & Cleanup.)*
  8. Indian digit grouping (`Rs 1,25,000`) and clean light theme.

### Step 1 Bugfixes During Conversation (Reconstructed)
- Started Streamlit server and added `gatherUsageStats = false` in `.streamlit/config.toml`.
- Added `_normalize_supabase_url` in `db.py` to strip trailing `/rest/v1` paths causing `PGRST125`.
- Fixed `pandas` `NaN`/`float` `len()` `TypeError` in `ui.py:build_excel_bytes` and added direct-URL login guards across pages.

---

## Step 2 Prompt (Reconstructed)
- Implement Step 2 without breaking existing features, keeping Hindi+English labels, mobile friendliness, pre-widget resets, RLS, secrets handling, and Indian Rupee formatting.
- **Scope:**
  1. `step2.sql` (safe to run twice, no data loss): Add 4 Udhaar categories (`Udhaar Diya`, `Udhaar Wapas Mila`, `Udhaar Liya`, `Udhaar Chukaya`) and `ph_opening_balances` table (RLS enabled, never counted in daily In/Out totals).
  2. **Khata / उधार खाता** page: Separate `Lena hai` and `Dena hai` per person (never netted), grand totals on top, `Only Pending` filter, negative values clearly marked as extra returned/paid, person detail date-wise history with running balances + Excel export, separate `Purana Hisaab` section, and Opening Balances Add/Edit/Delete (with confirmation).
  3. **Counter Nikasi / काउंटर निकासी** page: Count `Out` entries only, date & person filters, entries with reason, person-wise totals, grand total, Excel export.
  4. Make Person required for all Advance, Udhaar, and Counter Nikasi entries (Quick Entry + Edit), and show warning for older entries missing a person.
  5. Prevent renaming or deactivating report categories (including `Purana Hisaab`).
  6. Paginated fetching (1000+ rows) for totals, reports, and Backup; include `ph_opening_balances` in Backup Excel.
  7. Use India time (`Asia/Kolkata`) for "Today" and all default dates including `as_of`.

---

## Safety and Cleanup Prompt (Reconstructed)
- Initialize Git with `.gitignore` excluding secrets/cache/venv, verify zero secrets tracked, commit baseline (`Steps 1 and 2 working (baseline)`) and tag `baseline-step2`.
- Create `docs/PROMPT_LOG.md`, `docs/CHECKLIST_STEP1.md`, and `docs/CHECKLIST_STEP2.md`.
- Add `tests/` with `pytest` tests (migrating & fixing `verify_app.py` timeout) and run all tests.
- Add **Export to CSV** on Transactions page and **JSON Backup** on Backup page (keeping Excel working).
- Commit (`Safety and cleanup`), tag `step2-safe`, and output a concise plain-text Verification Report.

---

## Step 3 Wallets
- Re-read docs/PROMPT_LOG.md, CHECKLIST_STEP1.md, CHECKLIST_STEP2.md, run tests, verify clean git, and tag `before-wallets` first; show plan, file list, and `step3.sql` and wait for OK.
- Database (`step3.sql`, safe to run twice, additive only, RLS enabled, keep `payment_mode`):
  - `ph_accounts` (`id`, `name`, `account_type`, `opening_balance`, `opening_date`, `is_active`, `created_at`) + pre-insert Cash, Bank, UPI, Other.
  - Add nullable `account_id` on `ph_transactions`, backfill from `payment_mode`, and keep `payment_mode` synced from wallet's `account_type`.
  - `ph_transfers` (`id`, `transfer_date`, `from_account_id`, `to_account_id` different, `amount > 0`, `remarks`, `created_at`).
  - Provide SQL queries to compare before/after `ph_transactions` row counts and verify `account_id IS NULL` count is 0.
- Wallet balance rule in one tested function (`opening_balance + In - Out + transfers_in - transfers_out`, on/after `opening_date` and `<= as_of_date`, ignoring `ph_opening_balances`; transfers excluded from In/Out/Counter Nikasi/daily totals).
- New page **Wallets / वॉलेट**: active wallet cards + grand total + "balance as on" date picker (IST), Set opening balance form with cut-off warning, Add/Edit/Deactivate/safe-Delete wallets, per-wallet statement with running balance + date filters + Excel/CSV export, and display-only Cash check / नकद मिलान.
- New page **Transfer / ट्रांसफर**: add, edit, delete (with confirmation) transfers, date filters, Excel/CSV export.
- Quick Entry, Transactions (filters + edit), Counter Nikasi: Wallet dropdown (default Cash), wallet filter on Transactions, entries without a wallet disallowed.
- Backup (Excel + JSON): include `ph_accounts` and `ph_transfers`.
- Add pytest tests for balance rule, backfill mapping, and validation; run full test suite; update docs/checklists, commit `"Step 3 wallets"` with tag `step3-wallets`, and provide Verification Report + manual test plan.

---

## Step 4 Import
- Re-read `docs/PROMPT_LOG.md` and all `docs/CHECKLIST_*.md`, re-run tests, verify clean git, tag `before-import`; show plan, file list, and `step4.sql` and wait for OK.
- Database (`step4.sql`, additive only, safe to run twice, RLS enabled, no data deleted):
  - `ph_import_batches` (`id`, `created_at`, `file_name`, `rows_total`, `rows_imported`, `rows_skipped`, `status`, `undone_at`).
  - Add nullable `import_batch_id` (references `ph_import_batches`) and `updated_at` to `ph_transactions`.
- New page **Import / इम्पोर्ट**:
  - Template Excel download (`Entries` with 2 sample rows + `Instructions` live from DB in Hindi + English).
  - Upload `.xlsx` or `.csv` (max 2000 rows); accept Excel dates or `dd-mm-yyyy`/`dd/mm/yyyy`/`yyyy-mm-dd`; direction `In`/`Out`/`आया`/`गया`; case & space-insensitive name matching.
  - Step 1 Preview (nothing saved yet): `OK` / `ERROR` / `POSSIBLE DUPLICATE`, counts + Total In/Out, download error rows Excel, wallet opening-date warning, optional auto-create missing people (`Other`, listed first), optional override for duplicates.
  - Step 2 Confirm: required backup checkbox + `"Import N rows"` all-or-nothing save tagged with batch id. Never touches `ph_opening_balances`.
  - Import History + `"Undo this import"` (with confirmation), blocked if any row was edited, deleted, or locked later.
- Backup (Excel + JSON): include `ph_import_batches`.
- Add pytest tests for date/direction parsing, name matching, validation rules, duplicates, all-or-nothing rollback, wallet opening-date warning, and undo rules; run full suite; commit `"Step 4 import"` and tag `step4-import` locally (do not push without permission); provide Verification Report + 8-row manual test plan.
- Template enhancements: add live clickable Excel cell dropdowns (`_Lists` sheet) for `Date` (last 90 days), `In/Out`, `Category`, `Person`, and `Wallet`, plus `"Fill blank dates from above row"` on upload.

---

## Step 5 Nikasi Status
- Re-read `docs/PROMPT_LOG.md` and all `docs/CHECKLIST_*.md`, re-run tests, verify clean git, tag `before-nikasi-status`; show plan, file list, and `step5.sql` and wait for OK.
- Database (`step5.sql`, additive only, safe to run twice, RLS enabled, no existing data modified/deleted):
  - Add protected category `Nikasi Wapas / निकासी वापस` (`In`).
  - Create `ph_nikasi_settlements` (`id`, `nikasi_txn_id`, `settle_date`, `settle_type` `'Returned'`/`'Adjusted'`, `amount > 0`, `wallet_id`, `return_txn_id`, `remarks`, `created_at`).
  - Atomic Postgres RPC functions (`ph_settle_nikasi`, `ph_undo_nikasi_settlement`) with `FOR UPDATE` row locking, `service_role`-only execution, over-settlement block, date bounds (`>= nikasi.txn_date` and `<= IST today`), and undo order (delete settlement row first, then linked `In` transaction).
- Update **Counter Nikasi / काउंटर निकासी**: per-entry Status/Settled/Pending, date/person/wallet/status filters, grand & per-person totals (taken, returned, adjusted, pending), Settle form (defaulting to pending amount), Undo settlement (with confirmation), Excel/CSV export with status columns.
- Data protection: block editing/deleting settled Counter Nikasi entries or linked `Nikasi Wapas` transactions on Transactions page; block Step 4 Import Undo if any batch row has a Nikasi settlement or is a linked return transaction.
- Backup (Excel + JSON): include `ph_nikasi_settlements`; Khata unaffected.
- Add pytest tests for status math, date rules, atomic RPC / double-click over-settlement, Returned vs Adjusted wallet/daily impact, undo order, import undo block, and edit/delete blocks; run full suite; commit `"Step 5 nikasi status"` and tag `step5-nikasi-status` locally; show full final `step5.sql`, <=30-line plain-text Verification Report, and manual test plan.

---

## Step 6 Day Close
- Re-read `docs/PROMPT_LOG.md` and all `docs/CHECKLIST_*.md`, re-run tests, verify clean git, tag `before-day-close`; show plan, file list, and full `step6.sql` and wait for OK.
- Database (`step6.sql`, additive only, safe to run twice, RLS enabled, no data deleted):
  - `ph_day_closes` (unique `close_date`, `wallet_id`, `opening_cash`, `total_in`, `total_out`, `transfers_in`, `transfers_out`, `expected_cash`, `actual_cash >= 0`, `difference`, `remarks`, `status` `'Closed'`/`'Reopened'`, `closed_at`, `reopened_at`).
  - `ph_day_close_log` (append-only via `BEFORE UPDATE OR DELETE` trigger `trg_ph_day_close_log_append_only` raising `"The Day Close log cannot be changed."`).
  - Atomic RPC `ph_close_day(p_close_date, p_wallet_id, p_actual_cash, p_remarks)` recomputing figures from DB (no future IST date, `actual_cash >= 0`, Cash-type wallet, reject `p_close_date < opening_date`, remarks required on diff != 0, reject already Closed) and `ph_reopen_day(p_close_date, p_reason)` (reason >= 5 chars, only Closed). Restrict to `service_role`; update `ph_settle_nikasi` category check to `IS DISTINCT FROM`.
  - Lock triggers (`BEFORE INSERT OR UPDATE OR DELETE`) on `ph_transactions`, `ph_transfers`, `ph_nikasi_settlements` blocking operations touching a Closed date.
- Python preview/calculation (`compute_day_close_preview`), stale re-check (`recheck_closed_days`), and later-closed warning (`find_later_closed_dates`).
- New page **Day Close / दिन का हिसाब**: date & Cash wallet picker, preview metrics, live colored difference, remarks enforcement, `opening_date` block disabling Close button, unclosed earlier dates warning, close confirmation, read-only Closed view + Reopen form (stale later-closed warning), History table (month & difference filters, `Re-check / दोबारा जाँच` column computed once from fetched data, Excel/CSV export), and Audit Log view.
- App-level lock handling across Quick Entry, Transactions edit/delete, Transfers, Counter Nikasi settle/undo, Import (preview `ERROR` + undo block), and Wallets, naming the date, exact text `"Day is closed, reopen it on the Day Close page"`, and `st.page_link` to `pages/day_close.py`.
- Backup (Excel + JSON): include `ph_day_closes` and `ph_day_close_log`.
- Add pytest tests for calculation, rules, stale re-check, reopen warning, all write-path locks, and import preview/undo blocks; commit `"Step 6 day close"` and tag `step6-day-close` locally (do not push); show only changed/added `step6.sql` parts, <=30-line Verification Report, and manual test plan.

---

## Step 7 UI polish
- Re-read `docs/PROMPT_LOG.md` and all `docs/CHECKLIST_*.md`, re-run tests, verify clean git, tag `before-ui`; show short plan and wait for OK.
- Strict constraints: DO NOT change any business logic, calculations, database tables, SQL, saved data, page names, button labels, `db.py`, or `importer.py`. Keep Hindi + English labels, mobile friendly, pre-widget resets, no secrets in `.streamlit/config.toml`, Indian Rupee formatting, and zero external CDN/font links.
- Centralized palette in `ui.py` (`PALETTE` + CSS `:root` variables): `#1E3A8A` deep blue, `#0D9488` teal, `#3B82F6` bright blue, `#F97316` orange, `#7C3AED` purple, `#FACC15` yellow, `#16A34A` In green, `#DC2626` Out red; light teal-to-blue gradient page background with white rounded panels.
- Grouped gradient sidebar (`app.py`: Entry, Khata & Nikasi, Wallets & Transfer, Day Close, Import & Backup, Master Data) with white text, highlighted active page, and Logout at the bottom.
- Gradient header banners per page group, colored KPI cards (soft shadow + colored left border), wallet-type colored cards (red when negative), colored Quick Entry In/Out toggle & large buttons, semantic button colors (Save green, Delete red, Export orange, Clear grey outline), tinted form/tab/expander headers, centered Login hero card, and responsive mobile rules.
- Safety & performance: escape all user/DB text with `html.escape` (`ui.esc`) before any `unsafe_allow_html`; use `ui.render_styled_table` only for read-only summary tables `< 200` rows (auto-fallback to `st.dataframe`); keep `st.dataframe` (with lightweight `Styler` on `< 200` rows) for Transactions, Khata ledger, Wallet statements, Import preview, History tables, and action-selection tables.
- Add pytest test for HTML/XSS escaping (`<script>alert(1)</script>`, `<b>x</b>`), `< 200` fallback, palette & zero external links; confirm `db.py` & `importer.py` untouched via `git diff --stat`; update `docs/CHECKLIST_UI.md`, commit `"UI polish"`, tag `step7-ui` locally (do not push), and output <=20-line plain-text Verification Report.

---

## Step 7b Themes
- Run existing tests, confirm git clean, tag `before-themes`; show short plan and wait for OK.
- Extend `ui.py` with `DEFAULT_THEME = "Teal Blue"` and 5 complete named themes in `THEMES`: `"Teal Blue"` (default), `"Saffron Maroon"`, `"Green Gold"`, `"Dark"`, and `"Clean Slate"`.
- Add collapsed `"Theme / थीम"` chooser at the bottom of the sidebar above Logout (`app.py`, `ui.render_theme_chooser`), stored only in `st.session_state["ui_theme"]` (session-only, no DB changes).
- Preserve consistent money colors (`In` green, `Out` red, `Pending` orange/amber, `Difference = 0` green), strong contrast, Dark theme CSS overrides for native Streamlit widgets, zero external CDN/fonts, `html.escape` (`ui.esc`) on all user text, and keep `db.py` and `importer.py` unchanged.
- Add pytest tests for all 5 themes' variables, `DEFAULT_THEME == "Teal Blue"`, selector existence, rendering all 11 pages under every theme, and XSS escaping under every theme; update `docs/CHECKLIST_UI.md`, commit `"Theme chooser"`, tag `step7b-themes` locally (do not push), and provide <=15-line Verification Report + Dark widget checklist + `git diff --stat`.

---

## Step 7c Styles
- Run existing tests, confirm git clean, tag `before-styles`; check Streamlit version & `st.navigation(position="top")` support, show short plan, wait for OK.
- Add `DEFAULT_STYLE = "Modern Cards"` and `STYLES` dictionary in `ui.py` with 5 independent layout styles: `"Modern Cards"`, `"Bahi-Khata"`, `"Compact Pro"`, `"Soft Glass"`, and `"Big Touch"`.
- Add `"Style / रूप"` selector next to `"Theme / थीम"` inside the collapsed sidebar expander (`ui.render_look_choosers`) plus an on-page top-right `"🎨 Look / रूप"` popover (`ui.render_page_header`), `?style=default` & `?theme=default` URL resets (`ui.apply_query_param_resets`), and `initial_sidebar_state="expanded"` when `Big Touch` is active (`app.py`).
- Use `st.navigation(..., position="top")` for `"Big Touch"` only (verified supported in Streamlit `1.68.0`), keeping grouped sidebar navigation for all other styles, with `db.py` and `importer.py` untouched.
- Add pytest tests for all style keys, `DEFAULT_STYLE == "Modern Cards"`, selectors, `?style=default`/`?theme=default` reset, mid-session sidebar <-> `Big Touch` switching preserving login/page/inputs, rendering all 11 pages across all 5 styles + 2 (`Bahi-Khata`/`Big Touch` + `Dark`) combinations, and XSS escaping; update `docs/CHECKLIST_UI.md`, commit `"Style chooser"`, tag `step7c-styles` locally (do not push), and provide <=15-line Verification Report + `git diff --stat`.
- Finalized `"Official Navy"` + `"Modern Cards"` as permanent look and removed theme/style chooser code and non-default variants from `ui.py` and `app.py`.

---

## Deploy prep
- Confirm clean git, re-read docs/checklists, run tests, and tag `before-deploy-prep`; show short plan and wait for OK.
- **Login hardening (`ui.py`, `app.py`):**
  - Process-wide failed-attempt & lockout tracker (`@st.cache_resource` + `threading.Lock`) shared across browser refreshes and sessions.
  - After 5 failed attempts total, lock all logins for **5 minutes** (`300s`), escalating to **10, 30, 60 minutes** if failures continue; bilingual Hindi + English remaining-time message; reset attempts & escalation stage on correct `hmac.compare_digest` login; never log or display typed passwords.
  - Preserve per-session login state, Logout button, and existing tests; add **60-minute inactivity auto-logout** (`enforce_inactivity_timeout`); add pytest tests for global lockout, escalating lockouts, correct-login reset, and inactivity timeout.
- **Secrets & git history check:** verify `.streamlit/secrets.toml` / `.env` / keys are excluded via `git ls-files`, and search entire git history (`git log --all`) for `sb_secret_` and `SUPABASE_SECRET_KEY=`.
- **Dependencies & templates:** pin tested versions in `requirements.txt`, create `.streamlit/secrets.example.toml` with placeholders only, and update `README.md` with Python version note (`Python 3.12`), **Deploy** instructions (private repo, Streamlit Community Cloud, Secrets paste, first-run check), and **Security notes** (14+ char password, private repo, weekly backup, key rotation).
- **Docs & git:** append prompt under `"Deploy prep"`, update checklists, commit `"Deploy prep and login hardening"` with tag `step8-deploy-prep` locally (do NOT push), and provide a <=20-line plain-text Verification Report.

---

## Step 9 Restore
- Re-read `docs/PROMPT_LOG.md` and `docs/CHECKLIST_*.md`, re-run tests, confirm git clean, tag `before-restore`; show short plan, full SQL, and honest request-size limits before editing.
- **JSON manifest (`db.py`, `pages/backup.py`):** add `manifest` (format version, IST creation timestamp, per-table row counts, wallet balance snapshots, total In & total Out) while keeping Excel backup and older pre-manifest JSON backups compatible (accepted with warning).
- **Restore page (`pages/restore.py`) & atomic RPC (`step9.sql:ph_restore_backup`):**
  - Disabled by default (`ENABLE_RESTORE = "true"` required in `st.secrets` or env; hidden from `app.py` menu and refused by `pages/restore.py`, `db.py`, and `ph_restore_backup` when disabled).
  - Single shared password verifier (`ui.verify_app_password`) used by both Login and Restore (no duplicate comparison; never logs passwords). Lockout tuning: global escalating lock capped at 30 minutes (`5, 10, 30`), resetting failure counters after 60 minutes without a failed attempt.
  - Step 1 Validate (read-only): file size/row limits (`2.0 MB` / `10,000` rows), JSON structure, all 10 tables & all 85 columns, manifest match, unique UUIDs, foreign-key references, DB value constraints, protected categories, and Cash wallet check.
  - Step 2 Restore: only when target DB is empty or holds untouched `schema.sql` seeded defaults (deleted inside transaction only after pre-delete validation passes); preserves original UUIDs in dependency order (`ph_day_closes` last so Day Close triggers do not block); post-insert `ROW_COUNT` check rolls back on mismatch; requires typing `RESTORE` + re-entering `APP_PASSWORD`.
  - Step 3 Verify: compares table counts, wallet balances, total In/Out, Counter Nikasi statuses, and closed dates against backup/manifest (`PASS`/`FAIL`).
- **Danger test helper:** `docs/danger/reset_for_restore_test.sql` (not wired into app; starts with `DO $$ BEGIN RAISE EXCEPTION ...` guard).
- **Tests, docs & git:** add SQL/backup/restore column-completeness test, round-trip restore test, negative validation/non-empty/double-click/legacy tests, `ENABLE_RESTORE` on/off tests, and 30-min cap + 60-min reset auth tests; update `README.md` (`Restore` section), create `docs/CHECKLIST_STEP9.md`, commit `"Step 9 restore"`, tag `step9-restore` locally (do not push).
