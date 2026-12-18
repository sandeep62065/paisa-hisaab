# Step 1 Checklist — Paisa Hisaab / पैसा हिसाब

- [x] **DONE** — Project structure (`app.py`, `db.py`, `ui.py`, `pages/`, `requirements.txt`, `README.md`)
- [x] **DONE** — `schema.sql` with `ph_people`, `ph_categories` (8 defaults), `ph_transactions`, and RLS enabled on all tables
- [x] **DONE** — Secrets read from `st.secrets` first with env fallback; `.streamlit/secrets.toml` excluded in `.gitignore`
- [x] **DONE** — Form resets handled via `on_click` callbacks or pre-widget reset flags (no `session_state` post-instantiation errors)
- [x] **DONE** — Password login (`APP_PASSWORD`) with 5-attempt lockout (hardened in Deploy Prep to server-wide escalating 5/10/30/60m lockout + 60m inactivity timeout) and Logout button
- [x] **DONE** — Quick Entry / तेज़ एंट्री: touch-friendly In/Out toggle, date, amount, filtered category, optional person + inline Add New Person, purpose, payment mode (default Cash), **Save** and **Save & Add Next**, live Today In/Out/Net, Last 5 entries, validation, duplicate-submit guard
- [x] **DONE** — Transactions / सभी एंट्री: date range, In/Out, category, person, payment mode, purpose search filters, bottom totals, Edit, Delete with confirmation
- [x] **DONE** — Transactions / सभी एंट्री: Export to Excel (`.xlsx`)
- [x] **DONE** — Transactions / सभी एंट्री: Export to CSV (`.csv`) *(added in Safety & Cleanup)*
- [x] **DONE** — People / लोग: add, edit, activate/deactivate
- [x] **DONE** — Categories / श्रेणियाँ: add, edit, activate/deactivate
- [x] **DONE** — Backup / बैकअप: weekly reminder note + 1-click multi-sheet Excel backup with date in filename
- [x] **DONE** — Backup / बैकअप: JSON backup download *(added in Safety & Cleanup)*
- [x] **DONE** — Indian Rupee formatting (`Rs 1,25,000`) and clean light theme
- [x] **DONE** — Accounts / Wallets balance tracking *(implemented in Step 3 Wallets; see `docs/CHECKLIST_STEP3.md`)*
- [ ] **NOT BUILT** — Monthly Budgets & Analytics Charts *(deferred to a later step)*
