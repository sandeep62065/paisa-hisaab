# Paisa Hisaab / पैसा हिसाब

A simple, fast, mobile- and laptop-friendly **personal & business money In/Out record book** built with Python, Streamlit, and Supabase (Postgres).

---

## Project Files

- `app.py` — Main entry point (login gate, sidebar navigation, logout).
- `db.py` — All Supabase database queries and configuration loading (`st.secrets` -> environment variable fallback).
- `ui.py` — Shared styling, Indian Rupee formatting (`Rs 1,25,000`), login/lockout, and Excel builder.
- `schema.sql` — Full SQL schema for fresh setup (`ph_people`, `ph_categories`, `ph_accounts`, `ph_transactions`, `ph_opening_balances`, `ph_transfers`, default data, RLS).
- `step2.sql` — Safe incremental Step 2 SQL migration.
- `step3.sql` — Safe incremental Step 3 SQL migration (Wallets, `account_id` backfill, Transfers).
- `pages/quick_entry.py` — **Quick Entry / तेज़ एंट्री** (main fast notebook-entry screen).
- `pages/transactions.py` — **Transactions / सभी एंट्री** (filters, totals, edit/delete, Excel & CSV export).
- `pages/khata.py` — **Khata / उधार खाता** (Lena/Dena balances, date-wise history, opening balances).
- `pages/counter_nikasi.py` — **Counter Nikasi / काउंटर निकासी** (person-wise counter withdrawals report).
- `pages/wallets.py` — **Wallets / वॉलेट** (balances as-on date, statements, cash check, opening balance, wallet management).
- `pages/transfer.py` — **Transfer / ट्रांसफर** (wallet-to-wallet transfers).
- `pages/people.py` — **People / लोग** (add, edit, activate/deactivate people).
- `pages/categories.py` — **Categories / श्रेणियाँ** (add, edit, activate/deactivate categories).
- `pages/backup.py` — **Backup / बैकअप** (one-click weekly multi-sheet Excel backup).
- `.streamlit/secrets.toml` — Template for your Supabase URL, Secret Key, and App Password (**never share or commit this file**).

---

## Beginner Setup & Run Guide (Windows)

### Step 1: Create a NEW Supabase Project
1. Go to [supabase.com](https://supabase.com) and create a **new** project (for example, `paisa-hisaab`) — keep it separate from any other project.
2. Open **SQL Editor** in your new Supabase project, paste the entire contents of `schema.sql`, and click **Run**.
3. Go to **Project Settings -> API Keys** (or **Data API / API Keys**):
   - Copy your **Project URL** (looks like `https://xxxxxxxxxxxx.supabase.co`).
   - Copy your **Secret key** (starts with `sb_secret_...`). Do **not** use the publishable/anon key because RLS is enabled on all tables.

### Step 2: Fill in `.streamlit/secrets.toml`
1. Open `.streamlit/secrets.toml` in Notepad or VS Code.
2. Replace the placeholders with your real values:
   ```toml
   SUPABASE_URL = "https://your-real-project-id.supabase.co"
   SUPABASE_SECRET_KEY = "sb_secret_your_real_secret_key"
   APP_PASSWORD = "your_new_strong_password"
   ```
3. Save the file.

### Step 3: Create Virtual Environment & Install Packages (First Time Only)
Open **Command Prompt** or **PowerShell** inside the project folder (`paisa hisaab`):

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
```

*(If PowerShell blocks `Activate.ps1`, use Command Prompt `cmd` and run `.venv\Scripts\activate.bat` instead.)*

### Step 4: Run the App
Inside the activated virtual environment:

```powershell
streamlit run app.py
```

Your browser will open automatically at `http://localhost:8501`.

### Using on Mobile (Same Wi-Fi)
When Streamlit starts, it prints a **Network URL** (for example `http://192.168.1.10:8501`). Open that address on your phone browser (while connected to the same Wi-Fi) to enter entries from your phone!
