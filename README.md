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
- `step4.sql` — Safe incremental Step 4 SQL migration (Excel/CSV import batches & undo support).
- `step5.sql` — Safe incremental Step 5 SQL migration (Counter Nikasi settlements & atomic RPCs).
- `step6.sql` — Safe incremental Step 6 SQL migration (Day Close, append-only log, date-lock triggers).
- `importer.py` — Excel/CSV import parsing, validation, duplicate detection, and batch undo logic.
- `pages/quick_entry.py` — **Quick Entry / तेज़ एंट्री** (main fast notebook-entry screen).
- `pages/transactions.py` — **Transactions / सभी एंट्री** (filters, totals, edit/delete, Excel & CSV export).
- `pages/khata.py` — **Khata / उधार खाता** (Lena/Dena balances, date-wise history, opening balances).
- `pages/counter_nikasi.py` — **Counter Nikasi / काउंटर निकासी** (person-wise counter withdrawals, settlements, status).
- `pages/wallets.py` — **Wallets / वॉलेट** (balances as-on date, statements, cash check, opening balance, wallet management).
- `pages/transfer.py` — **Transfer / ट्रांसफर** (wallet-to-wallet transfers).
- `pages/day_close.py` — **Day Close / दिन का हिसाब** (end-of-day cash count, date lock, reopen with audit log).
- `pages/import_data.py` — **Import / इम्पोर्ट** (Excel/CSV batch import with preview and undo).
- `pages/people.py` — **People / लोग** (add, edit, activate/deactivate people).
- `pages/categories.py` — **Categories / श्रेणियाँ** (add, edit, activate/deactivate categories).
- `pages/backup.py` — **Backup / बैकअप** (one-click multi-sheet Excel & JSON backup).
- `.streamlit/secrets.example.toml` — Safe template file with placeholders only (**never commit `.streamlit/secrets.toml`**).

---

## Beginner Setup & Run Guide (Windows)

### Step 1: Create a NEW Supabase Project
1. Go to [supabase.com](https://supabase.com) and create a **new** project (for example, `paisa-hisaab`) — keep it separate from any other project.
2. Open **SQL Editor** in your new Supabase project, paste the entire contents of `schema.sql`, and click **Run**.
3. Go to **Project Settings -> API Keys** (or **Data API / API Keys**):
   - Copy your **Project URL** (looks like `https://xxxxxxxxxxxx.supabase.co`).
   - Copy your **Secret key** (starts with `sb_secret_...`). Do **not** use the publishable/anon key because RLS is enabled on all tables.

### Step 2: Create and Fill `.streamlit/secrets.toml`
1. Copy `.streamlit/secrets.example.toml` to `.streamlit/secrets.toml`:
   ```powershell
   copy .streamlit\secrets.example.toml .streamlit\secrets.toml
   ```
2. Open `.streamlit/secrets.toml` in Notepad or VS Code and replace the placeholders with your real values:
   ```toml
   SUPABASE_URL = "https://your-real-project-id.supabase.co"
   SUPABASE_SECRET_KEY = "sb_secret_your_real_secret_key"
   APP_PASSWORD = "your_strong_14_plus_char_password"
   ```
3. Save the file. (`.streamlit/secrets.toml` is listed in `.gitignore`, so it stays private on your PC.)

### Step 3: Create Virtual Environment & Install Packages (First Time Only)
- **Recommended Python version:** **Python 3.12** (tested with `Python 3.12.6` and pinned versions in `requirements.txt`).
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

### Running Automated Tests
```powershell
.\.venv\Scripts\python.exe -m pytest -v
```

---

## Deploy (Streamlit Community Cloud)

1. **Keep your GitHub repository PRIVATE:**
   - Before deploying, make sure your GitHub repo (`paisa-hisaab`) is set to **Private** under GitHub **Settings -> Danger Zone -> Change repository visibility** (the code never contains keys, and keeping the repo private adds an extra layer of privacy).
   - Confirm `.streamlit/secrets.toml` is NOT pushed to GitHub (`git ls-files` should only show `.streamlit/secrets.example.toml` / `.streamlit/secrets.toml.example`, never `.streamlit/secrets.toml`).
2. **Run all SQL migrations in Supabase:**
   - Ensure `schema.sql` through `step6.sql` have been run in your Supabase SQL Editor.
3. **Create the app on Streamlit Community Cloud:**
   - Sign in to [share.streamlit.io](https://share.streamlit.io) with GitHub and click **Create app**.
   - Choose your private repo, branch **`main`**, and main file **`app.py`**.
   - Open **Advanced settings** and choose **Python 3.12**.
4. **Paste Secrets in Streamlit Cloud:**
   - In **Advanced settings -> Secrets** (or later via **App menu -> Settings -> Secrets**), paste your 3 real values in TOML format (copied from your local `.streamlit/secrets.toml`):
     ```toml
     SUPABASE_URL = "https://your-real-project-id.supabase.co"
     SUPABASE_SECRET_KEY = "sb_secret_your_real_secret_key"
     APP_PASSWORD = "your_strong_14_plus_char_password"
     ```
   - Save and click **Deploy**.
5. **Check the First Run:**
   - Wait 2–3 minutes for packages from `requirements.txt` to install.
   - Unlock the Login screen with `APP_PASSWORD`.
   - Open **Quick Entry / तेज़ एंट्री**, **Wallets / वॉलेट**, and **Day Close / दिन का हिसाब** to verify today's India date (IST) and your existing Supabase data load cleanly.
   - Open the URL on your mobile Chrome browser and tap **Add to Home screen**.

---

## Security Notes

- **Strong Password (14+ characters):** Use a long `APP_PASSWORD` (at least 14 characters combining letters, numbers, and symbols). The app compares passwords with `hmac.compare_digest`, never logs typed passwords, enforces a **server-wide escalating lockout** (`5 -> 10 -> 30 -> 60 minutes` after 5 wrong attempts across all browser sessions), and auto-logs out after **60 minutes of inactivity**.
- **Keep GitHub Repo Private:** Never switch the repo to public unless intentional, and never commit `.streamlit/secrets.toml` or `.env`.
- **Weekly Backups:** Free Supabase plans do not include automatic daily backups. Open **Backup / बैकअप** once a week and save both Excel and JSON backups to your PC/Google Drive/pen drive.
- **Rotate Keys Immediately If Leaked:** If `SUPABASE_SECRET_KEY` or `APP_PASSWORD` is ever pasted into chat, screenshots, or GitHub by mistake, immediately regenerate/rotate the Secret key in Supabase (**Project Settings -> API Keys**), change `APP_PASSWORD`, and update both `.streamlit/secrets.toml` and Streamlit Cloud **Secrets**.
