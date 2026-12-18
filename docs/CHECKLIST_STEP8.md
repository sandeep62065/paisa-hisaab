# Step 8 Checklist (Deploy Prep & Login Hardening) — Paisa Hisaab / पैसा हिसाब

- [x] **DONE** — Process-wide failed login & escalating lockout tracker (`ui.py:_get_global_auth_state`, `5 -> 10 -> 30 -> 60 minutes` after 5 wrong attempts) surviving browser refreshes and new sessions, reset on correct login.
- [x] **DONE** — `hmac.compare_digest` password verification with zero password logging/display; Logout button and per-session state preserved.
- [x] **DONE** — Automatic logout after 60 minutes of inactivity (`ui.py:enforce_inactivity_timeout`, checked in `app.py` and `ui.require_auth`).
- [x] **DONE** — Secrets audit: `.streamlit/secrets.toml` & `.env` excluded in `.gitignore`, verified via `git ls-files`, and full `git log --all` searched for `sb_secret_` / `SUPABASE_SECRET_KEY=` (only placeholders/docs/tests found, zero real keys).
- [x] **DONE** — `requirements.txt` pinned (`streamlit==1.68.0`, `supabase==2.34.2`, `pandas==3.1.2`, `openpyxl==3.1.5`, `tzdata==2026.6`, `pytest==9.2.0`).
- [x] **DONE** — `.streamlit/secrets.example.toml` created with placeholders only.
- [x] **DONE** — `README.md` updated with `Python 3.12` note, **Deploy (Streamlit Community Cloud)** guide, and **Security Notes** (14+ char password, private repo, weekly backup, key rotation).
- [x] **DONE** — Pytest tests added for global lockout across sessions, escalating lockouts, correct-login reset, and 60-minute inactivity timeout; full suite passes (`28` tests).
- [x] **DONE** — `docs/PROMPT_LOG.md` updated under `"Deploy prep"`, committed `"Deploy prep and login hardening"`, tagged `step8-deploy-prep` locally (not pushed).
