"""Shared UI styling, Indian Rupee formatting, Excel builder, and login gate."""

from __future__ import annotations

import hmac
import io
import math
import time
from datetime import date, datetime
from decimal import Decimal, InvalidOperation
from typing import Any

import pandas as pd
import streamlit as st

import db

MAX_LOGIN_ATTEMPTS = 5
LOCKOUT_SECONDS = 60


def format_inr(amount: Any) -> str:
    """Format a number in Indian digit grouping, e.g. Rs 1,25,000."""
    if amount is None or amount == "":
        return "Rs 0"
    try:
        dec = Decimal(str(amount)).quantize(Decimal("0.01"))
    except (InvalidOperation, ValueError, TypeError):
        return "Rs 0"

    sign = "-" if dec < 0 else ""
    dec = abs(dec)

    whole_str, frac_str = f"{dec:.2f}".split(".")
    if len(whole_str) <= 3:
        grouped = whole_str
    else:
        last_three = whole_str[-3:]
        rest = whole_str[:-3]
        pairs: list[str] = []
        while len(rest) > 2:
            pairs.append(rest[-2:])
            rest = rest[:-2]
        if rest:
            pairs.append(rest)
        grouped = ",".join(reversed(pairs)) + "," + last_three

    if frac_str == "00":
        return f"{sign}Rs {grouped}"
    return f"{sign}Rs {grouped}.{frac_str}"


def format_date_indian(value: Any) -> str:
    """Format ISO date string or date object as DD-MM-YYYY."""
    if isinstance(value, datetime):
        return value.strftime("%d-%m-%Y")
    if isinstance(value, date):
        return value.strftime("%d-%m-%Y")
    if isinstance(value, str) and value.strip():
        try:
            return date.fromisoformat(value.strip()[:10]).strftime("%d-%m-%Y")
        except ValueError:
            return value
    return ""


def apply_base_styles() -> None:
    """Apply clean, simple, mobile-friendly styles."""
    st.markdown(
        """
        <style>
        .block-container {
            padding-top: 1.25rem;
            padding-bottom: 2.5rem;
            max-width: 960px;
        }
        div.stButton > button,
        div.stDownloadButton > button {
            min-height: 46px;
            font-size: 1rem;
            font-weight: 600;
            border-radius: 8px;
        }
        div[data-testid="stMetric"] {
            background-color: #f8f9fa;
            border: 1px solid #e5e7eb;
            border-radius: 10px;
            padding: 12px 14px;
        }
        @media (max-width: 640px) {
            .block-container {
                padding-left: 0.9rem;
                padding-right: 0.9rem;
            }
        }
        </style>
        """,
        unsafe_allow_html=True,
    )


def logout_callback() -> None:
    """Reset login state on logout button click."""
    st.session_state["auth_logged_in"] = False


def require_auth() -> bool:
    """Render password login screen with 5-attempt lockout until authenticated."""
    st.session_state.setdefault("auth_logged_in", False)
    st.session_state.setdefault("auth_failed_attempts", 0)
    st.session_state.setdefault("auth_lockout_until", 0.0)

    if st.session_state["auth_logged_in"]:
        return True

    st.title("Paisa Hisaab / पैसा हिसाब")
    st.caption("Personal & Business Money Record Book | निजी और व्यापार हिसाब किताब")

    try:
        expected_password = db.get_app_password()
    except db.ConfigError as exc:
        st.error(str(exc))
        st.info(
            "Step-by-step fix / समाधान:\n"
            "1. Open `.streamlit/secrets.toml` in your project folder.\n"
            "2. Fill in `SUPABASE_URL`, `SUPABASE_SECRET_KEY`, and `APP_PASSWORD`.\n"
            "3. Save the file and refresh this page."
        )
        return False

    now = time.time()
    lockout_until = float(st.session_state.get("auth_lockout_until", 0.0))

    if lockout_until > 0 and now >= lockout_until:
        st.session_state["auth_lockout_until"] = 0.0
        st.session_state["auth_failed_attempts"] = 0
        lockout_until = 0.0

    if lockout_until > now:
        remaining = math.ceil(lockout_until - now)
        st.error(
            f"Too many wrong password attempts. Please wait {remaining} seconds before trying again. / "
            f"5 बार गलत पासवर्ड डाला गया। कृपया {remaining} सेकंड बाद फिर कोशिश करें।"
        )
        if st.button("Check Again / फिर से जांचें", width="stretch"):
            st.rerun()
        return False

    with st.form("ph_login_form", clear_on_submit=True):
        st.subheader("Login / लॉगिन")
        entered = st.text_input(
            "App Password / पासवर्ड",
            type="password",
            placeholder="Enter password / पासवर्ड डालें",
        )
        submitted = st.form_submit_button(
            "Unlock App / खोलें",
            type="primary",
            width="stretch",
        )

    if submitted:
        if hmac.compare_digest(entered, expected_password):
            st.session_state["auth_logged_in"] = True
            st.session_state["auth_failed_attempts"] = 0
            st.session_state["auth_lockout_until"] = 0.0
            st.rerun()
        else:
            attempts = int(st.session_state.get("auth_failed_attempts", 0)) + 1
            st.session_state["auth_failed_attempts"] = attempts
            if attempts >= MAX_LOGIN_ATTEMPTS:
                st.session_state["auth_lockout_until"] = time.time() + LOCKOUT_SECONDS
                st.error(
                    f"5 wrong attempts. Locked for {LOCKOUT_SECONDS} seconds. / "
                    f"5 बार गलत पासवर्ड। {LOCKOUT_SECONDS} सेकंड के लिए लॉक।"
                )
            else:
                left = MAX_LOGIN_ATTEMPTS - attempts
                st.error(
                    f"Wrong password. {left} attempt(s) left. / "
                    f"गलत पासवर्ड। {left} मौका बाकी।"
                )

    return False


