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

## Safety and Cleanup Prompt (Current Step)
- Initialize Git with `.gitignore` excluding secrets/cache/venv, verify zero secrets tracked, commit baseline (`Steps 1 and 2 working (baseline)`) and tag `baseline-step2`.
- Create `docs/PROMPT_LOG.md`, `docs/CHECKLIST_STEP1.md`, and `docs/CHECKLIST_STEP2.md`.
- Add `tests/` with `pytest` tests (migrating & fixing `verify_app.py` timeout) and run all tests.
- Add **Export to CSV** on Transactions page and **JSON Backup** on Backup page (keeping Excel working).
- Commit (`Safety and cleanup`), tag `step2-safe`, and output a concise plain-text Verification Report.