def show_closed_day_error(
    exc_or_dates: Exception | list[date] | set[date] | date | str | None,
    extra_note: str | None = None,
) -> None:
    """Display a clear closed-day block message naming the date(s) and linking to Day Close."""
    dates_list: list[date] = []
    if isinstance(exc_or_dates, db.DayClosedError):
        dates_list = list(exc_or_dates.closed_dates)
    elif isinstance(exc_or_dates, (list, set, tuple)):
        for item in exc_or_dates:
            parsed = item if isinstance(item, date) else db._parse_optional_date(item)
            if parsed is not None:
                dates_list.append(parsed)
    elif isinstance(exc_or_dates, (date, str)):
        parsed = exc_or_dates if isinstance(exc_or_dates, date) else db._parse_optional_date(exc_or_dates)
        if parsed is not None:
            dates_list.append(parsed)

    dates_list = sorted(set(dates_list))
    if dates_list:
        date_str = ", ".join(d.strftime("%d-%m-%Y") for d in dates_list)
        msg = (
            f"Date {date_str}: Day is closed, reopen it on the Day Close page. / "
            f"तारीख {date_str} का हिसाब बंद (Closed) है — पहले Day Close पेज पर जाकर इसे फिर से खोलें।"
        )
    elif isinstance(exc_or_dates, Exception):
        msg = f"{exc_or_dates} — Day is closed, reopen it on the Day Close page."
    else:
        msg = (
            "Day is closed, reopen it on the Day Close page. / "
            "यह दिन बंद (Closed) है — पहले Day Close पेज पर जाकर इसे फिर से खोलें।"
        )

    if extra_note:
        msg = f"{msg}\n\n{extra_note}"

    st.error(msg)
    try:
        st.page_link(
            "pages/day_close.py",
            label="Go to Day Close / दिन का हिसाब खोलें",
            icon="🔒",
        )
    except Exception:
        st.info("Open **Day Close / दिन का हिसाब** from the left menu to reopen this date.")


def show_friendly_error(exc: Exception, context: str = "Action failed") -> None:
    """Display a clear, beginner-friendly error message."""
    if isinstance(exc, db.DayClosedError):
        show_closed_day_error(exc)
    elif "closed" in str(exc).lower() and "reopen" in str(exc).lower():
        show_closed_day_error(exc)
    elif isinstance(exc, db.ConfigError):
        st.error(str(exc))
    elif isinstance(exc, ValueError):
        st.error(str(exc))
    else:
        st.error(f"{context}: {exc}")


def _sanitize_df_for_excel(df: pd.DataFrame) -> pd.DataFrame:
    """Ensure DataFrame has no timezone-aware datetimes before Excel export."""
    clean = df.copy()
    for col in clean.columns:
        if pd.api.types.is_datetime64_any_dtype(clean[col]):
            try:
                clean[col] = clean[col].dt.tz_localize(None)
            except TypeError:
                pass
    return clean


def build_excel_bytes(sheets: dict[str, pd.DataFrame]) -> bytes:
    """Create an in-memory .xlsx workbook with one sheet per item in `sheets`."""
    output = io.BytesIO()
    with pd.ExcelWriter(output, engine="openpyxl") as writer:
        for sheet_name, df in sheets.items():
            safe_name = sheet_name[:31]
            clean_df = _sanitize_df_for_excel(df)
            clean_df.to_excel(writer, sheet_name=safe_name, index=False)
            worksheet = writer.sheets[safe_name]
            for idx, col_name in enumerate(clean_df.columns, start=1):
                max_cell_len = (
                    max(
                        (
                            len(str(v))
                            for v in clean_df[col_name].tolist()
                            if pd.notna(v)
                        ),
                        default=0,
                    )
                    if not clean_df.empty
                    else 0
                )
                width = min(max(len(str(col_name)), max_cell_len) + 4, 42)
                col_letter = worksheet.cell(row=1, column=idx).column_letter
                worksheet.column_dimensions[col_letter].width = width
    output.seek(0)
    return output.getvalue()


def render_missing_person_warning(
    category_names: frozenset[str] | None = None,
    heading: str = "Entries Missing Person / बिना व्यक्ति वाली एंट्री",
) -> None:
    """Show a clear warning table for Advance/Udhaar/Counter Nikasi entries lacking a person."""
    missing = db.fetch_entries_missing_person(category_names=category_names)
    if not missing:
        return

    st.warning(
        f"**{heading} ({len(missing)}):** "
        "Advance, Udhaar, and Counter Nikasi entries need a person for accurate reports. "
        "Please edit them on the **Transactions / सभी एंट्री** page.\n\n"
        "एडवांस, उधार और काउंटर निकासी की इन एंट्री में व्यक्ति का नाम नहीं है — "
        "कृपया **Transactions / सभी एंट्री** पेज पर जाकर इन्हें अपडेट करें।"
    )
    with st.expander(f"View {len(missing)} entry/entries missing person / सूची देखें", expanded=False):
        df = pd.DataFrame(
            [
                {
                    "Date": format_date_indian(r.get("txn_date")),
                    "Category": r.get("category_name", ""),
                    "In / Out": r.get("direction", ""),
                    "Amount": format_inr(r.get("amount")),
                    "Purpose": r.get("purpose") or "-",
                }
                for r in missing
            ]
        )
        st.dataframe(df, width="stretch", hide_index=True)
