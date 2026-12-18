"""Database and configuration helper for Paisa Hisaab (Supabase / Postgres)."""

from __future__ import annotations

import json
import os
import uuid
from datetime import date, datetime, timedelta, timezone
from decimal import Decimal, InvalidOperation
from typing import Any
from urllib.parse import urlsplit
from zoneinfo import ZoneInfo

import streamlit as st
from supabase import Client, create_client

IST_TZ = ZoneInfo("Asia/Kolkata")

PERSON_TYPES: tuple[str, ...] = ("Staff", "Family", "Party", "Friend", "Other")
PAYMENT_MODES: tuple[str, ...] = ("Cash", "UPI", "Bank", "Other")
ACCOUNT_TYPES: tuple[str, ...] = ("Cash", "Bank", "UPI", "Other")
DIRECTION_TYPES: tuple[str, ...] = ("In", "Out", "Both")
DIRECTIONS: tuple[str, ...] = ("In", "Out")
OPENING_KINDS: tuple[str, ...] = ("Lena", "Dena")

DEFAULT_WALLET_NAMES_BY_TYPE: dict[str, str] = {
    "Cash": "Cash / नकद",
    "Bank": "Bank / बैंक",
    "UPI": "UPI",
    "Other": "Other / अन्य",
}

CAT_ADVANCE_DIYA = "Advance Diya / एडवांस दिया"
CAT_ADVANCE_WAPAS = "Advance Wapas / एडवांस वापस"
CAT_UDHAAR_DIYA = "Udhaar Diya / उधार दिया"
CAT_UDHAAR_WAPAS = "Udhaar Wapas Mila / उधार वापस मिला"
CAT_UDHAAR_LIYA = "Udhaar Liya / उधार लिया"
CAT_UDHAAR_CHUKAYA = "Udhaar Chukaya / उधार चुकाया"
CAT_COUNTER_NIKASI = "Counter Nikasi / काउंटर निकासी"
CAT_NIKASI_WAPAS = "Nikasi Wapas / निकासी वापस"
CAT_PURANA_HISAAB = "Purana Hisaab / पुराना हिसाब"

NIKASI_SETTLE_TYPES: tuple[str, ...] = ("Returned", "Adjusted")
NIKASI_STATUSES: tuple[str, ...] = ("Pending", "Partly settled", "Settled")
DAY_CLOSE_STATUSES: tuple[str, ...] = ("Closed", "Reopened")
DAY_CLOSE_ACTIONS: tuple[str, ...] = ("Closed", "Reopened")
IMPORT_BATCH_STATUSES: tuple[str, ...] = ("Imported", "Undone")

BACKUP_MANIFEST_FORMAT_VERSION = 1
RESTORE_MAX_BYTES = 2 * 1024 * 1024  # 2 MB safe limit for single atomic PostgREST JSON RPC
RESTORE_MAX_TOTAL_ROWS = 10000  # 10,000 total rows safe limit for single RPC timeout

BACKUP_TABLE_ORDER: tuple[str, ...] = (
    "ph_people",
    "ph_categories",
    "ph_accounts",
    "ph_import_batches",
    "ph_transactions",
    "ph_opening_balances",
    "ph_transfers",
    "ph_nikasi_settlements",
    "ph_day_closes",
    "ph_day_close_log",
)

BACKUP_TABLE_COLUMNS: dict[str, tuple[str, ...]] = {
    "ph_transactions": (
        "id",
        "txn_date",
        "direction",
        "amount",
        "category_id",
        "person_id",
        "account_id",
        "import_batch_id",
        "payment_mode",
        "purpose",
        "remarks",
        "created_at",
        "updated_at",
    ),
    "ph_categories": (
        "id",
        "name",
        "direction_type",
        "is_active",
        "created_at",
    ),
    "ph_people": (
        "id",
        "name",
        "mobile",
        "person_type",
        "is_active",
        "created_at",
    ),
    "ph_opening_balances": (
        "id",
        "person_id",
        "kind",
        "amount",
        "as_of",
        "remarks",
        "created_at",
    ),
    "ph_accounts": (
        "id",
        "name",
        "account_type",
        "opening_balance",
        "opening_date",
        "is_active",
        "created_at",
    ),
    "ph_transfers": (
        "id",
        "transfer_date",
        "from_account_id",
        "to_account_id",
        "amount",
        "remarks",
        "created_at",
    ),
    "ph_import_batches": (
        "id",
        "created_at",
        "file_name",
        "rows_total",
        "rows_imported",
        "rows_skipped",
        "status",
        "undone_at",
    ),
    "ph_nikasi_settlements": (
        "id",
        "nikasi_txn_id",
        "settle_date",
        "settle_type",
        "amount",
        "wallet_id",
        "return_txn_id",
        "remarks",
        "created_at",
    ),
    "ph_day_closes": (
        "id",
        "close_date",
        "wallet_id",
        "opening_cash",
        "total_in",
        "total_out",
        "transfers_in",
        "transfers_out",
        "expected_cash",
        "actual_cash",
        "difference",
        "remarks",
        "status",
        "closed_at",
        "reopened_at",
    ),
    "ph_day_close_log": (
        "id",
        "close_date",
        "action",
        "reason",
        "expected_cash",
        "actual_cash",
        "difference",
        "created_at",
    ),
}

SEEDED_DEFAULT_CATEGORIES: frozenset[tuple[str, str]] = frozenset(
    {
        ("Business / व्यापार", "Both"),
        ("Ghar Kharch / घर खर्च", "Out"),
        ("Personal / निजी", "Out"),
        (CAT_ADVANCE_DIYA, "Out"),
        (CAT_ADVANCE_WAPAS, "In"),
        (CAT_PURANA_HISAAB, "Both"),
        (CAT_COUNTER_NIKASI, "Out"),
        ("Other / अन्य", "Both"),
        (CAT_UDHAAR_DIYA, "Out"),
        (CAT_UDHAAR_WAPAS, "In"),
        (CAT_UDHAAR_LIYA, "In"),
        (CAT_UDHAAR_CHUKAYA, "Out"),
        (CAT_NIKASI_WAPAS, "In"),
    }
)

SEEDED_DEFAULT_WALLETS: frozenset[tuple[str, str]] = frozenset(
    {
        ("Cash / नकद", "Cash"),
        ("Bank / बैंक", "Bank"),
        ("UPI", "UPI"),
        ("Other / अन्य", "Other"),
    }
)


class RestoreError(ValueError):
    """Raised when Restore validation, gating, or target-DB emptiness check fails."""


class DayClosedError(ValueError):
    """Raised when an operation touches a date that is closed on Day Close."""

    def __init__(self, blocked_dates: list[date], message: str | None = None) -> None:
        unique_sorted = sorted(set(blocked_dates))
        self.closed_dates = unique_sorted
        date_text = ", ".join(d.strftime("%d-%m-%Y") for d in unique_sorted)
        default_msg = (
            f"Date {date_text}: Day is closed, reopen it on the Day Close page. / "
            f"तारीख {date_text} का हिसाब बंद (Closed) है — पहले Day Close पेज पर जाकर इसे फिर से खोलें।"
        )
        super().__init__(message or default_msg)

KHATA_LENA_ADD_CATS: frozenset[str] = frozenset({CAT_ADVANCE_DIYA, CAT_UDHAAR_DIYA})
KHATA_LENA_SUB_CATS: frozenset[str] = frozenset({CAT_ADVANCE_WAPAS, CAT_UDHAAR_WAPAS})
KHATA_DENA_ADD_CATS: frozenset[str] = frozenset({CAT_UDHAAR_LIYA})
KHATA_DENA_SUB_CATS: frozenset[str] = frozenset({CAT_UDHAAR_CHUKAYA})
KHATA_ALL_CATS: frozenset[str] = (
    KHATA_LENA_ADD_CATS | KHATA_LENA_SUB_CATS | KHATA_DENA_ADD_CATS | KHATA_DENA_SUB_CATS
)

PERSON_REQUIRED_CATEGORIES: frozenset[str] = frozenset(
    {
        CAT_ADVANCE_DIYA,
        CAT_ADVANCE_WAPAS,
        CAT_UDHAAR_DIYA,
        CAT_UDHAAR_WAPAS,
        CAT_UDHAAR_LIYA,
        CAT_UDHAAR_CHUKAYA,
        CAT_COUNTER_NIKASI,
    }
)

PROTECTED_REPORT_CATEGORIES: frozenset[str] = frozenset(
    {
        *PERSON_REQUIRED_CATEGORIES,
        CAT_PURANA_HISAAB,
        CAT_NIKASI_WAPAS,
    }
)


def get_ist_today() -> date:
    """Return today's date in India Standard Time (Asia/Kolkata)."""
    return datetime.now(IST_TZ).date()


def is_protected_category(category_name: str | None) -> bool:
    """Return True if a category is locked because reports depend on its exact name."""
    return (category_name or "").strip() in PROTECTED_REPORT_CATEGORIES


def category_requires_person(category_name: str | None) -> bool:
    """Return True if a category requires selecting a person."""
    return (category_name or "").strip() in PERSON_REQUIRED_CATEGORIES

_PLACEHOLDER_PREFIXES = (
    "https://your-project-id",
    "sb_secret_your_secret_key",
    "replace_with_your",
)


class ConfigError(RuntimeError):
    """Raised when required secrets or environment variables are missing/invalid."""


def get_setting(key: str) -> str | None:
    """Read a setting from st.secrets first, falling back to environment variables."""
    value: Any = None
    try:
        if key in st.secrets:
            value = st.secrets[key]
    except Exception:
        # st.secrets raises if secrets.toml does not exist or cannot be parsed.
        value = None

    if value is None or str(value).strip() == "":
        value = os.environ.get(key)

    if value is None:
        return None

    cleaned = str(value).strip()
    return cleaned or None


def is_placeholder_value(value: str | None) -> bool:
    """Return True when a secret still contains a template placeholder."""
    if not value:
        return True
    lowered = value.strip().lower()
    return any(lowered.startswith(prefix) for prefix in _PLACEHOLDER_PREFIXES)


def get_app_password() -> str:
    """Return configured APP_PASSWORD or raise ConfigError if missing/placeholder."""
    password = get_setting("APP_PASSWORD")
    if is_placeholder_value(password):
        raise ConfigError(
            "APP_PASSWORD is not configured yet. Please set it in "
            "`.streamlit/secrets.toml` (or as an environment variable)."
        )
    assert password is not None
    return password


@st.cache_resource
def _build_supabase_client(url: str, secret_key: str) -> Client:
    """Create and cache the server-side Supabase client."""
    return create_client(url, secret_key)


def _normalize_supabase_url(raw_url: str) -> str:
    """Normalize SUPABASE_URL, stripping trailing slashes or accidental /rest/v1 suffixes."""
    cleaned = raw_url.strip().rstrip("/")
    for suffix in ("/rest/v1", "/auth/v1", "/storage/v1"):
        if cleaned.lower().endswith(suffix):
            cleaned = cleaned[: -len(suffix)].rstrip("/")
    parsed = urlsplit(cleaned)
    if parsed.scheme and parsed.netloc and parsed.netloc.endswith((".supabase.co", ".supabase.in")):
        return f"{parsed.scheme}://{parsed.netloc}"
    return cleaned


def get_supabase() -> Client:
    """Return a configured Supabase client using SUPABASE_URL and SUPABASE_SECRET_KEY."""
    url = get_setting("SUPABASE_URL")
    secret_key = get_setting("SUPABASE_SECRET_KEY")

    if is_placeholder_value(url) or is_placeholder_value(secret_key):
        raise ConfigError(
            "Supabase credentials are not configured yet. Please set `SUPABASE_URL` "
            "and `SUPABASE_SECRET_KEY` (starts with `sb_secret_`) in `.streamlit/secrets.toml`."
        )

    assert url is not None and secret_key is not None
    return _build_supabase_client(_normalize_supabase_url(url), secret_key)


def _fetch_all_paginated(query_builder_fn, page_size: int = 1000) -> list[dict[str, Any]]:
    """Fetch all rows from a Supabase query using range pagination."""
    rows: list[dict[str, Any]] = []
    offset = 0
    while True:
        resp = query_builder_fn().range(offset, offset + page_size - 1).execute()
        batch = resp.data or []
        rows.extend(batch)
        if len(batch) < page_size:
            break
        offset += page_size
    return rows


def _to_decimal_amount(amount: Any) -> Decimal:
    """Validate and normalize a positive transaction amount to 2 decimal places."""
    try:
        dec = Decimal(str(amount)).quantize(Decimal("0.01"))
    except (InvalidOperation, ValueError, TypeError) as exc:
        raise ValueError("Please enter a valid number for amount / कृपया सही रकम दर्ज करें।") from exc
    if dec <= 0:
        raise ValueError("Amount must be greater than 0 / रकम 0 से अधिक होनी चाहिए।")
    return dec


# ---------------------------------------------------------------------------
# People (ph_people)
# ---------------------------------------------------------------------------

def fetch_people(active_only: bool = True) -> list[dict[str, Any]]:
    """Return people ordered alphabetically by name."""
    client = get_supabase()

    def _build():
        q = client.table("ph_people").select("*").order("name", desc=False)
        if active_only:
            q = q.eq("is_active", True)
        return q

    return _fetch_all_paginated(_build)


def create_person(
    name: str,
    mobile: str | None = None,
    person_type: str = "Other",
) -> dict[str, Any]:
    """Insert a new person into ph_people."""
    clean_name = (name or "").strip()
    if not clean_name:
        raise ValueError("Person name is required / व्यक्ति का नाम जरूरी है।")
    if person_type not in PERSON_TYPES:
        raise ValueError(f"Invalid person type: {person_type}")

    clean_mobile = (mobile or "").strip() or None
    payload = {
        "name": clean_name,
        "mobile": clean_mobile,
        "person_type": person_type,
        "is_active": True,
    }
    resp = get_supabase().table("ph_people").insert(payload).execute()
    if not resp.data:
        raise RuntimeError("Could not save person. Please try again.")
    return resp.data[0]


def update_person(
    person_id: str,
    name: str,
    mobile: str | None,
    person_type: str,
    is_active: bool,
) -> dict[str, Any]:
    """Update an existing person in ph_people."""
    clean_name = (name or "").strip()
    if not clean_name:
        raise ValueError("Person name is required / व्यक्ति का नाम जरूरी है।")
    if person_type not in PERSON_TYPES:
        raise ValueError(f"Invalid person type: {person_type}")

    clean_mobile = (mobile or "").strip() or None
    payload = {
        "name": clean_name,
        "mobile": clean_mobile,
        "person_type": person_type,
        "is_active": bool(is_active),
    }
    resp = (
        get_supabase()
        .table("ph_people")
        .update(payload)
        .eq("id", person_id)
        .execute()
    )
    if not resp.data:
        raise RuntimeError("Could not update person.")
    return resp.data[0]


def set_person_active(person_id: str, is_active: bool) -> dict[str, Any]:
    """Activate or deactivate a person."""
    resp = (
        get_supabase()
        .table("ph_people")
        .update({"is_active": bool(is_active)})
        .eq("id", person_id)
        .execute()
    )
    if not resp.data:
        raise RuntimeError("Could not update person status.")
    return resp.data[0]


# ---------------------------------------------------------------------------
# Categories (ph_categories)
# ---------------------------------------------------------------------------

def fetch_categories(
    active_only: bool = True,
    direction: str | None = None,
) -> list[dict[str, Any]]:
    """Return categories ordered by name, optionally filtered by In/Out direction."""
    client = get_supabase()

    def _build():
        q = client.table("ph_categories").select("*").order("name", desc=False)
        if active_only:
            q = q.eq("is_active", True)
        if direction in DIRECTIONS:
            q = q.in_("direction_type", [direction, "Both"])
        return q

    return _fetch_all_paginated(_build)


def create_category(name: str, direction_type: str = "Both") -> dict[str, Any]:
    """Insert a new category into ph_categories."""
    clean_name = (name or "").strip()
    if not clean_name:
        raise ValueError("Category name is required / श्रेणी का नाम जरूरी है।")
    if direction_type not in DIRECTION_TYPES:
        raise ValueError(f"Invalid direction type: {direction_type}")

    existing = fetch_categories(active_only=False)
    if any(c["name"].strip().lower() == clean_name.lower() for c in existing):
        raise ValueError(
            "A category with this name already exists / यह श्रेणी पहले से मौजूद है।"
        )

    payload = {
        "name": clean_name,
        "direction_type": direction_type,
        "is_active": True,
    }
    resp = get_supabase().table("ph_categories").insert(payload).execute()
    if not resp.data:
        raise RuntimeError("Could not save category.")
    return resp.data[0]


def update_category(
    category_id: str,
    name: str,
    direction_type: str,
    is_active: bool,
) -> dict[str, Any]:
    """Update an existing category."""
    clean_name = (name or "").strip()
    if not clean_name:
        raise ValueError("Category name is required / श्रेणी का नाम जरूरी है।")
    if direction_type not in DIRECTION_TYPES:
        raise ValueError(f"Invalid direction type: {direction_type}")

    existing = fetch_categories(active_only=False)
    current = next((c for c in existing if c["id"] == category_id), None)
    if current is None:
        raise ValueError("Category not found.")

    if is_protected_category(current.get("name")):
        if (
            clean_name != current["name"]
            or direction_type != current.get("direction_type")
            or not bool(is_active)
        ):
            raise ValueError(
                "This report category cannot be renamed, changed, or deactivated. / "
                "यह श्रेणी रिपोर्ट में उपयोग होती है, इसे बदला या निष्क्रिय नहीं किया जा सकता।"
            )

    if any(
        c["id"] != category_id and c["name"].strip().lower() == clean_name.lower()
        for c in existing
    ):
        raise ValueError(
            "Another category with this name already exists / यह नाम पहले से मौजूद है।"
        )

    payload = {
        "name": clean_name,
        "direction_type": direction_type,
        "is_active": bool(is_active),
    }
    resp = (
        get_supabase()
        .table("ph_categories")
        .update(payload)
        .eq("id", category_id)
        .execute()
    )
    if not resp.data:
        raise RuntimeError("Could not update category.")
    return resp.data[0]


def set_category_active(category_id: str, is_active: bool) -> dict[str, Any]:
    """Activate or deactivate a category."""
    if not is_active:
        existing = fetch_categories(active_only=False)
        current = next((c for c in existing if c["id"] == category_id), None)
        if current and is_protected_category(current.get("name")):
            raise ValueError(
                "This report category cannot be deactivated. / "
                "यह श्रेणी रिपोर्ट में उपयोग होती है, इसे निष्क्रिय नहीं किया जा सकता।"
            )

    resp = (
        get_supabase()
        .table("ph_categories")
        .update({"is_active": bool(is_active)})
        .eq("id", category_id)
        .execute()
    )
    if not resp.data:
        raise RuntimeError("Could not update category status.")
    return resp.data[0]


# ---------------------------------------------------------------------------
# Transactions (ph_transactions)
# ---------------------------------------------------------------------------

def _validate_txn_fields(
    txn_date: date,
    direction: str,
    amount: Any,
    category_id: str | None,
    account_id: str | None = None,
    person_id: str | None = None,
) -> tuple[str, Decimal, str, str]:
    """Validate common transaction fields and return normalized values + synced payment_mode."""
    if not isinstance(txn_date, date):
        raise ValueError("Valid date is required / सही तारीख चुनें।")
    if direction not in DIRECTIONS:
        raise ValueError("Direction must be In or Out / प्रकार In या Out चुनें।")
    dec_amount = _to_decimal_amount(amount)
    if not category_id:
        raise ValueError("Category is required / कृपया श्रेणी चुनें।")
    if not (account_id or "").strip():
        raise ValueError("Wallet is required / कृपया वॉलेट चुनें।")

    accounts = {a["id"]: a for a in fetch_accounts(active_only=False)}
    account = accounts.get(account_id.strip())
    if account is None:
        raise ValueError("Selected wallet was not found / चुना गया वॉलेट नहीं मिला।")

    synced_mode = account.get("account_type", "Other")
    if synced_mode not in PAYMENT_MODES:
        synced_mode = "Other"

    categories = {c["id"]: c["name"] for c in fetch_categories(active_only=False)}
    cat_name = categories.get(category_id, "")
    if category_requires_person(cat_name) and not (person_id or "").strip():
        raise ValueError(
            f"Person is required for '{cat_name}'. / '{cat_name}' के लिए व्यक्ति चुनना जरूरी है।"
        )

    return txn_date.isoformat(), dec_amount, account["id"], synced_mode


def insert_transaction(
    txn_date: date,
    direction: str,
    amount: Any,
    category_id: str,
    person_id: str | None = None,
    account_id: str | None = None,
    payment_mode: str = "Cash",
    purpose: str | None = None,
    remarks: str | None = None,
) -> dict[str, Any]:
    """Insert a new In/Out money transaction (requiring a wallet and syncing payment_mode)."""
    iso_date, dec_amount, clean_acc_id, synced_mode = _validate_txn_fields(
        txn_date=txn_date,
        direction=direction,
        amount=amount,
        category_id=category_id,
        account_id=account_id,
        person_id=person_id,
    )
    check_dates_not_closed([txn_date])
    payload = {
        "txn_date": iso_date,
        "direction": direction,
        "amount": float(dec_amount),
        "category_id": category_id,
        "person_id": person_id or None,
        "account_id": clean_acc_id,
        "payment_mode": synced_mode,
        "purpose": (purpose or "").strip() or None,
        "remarks": (remarks or "").strip() or None,
        "updated_at": datetime.now(timezone.utc).isoformat(),
    }
    resp = get_supabase().table("ph_transactions").insert(payload).execute()
    if not resp.data:
        raise RuntimeError("Could not save transaction.")
    return resp.data[0]


def update_transaction(
    txn_id: str,
    txn_date: date,
    direction: str,
    amount: Any,
    category_id: str,
    person_id: str | None = None,
    account_id: str | None = None,
    payment_mode: str = "Cash",
    purpose: str | None = None,
    remarks: str | None = None,
) -> dict[str, Any]:
    """Update an existing transaction (requiring a wallet and syncing payment_mode)."""
    lock_reason = get_transaction_nikasi_lock_reason(txn_id)
    if lock_reason:
        raise ValueError(lock_reason)

    old_date = _fetch_single_date("ph_transactions", txn_id, "txn_date")
    check_dates_not_closed([old_date, txn_date])

    iso_date, dec_amount, clean_acc_id, synced_mode = _validate_txn_fields(
        txn_date=txn_date,
        direction=direction,
        amount=amount,
        category_id=category_id,
        account_id=account_id,
        person_id=person_id,
    )
    payload = {
        "txn_date": iso_date,
        "direction": direction,
        "amount": float(dec_amount),
        "category_id": category_id,
        "person_id": person_id or None,
        "account_id": clean_acc_id,
        "payment_mode": synced_mode,
        "purpose": (purpose or "").strip() or None,
        "remarks": (remarks or "").strip() or None,
        "updated_at": datetime.now(timezone.utc).isoformat(),
    }
    resp = (
        get_supabase()
        .table("ph_transactions")
        .update(payload)
        .eq("id", txn_id)
        .execute()
    )
    if not resp.data:
        raise RuntimeError("Could not update transaction.")
    return resp.data[0]


def delete_transaction(txn_id: str) -> None:
    """Permanently delete a transaction by id (blocked if linked to Nikasi settlement or closed day)."""
    lock_reason = get_transaction_nikasi_lock_reason(txn_id)
    if lock_reason:
        raise ValueError(lock_reason)
    old_date = _fetch_single_date("ph_transactions", txn_id, "txn_date")
    check_dates_not_closed([old_date])
    get_supabase().table("ph_transactions").delete().eq("id", txn_id).execute()


def _attach_lookup_names(rows: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Attach readable category_name, person_name, and account_name to transaction rows."""
    if not rows:
        return []
    categories = {c["id"]: c["name"] for c in fetch_categories(active_only=False)}
    people = {p["id"]: p["name"] for p in fetch_people(active_only=False)}
    accounts = {a["id"]: a["name"] for a in fetch_accounts(active_only=False)}

    enriched: list[dict[str, Any]] = []
    for row in rows:
        item = dict(row)
        item["category_name"] = categories.get(row.get("category_id"), "Unknown")
        pid = row.get("person_id")
        item["person_name"] = people.get(pid, "") if pid else ""
        aid = row.get("account_id")
        item["account_name"] = (
            accounts.get(aid, row.get("payment_mode") or "Unknown")
            if aid
            else (row.get("payment_mode") or "Unknown")
        )
        enriched.append(item)
    return enriched


def fetch_transactions(
    start_date: date | None = None,
    end_date: date | None = None,
    direction: str | None = None,
    category_id: str | None = None,
    person_id: str | None = None,
    only_without_person: bool = False,
    account_id: str | None = None,
    payment_mode: str | None = None,
    search_purpose: str | None = None,
) -> list[dict[str, Any]]:
    """Fetch transactions matching optional filters, newest first."""
    client = get_supabase()

    def _build():
        q = (
            client.table("ph_transactions")
            .select("*")
            .order("txn_date", desc=True)
            .order("created_at", desc=True)
        )
        if start_date is not None:
            q = q.gte("txn_date", start_date.isoformat())
        if end_date is not None:
            q = q.lte("txn_date", end_date.isoformat())
        if direction in DIRECTIONS:
            q = q.eq("direction", direction)
        if category_id:
            q = q.eq("category_id", category_id)
        if only_without_person:
            q = q.is_("person_id", "null")
        elif person_id:
            q = q.eq("person_id", person_id)
        if account_id:
            q = q.eq("account_id", account_id)
        if payment_mode in PAYMENT_MODES:
            q = q.eq("payment_mode", payment_mode)
        if search_purpose and search_purpose.strip():
            q = q.ilike("purpose", f"%{search_purpose.strip()}%")
        return q

    rows = _fetch_all_paginated(_build)
    return _attach_lookup_names(rows)


def fetch_today_summary(target_date: date) -> dict[str, Decimal]:
    """Calculate Total In, Total Out, and Net for a given date."""
    client = get_supabase()

    def _build():
        return (
            client.table("ph_transactions")
            .select("direction, amount")
            .eq("txn_date", target_date.isoformat())
        )

    rows = _fetch_all_paginated(_build)
    total_in = Decimal("0.00")
    total_out = Decimal("0.00")
    for r in rows:
        amt = Decimal(str(r["amount"])).quantize(Decimal("0.01"))
        if r["direction"] == "In":
            total_in += amt
        elif r["direction"] == "Out":
            total_out += amt

    return {
        "total_in": total_in,
        "total_out": total_out,
        "net": total_in - total_out,
    }


def fetch_recent_transactions(limit: int = 5) -> list[dict[str, Any]]:
    """Fetch the most recently saved transactions (ordered by created_at desc)."""
    resp = (
        get_supabase()
        .table("ph_transactions")
        .select("*")
        .order("created_at", desc=True)
        .limit(limit)
        .execute()
    )
    return _attach_lookup_names(resp.data or [])


def fetch_all_tables_for_backup() -> dict[str, list[dict[str, Any]]]:
    """Fetch complete raw data for all ph_ tables for Excel backup."""
    client = get_supabase()
    tables: dict[str, list[dict[str, Any]]] = {}

    tables["ph_transactions"] = _fetch_all_paginated(
        lambda: client.table("ph_transactions")
        .select("*")
        .order("txn_date", desc=True)
        .order("created_at", desc=True)
    )
    tables["ph_categories"] = _fetch_all_paginated(
        lambda: client.table("ph_categories").select("*").order("name", desc=False)
    )
    tables["ph_people"] = _fetch_all_paginated(
        lambda: client.table("ph_people").select("*").order("name", desc=False)
    )
    tables["ph_opening_balances"] = _fetch_all_paginated(
        lambda: client.table("ph_opening_balances")
        .select("*")
        .order("as_of", desc=True)
        .order("created_at", desc=True)
    )
    tables["ph_accounts"] = _fetch_all_paginated(
        lambda: client.table("ph_accounts").select("*").order("name", desc=False)
    )
    tables["ph_transfers"] = _fetch_all_paginated(
        lambda: client.table("ph_transfers")
        .select("*")
        .order("transfer_date", desc=True)
        .order("created_at", desc=True)
    )
    tables["ph_import_batches"] = _fetch_all_paginated(
        lambda: client.table("ph_import_batches")
        .select("*")
        .order("created_at", desc=True)
    )
    tables["ph_nikasi_settlements"] = _fetch_all_paginated(
        lambda: client.table("ph_nikasi_settlements")
        .select("*")
        .order("settle_date", desc=True)
        .order("created_at", desc=True)
    )
    tables["ph_day_closes"] = _fetch_all_paginated(
        lambda: client.table("ph_day_closes")
        .select("*")
        .order("close_date", desc=True)
    )
    tables["ph_day_close_log"] = _fetch_all_paginated(
        lambda: client.table("ph_day_close_log")
        .select("*")
        .order("created_at", desc=True)
    )
    return tables


# ---------------------------------------------------------------------------
# Opening Balances (ph_opening_balances) & Step 2 Reports
# ---------------------------------------------------------------------------

def _validate_opening_balance_fields(
    person_id: str | None,
    kind: str,
    amount: Any,
    as_of: date,
) -> tuple[str, str, Decimal, str]:
    """Validate fields for an opening balance entry."""
    if not (person_id or "").strip():
        raise ValueError("Person is required / कृपया व्यक्ति चुनें।")
    if kind not in OPENING_KINDS:
        raise ValueError("Kind must be Lena or Dena / प्रकार Lena या Dena चुनें।")
    dec_amount = _to_decimal_amount(amount)
    if not isinstance(as_of, date):
        raise ValueError("Valid date is required / सही तारीख चुनें।")
    return person_id.strip(), kind, dec_amount, as_of.isoformat()


def fetch_opening_balances(person_id: str | None = None) -> list[dict[str, Any]]:
    """Fetch opening balances (paginated), attached with person_name."""
    client = get_supabase()

    def _build():
        q = (
            client.table("ph_opening_balances")
            .select("*")
            .order("as_of", desc=True)
            .order("created_at", desc=True)
        )
        if person_id:
            q = q.eq("person_id", person_id)
        return q

    rows = _fetch_all_paginated(_build)
    if not rows:
        return []
    people = {p["id"]: p["name"] for p in fetch_people(active_only=False)}
    for row in rows:
        row["person_name"] = people.get(row.get("person_id"), "Unknown")
    return rows


def create_opening_balance(
    person_id: str,
    kind: str,
    amount: Any,
    as_of: date,
    remarks: str | None = None,
) -> dict[str, Any]:
    """Insert a new opening balance into ph_opening_balances."""
    clean_pid, clean_kind, dec_amt, iso_date = _validate_opening_balance_fields(
        person_id=person_id,
        kind=kind,
        amount=amount,
        as_of=as_of,
    )
    payload = {
        "person_id": clean_pid,
        "kind": clean_kind,
        "amount": float(dec_amt),
        "as_of": iso_date,
        "remarks": (remarks or "").strip() or None,
    }
    resp = get_supabase().table("ph_opening_balances").insert(payload).execute()
    if not resp.data:
        raise RuntimeError("Could not save opening balance.")
    return resp.data[0]


def update_opening_balance(
    ob_id: str,
    person_id: str,
    kind: str,
    amount: Any,
    as_of: date,
    remarks: str | None = None,
) -> dict[str, Any]:
    """Update an existing opening balance record."""
    clean_pid, clean_kind, dec_amt, iso_date = _validate_opening_balance_fields(
        person_id=person_id,
        kind=kind,
        amount=amount,
        as_of=as_of,
    )
    payload = {
        "person_id": clean_pid,
        "kind": clean_kind,
        "amount": float(dec_amt),
        "as_of": iso_date,
        "remarks": (remarks or "").strip() or None,
    }
    resp = (
        get_supabase()
        .table("ph_opening_balances")
        .update(payload)
        .eq("id", ob_id)
        .execute()
    )
    if not resp.data:
        raise RuntimeError("Could not update opening balance.")
    return resp.data[0]


def delete_opening_balance(ob_id: str) -> None:
    """Permanently delete an opening balance record."""
    get_supabase().table("ph_opening_balances").delete().eq("id", ob_id).execute()


def fetch_entries_missing_person(
    category_names: frozenset[str] | None = None,
) -> list[dict[str, Any]]:
    """Return transactions in person-required categories that have no person_id."""
    target_names = category_names or PERSON_REQUIRED_CATEGORIES
    categories = fetch_categories(active_only=False)
    target_cat_ids = [c["id"] for c in categories if c["name"] in target_names]
    if not target_cat_ids:
        return []

    client = get_supabase()

    def _build():
        return (
            client.table("ph_transactions")
            .select("*")
            .is_("person_id", "null")
            .in_("category_id", target_cat_ids)
            .order("txn_date", desc=True)
            .order("created_at", desc=True)
        )

    rows = _fetch_all_paginated(_build)
    return _attach_lookup_names(rows)


def fetch_counter_nikasi_entries(
    start_date: date | None = None,
    end_date: date | None = None,
    person_id: str | None = None,
    account_id: str | None = None,
) -> list[dict[str, Any]]:
    """Fetch Counter Nikasi Out entries only (paginated)."""
    categories = fetch_categories(active_only=False)
    cn_cat = next((c for c in categories if c["name"] == CAT_COUNTER_NIKASI), None)
    if cn_cat is None:
        return []

    return fetch_transactions(
        start_date=start_date,
        end_date=end_date,
        direction="Out",
        category_id=cn_cat["id"],
        person_id=person_id,
        account_id=account_id,
    )


def compute_khata_summary(
    people: list[dict[str, Any]],
    opening_balances: list[dict[str, Any]],
    transactions: list[dict[str, Any]],
) -> list[dict[str, Any]]:
    """Compute per-person Lena Hai and Dena Hai balances separately (never netted)."""
    buckets: dict[str, dict[str, Any]] = {}
    for p in people:
        buckets[p["id"]] = {
            "person_id": p["id"],
            "person_name": p["name"],
            "person_type": p.get("person_type", "Other"),
            "is_active": bool(p.get("is_active", True)),
            "opening_lena": Decimal("0.00"),
            "advance_diya": Decimal("0.00"),
            "advance_wapas": Decimal("0.00"),
            "udhaar_diya": Decimal("0.00"),
            "udhaar_wapas": Decimal("0.00"),
            "opening_dena": Decimal("0.00"),
            "udhaar_liya": Decimal("0.00"),
            "udhaar_chukaya": Decimal("0.00"),
            "purana_in": Decimal("0.00"),
            "purana_out": Decimal("0.00"),
            "has_activity": False,
        }

    for ob in opening_balances:
        pid = ob.get("person_id")
        if pid not in buckets:
            continue
        amt = Decimal(str(ob["amount"])).quantize(Decimal("0.01"))
        buckets[pid]["has_activity"] = True
        if ob.get("kind") == "Lena":
            buckets[pid]["opening_lena"] += amt
        elif ob.get("kind") == "Dena":
            buckets[pid]["opening_dena"] += amt

    for tx in transactions:
        pid = tx.get("person_id")
        if not pid or pid not in buckets:
            continue
        cat_name = tx.get("category_name", "")
        amt = Decimal(str(tx["amount"])).quantize(Decimal("0.01"))
        b = buckets[pid]

        if cat_name == CAT_ADVANCE_DIYA:
            b["advance_diya"] += amt
            b["has_activity"] = True
        elif cat_name == CAT_ADVANCE_WAPAS:
            b["advance_wapas"] += amt
            b["has_activity"] = True
        elif cat_name == CAT_UDHAAR_DIYA:
            b["udhaar_diya"] += amt
            b["has_activity"] = True
        elif cat_name == CAT_UDHAAR_WAPAS:
            b["udhaar_wapas"] += amt
            b["has_activity"] = True
        elif cat_name == CAT_UDHAAR_LIYA:
            b["udhaar_liya"] += amt
            b["has_activity"] = True
        elif cat_name == CAT_UDHAAR_CHUKAYA:
            b["udhaar_chukaya"] += amt
            b["has_activity"] = True
        elif cat_name == CAT_PURANA_HISAAB:
            b["has_activity"] = True
            if tx.get("direction") == "In":
                b["purana_in"] += amt
            else:
                b["purana_out"] += amt

    summary: list[dict[str, Any]] = []
    for b in buckets.values():
        lena_hai = (
            b["opening_lena"]
            + (b["advance_diya"] - b["advance_wapas"])
            + (b["udhaar_diya"] - b["udhaar_wapas"])
        )
        dena_hai = b["opening_dena"] + (b["udhaar_liya"] - b["udhaar_chukaya"])
        b["lena_hai"] = lena_hai
        b["dena_hai"] = dena_hai
        if b["is_active"] or b["has_activity"]:
            summary.append(b)

    summary.sort(key=lambda r: r["person_name"].lower())
    return summary


def build_person_khata_ledger(
    person_id: str,
    opening_balances: list[dict[str, Any]],
    transactions: list[dict[str, Any]],
) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    """Build chronological Khata ledger with running balances and separate Purana Hisaab rows."""
    raw_items: list[dict[str, Any]] = []

    for ob in opening_balances:
        if ob.get("person_id") != person_id:
            continue
        amt = Decimal(str(ob["amount"])).quantize(Decimal("0.01"))
        kind = ob.get("kind")
        lena_delta = amt if kind == "Lena" else Decimal("0.00")
        dena_delta = amt if kind == "Dena" else Decimal("0.00")
        raw_items.append(
            {
                "entry_date": str(ob.get("as_of", ""))[:10],
                "sort_priority": 0,
                "created_at": str(ob.get("created_at", "")),
                "source": f"Opening {kind} / पुराना बाकी",
                "direction": "-",
                "amount": amt,
                "lena_delta": lena_delta,
                "dena_delta": dena_delta,
                "payment_mode": "-",
                "details": ob.get("remarks") or "-",
            }
        )

    purana_rows: list[dict[str, Any]] = []
    for tx in transactions:
        if tx.get("person_id") != person_id:
            continue
        cat_name = tx.get("category_name", "")
        amt = Decimal(str(tx["amount"])).quantize(Decimal("0.01"))

        if cat_name == CAT_PURANA_HISAAB:
            purana_rows.append(tx)
            continue

        if cat_name not in KHATA_ALL_CATS:
            continue

        lena_delta = Decimal("0.00")
        dena_delta = Decimal("0.00")
        if cat_name in KHATA_LENA_ADD_CATS:
            lena_delta = amt
        elif cat_name in KHATA_LENA_SUB_CATS:
            lena_delta = -amt
        elif cat_name in KHATA_DENA_ADD_CATS:
            dena_delta = amt
        elif cat_name in KHATA_DENA_SUB_CATS:
            dena_delta = -amt

        detail_parts = [p for p in (tx.get("purpose"), tx.get("remarks")) if p]
        raw_items.append(
            {
                "entry_date": str(tx.get("txn_date", ""))[:10],
                "sort_priority": 1,
                "created_at": str(tx.get("created_at", "")),
                "source": cat_name,
                "direction": tx.get("direction", ""),
                "amount": amt,
                "lena_delta": lena_delta,
                "dena_delta": dena_delta,
                "payment_mode": tx.get("payment_mode", "Cash"),
                "details": " | ".join(detail_parts) if detail_parts else "-",
            }
        )

    raw_items.sort(
        key=lambda item: (item["entry_date"], item["sort_priority"], item["created_at"])
    )

    running_lena = Decimal("0.00")
    running_dena = Decimal("0.00")
    ledger_rows: list[dict[str, Any]] = []
    for item in raw_items:
        running_lena += item["lena_delta"]
        running_dena += item["dena_delta"]
        ledger_rows.append(
            {
                **item,
                "running_lena": running_lena,
                "running_dena": running_dena,
            }
        )

    purana_rows.sort(
        key=lambda r: (str(r.get("txn_date", ""))[:10], str(r.get("created_at", "")))
    )
    return ledger_rows, purana_rows


# ---------------------------------------------------------------------------
# Wallets / Accounts (ph_accounts) & Transfers (ph_transfers) - Step 3
# ---------------------------------------------------------------------------

def _to_decimal_balance(amount: Any) -> Decimal:
    """Validate and normalize a numeric opening balance to 2 decimal places."""
    if amount is None or str(amount).strip() == "":
        return Decimal("0.00")
    try:
        return Decimal(str(amount)).quantize(Decimal("0.01"))
    except (InvalidOperation, ValueError, TypeError) as exc:
        raise ValueError(
            "Please enter a valid number for opening balance / कृपया सही रकम दर्ज करें।"
        ) from exc


def _parse_optional_date(value: Any) -> date | None:
    """Parse a date, datetime, or ISO date string to date; return None if empty."""
    if value is None or value == "":
        return None
    if isinstance(value, datetime):
        return value.date()
    if isinstance(value, date):
        return value
    if isinstance(value, str):
        cleaned = value.strip()[:10]
        if not cleaned:
            return None
        return date.fromisoformat(cleaned)
    return None


def map_payment_mode_to_account_id(
    payment_mode: str | None,
    accounts: list[dict[str, Any]],
) -> str | None:
    """Map a legacy payment_mode ('Cash'/'Bank'/'UPI'/'Other') to a wallet id."""
    if not accounts:
        return None
    mode = (payment_mode or "Other").strip()
    if mode not in ACCOUNT_TYPES:
        mode = "Other"

    preferred_name = DEFAULT_WALLET_NAMES_BY_TYPE.get(mode, "")
    for acc in accounts:
        if acc.get("name") == preferred_name:
            return acc["id"]
    for acc in accounts:
        if acc.get("account_type") == mode:
            return acc["id"]
    for acc in accounts:
        if acc.get("account_type") == "Other":
            return acc["id"]
    return accounts[0]["id"]


def get_default_cash_account_id(accounts: list[dict[str, Any]]) -> str | None:
    """Return the default Cash wallet id (preferring active Cash wallet)."""
    active = [a for a in accounts if a.get("is_active", True)]
    pool = active or accounts
    if not pool:
        return None
    return map_payment_mode_to_account_id("Cash", pool)


def fetch_accounts(active_only: bool = True) -> list[dict[str, Any]]:
    """Return wallets ordered alphabetically by name (paginated)."""
    client = get_supabase()

    def _build():
        q = client.table("ph_accounts").select("*").order("name", desc=False)
        if active_only:
            q = q.eq("is_active", True)
        return q

    return _fetch_all_paginated(_build)


def create_account(
    name: str,
    account_type: str = "Cash",
    opening_balance: Any = 0,
    opening_date: date | None = None,
) -> dict[str, Any]:
    """Insert a new wallet into ph_accounts."""
    clean_name = (name or "").strip()
    if not clean_name:
        raise ValueError("Wallet name is required / वॉलेट का नाम जरूरी है।")
    if account_type not in ACCOUNT_TYPES:
        raise ValueError(f"Invalid account type: {account_type}")

    dec_opening = _to_decimal_balance(opening_balance)
    existing = fetch_accounts(active_only=False)
    if any(a["name"].strip().lower() == clean_name.lower() for a in existing):
        raise ValueError(
            "A wallet with this name already exists / यह वॉलेट पहले से मौजूद है।"
        )

    payload = {
        "name": clean_name,
        "account_type": account_type,
        "opening_balance": float(dec_opening),
        "opening_date": opening_date.isoformat() if isinstance(opening_date, date) else None,
        "is_active": True,
    }
    resp = get_supabase().table("ph_accounts").insert(payload).execute()
    if not resp.data:
        raise RuntimeError("Could not save wallet.")
    return resp.data[0]


def update_account(
    account_id: str,
    name: str,
    account_type: str,
    is_active: bool,
) -> dict[str, Any]:
    """Update wallet name, type, and active status."""
    clean_name = (name or "").strip()
    if not clean_name:
        raise ValueError("Wallet name is required / वॉलेट का नाम जरूरी है।")
    if account_type not in ACCOUNT_TYPES:
        raise ValueError(f"Invalid account type: {account_type}")

    existing = fetch_accounts(active_only=False)
    if any(
        a["id"] != account_id and a["name"].strip().lower() == clean_name.lower()
        for a in existing
    ):
        raise ValueError(
            "Another wallet with this name already exists / यह नाम पहले से मौजूद है।"
        )

    payload = {
        "name": clean_name,
        "account_type": account_type,
        "is_active": bool(is_active),
    }
    resp = (
        get_supabase()
        .table("ph_accounts")
        .update(payload)
        .eq("id", account_id)
        .execute()
    )
    if not resp.data:
        raise RuntimeError("Could not update wallet.")
    return resp.data[0]


def set_account_opening_balance(
    account_id: str,
    opening_balance: Any,
    opening_date: date | None,
) -> dict[str, Any]:
    """Update opening_balance and optional opening_date for a wallet."""
    dec_opening = _to_decimal_balance(opening_balance)
    closed_for_wallet = [
        d
        for dc in fetch_day_closes()
        if dc.get("status") == "Closed" and dc.get("wallet_id") == account_id
        for d in (_parse_optional_date(dc.get("close_date")),)
        if d is not None
    ]
    if closed_for_wallet:
        raise DayClosedError(closed_for_wallet)
    if isinstance(opening_date, date):
        check_dates_not_closed([opening_date])

    payload = {
        "opening_balance": float(dec_opening),
        "opening_date": opening_date.isoformat() if isinstance(opening_date, date) else None,
    }
    resp = (
        get_supabase()
        .table("ph_accounts")
        .update(payload)
        .eq("id", account_id)
        .execute()
    )
    if not resp.data:
        raise RuntimeError("Could not update wallet opening balance.")
    return resp.data[0]


def set_account_active(account_id: str, is_active: bool) -> dict[str, Any]:
    """Activate or deactivate a wallet."""
    resp = (
        get_supabase()
        .table("ph_accounts")
        .update({"is_active": bool(is_active)})
        .eq("id", account_id)
        .execute()
    )
    if not resp.data:
        raise RuntimeError("Could not update wallet status.")
    return resp.data[0]


def wallet_has_entries(account_id: str) -> bool:
    """Return True if any transaction or transfer references this wallet."""
    client = get_supabase()
    tx_resp = (
        client.table("ph_transactions")
        .select("id")
        .eq("account_id", account_id)
        .limit(1)
        .execute()
    )
    if tx_resp.data:
        return True

    tr_resp = (
        client.table("ph_transfers")
        .select("id")
        .or_(f"from_account_id.eq.{account_id},to_account_id.eq.{account_id}")
        .limit(1)
        .execute()
    )
    return bool(tr_resp.data)


def delete_account(account_id: str) -> None:
    """Delete a wallet only when it has no transactions or transfers."""
    if wallet_has_entries(account_id):
        raise ValueError(
            "Cannot delete a wallet that has transactions or transfers. Please deactivate it instead. / "
            "इस वॉलेट में एंट्री या ट्रांसफर मौजूद हैं, इसे हटाया नहीं जा सकता — कृपया निष्क्रिय करें।"
        )
    get_supabase().table("ph_accounts").delete().eq("id", account_id).execute()


def _validate_transfer_fields(
    transfer_date: date,
    from_account_id: str | None,
    to_account_id: str | None,
    amount: Any,
) -> tuple[str, str, str, Decimal]:
    """Validate wallet transfer inputs."""
    if not isinstance(transfer_date, date):
        raise ValueError("Valid transfer date is required / सही तारीख चुनें।")
    from_id = (from_account_id or "").strip()
    to_id = (to_account_id or "").strip()
    if not from_id or not to_id:
        raise ValueError("Both From and To wallets are required / दोनों वॉलेट चुनें।")
    if from_id == to_id:
        raise ValueError(
            "From Wallet and To Wallet must be different / दोनों वॉलेट अलग-अलग होने चाहिए।"
        )
    dec_amount = _to_decimal_amount(amount)
    return transfer_date.isoformat(), from_id, to_id, dec_amount


def fetch_transfers(
    start_date: date | None = None,
    end_date: date | None = None,
    account_id: str | None = None,
) -> list[dict[str, Any]]:
    """Fetch wallet transfers (paginated), newest first, with account names."""
    client = get_supabase()

    def _build():
        q = (
            client.table("ph_transfers")
            .select("*")
            .order("transfer_date", desc=True)
            .order("created_at", desc=True)
        )
        if start_date is not None:
            q = q.gte("transfer_date", start_date.isoformat())
        if end_date is not None:
            q = q.lte("transfer_date", end_date.isoformat())
        if account_id:
            q = q.or_(
                f"from_account_id.eq.{account_id},to_account_id.eq.{account_id}"
            )
        return q

    rows = _fetch_all_paginated(_build)
    if not rows:
        return []
    accounts = {a["id"]: a["name"] for a in fetch_accounts(active_only=False)}
    for row in rows:
        row["from_account_name"] = accounts.get(row.get("from_account_id"), "Unknown")
        row["to_account_name"] = accounts.get(row.get("to_account_id"), "Unknown")
    return rows


def create_transfer(
    transfer_date: date,
    from_account_id: str,
    to_account_id: str,
    amount: Any,
    remarks: str | None = None,
) -> dict[str, Any]:
    """Insert a transfer between two different wallets."""
    iso_date, from_id, to_id, dec_amount = _validate_transfer_fields(
        transfer_date=transfer_date,
        from_account_id=from_account_id,
        to_account_id=to_account_id,
        amount=amount,
    )
    check_dates_not_closed([transfer_date])
    payload = {
        "transfer_date": iso_date,
        "from_account_id": from_id,
        "to_account_id": to_id,
        "amount": float(dec_amount),
        "remarks": (remarks or "").strip() or None,
    }
    resp = get_supabase().table("ph_transfers").insert(payload).execute()
    if not resp.data:
        raise RuntimeError("Could not save transfer.")
    return resp.data[0]


def update_transfer(
    transfer_id: str,
    transfer_date: date,
    from_account_id: str,
    to_account_id: str,
    amount: Any,
    remarks: str | None = None,
) -> dict[str, Any]:
    """Update an existing wallet transfer."""
    old_date = _fetch_single_date("ph_transfers", transfer_id, "transfer_date")
    check_dates_not_closed([old_date, transfer_date])
    iso_date, from_id, to_id, dec_amount = _validate_transfer_fields(
        transfer_date=transfer_date,
        from_account_id=from_account_id,
        to_account_id=to_account_id,
        amount=amount,
    )
    payload = {
        "transfer_date": iso_date,
        "from_account_id": from_id,
        "to_account_id": to_id,
        "amount": float(dec_amount),
        "remarks": (remarks or "").strip() or None,
    }
    resp = (
        get_supabase()
        .table("ph_transfers")
        .update(payload)
        .eq("id", transfer_id)
        .execute()
    )
    if not resp.data:
        raise RuntimeError("Could not update transfer.")
    return resp.data[0]


def delete_transfer(transfer_id: str) -> None:
    """Permanently delete a wallet transfer."""
    old_date = _fetch_single_date("ph_transfers", transfer_id, "transfer_date")
    check_dates_not_closed([old_date])
    get_supabase().table("ph_transfers").delete().eq("id", transfer_id).execute()


def compute_wallet_balance(
    account: dict[str, Any],
    transactions: list[dict[str, Any]],
    transfers: list[dict[str, Any]],
    as_of_date: date | None = None,
) -> dict[str, Decimal]:
    """Compute wallet balance on a given date using the exact Step 3 balance rule.

    balance = opening_balance + In - Out + transfers_in - transfers_out,
    counting ONLY entries dated on or after opening_date (if set) and <= as_of_date.
    ph_opening_balances entries are never included.
    """
    cutoff = as_of_date or get_ist_today()
    account_id = account["id"]
    opening_balance = _to_decimal_balance(account.get("opening_balance", 0))
    opening_date = _parse_optional_date(account.get("opening_date"))

    total_in = Decimal("0.00")
    total_out = Decimal("0.00")
    transfers_in = Decimal("0.00")
    transfers_out = Decimal("0.00")

    for tx in transactions:
        if tx.get("account_id") != account_id:
            continue
        tx_date = _parse_optional_date(tx.get("txn_date"))
        if tx_date is None or tx_date > cutoff:
            continue
        if opening_date is not None and tx_date < opening_date:
            continue
        amt = Decimal(str(tx["amount"])).quantize(Decimal("0.01"))
        if tx.get("direction") == "In":
            total_in += amt
        elif tx.get("direction") == "Out":
            total_out += amt

    for tr in transfers:
        tr_date = _parse_optional_date(tr.get("transfer_date"))
        if tr_date is None or tr_date > cutoff:
            continue
        if opening_date is not None and tr_date < opening_date:
            continue
        amt = Decimal(str(tr["amount"])).quantize(Decimal("0.01"))
        if tr.get("to_account_id") == account_id:
            transfers_in += amt
        if tr.get("from_account_id") == account_id:
            transfers_out += amt

    balance = opening_balance + total_in - total_out + transfers_in - transfers_out
    return {
        "opening_balance": opening_balance,
        "total_in": total_in,
        "total_out": total_out,
        "transfers_in": transfers_in,
        "transfers_out": transfers_out,
        "balance": balance,
    }


def build_wallet_statement(
    account: dict[str, Any],
    transactions: list[dict[str, Any]],
    transfers: list[dict[str, Any]],
    start_date: date | None = None,
    end_date: date | None = None,
) -> tuple[list[dict[str, Any]], int]:
    """Build chronological wallet statement with running balance and date filters.

    Returns (statement_rows, ignored_before_opening_count).
    """
    account_id = account["id"]
    opening_balance = _to_decimal_balance(account.get("opening_balance", 0))
    opening_date = _parse_optional_date(account.get("opening_date"))

    raw_items: list[dict[str, Any]] = []
    ignored_before = 0

    for tx in transactions:
        if tx.get("account_id") != account_id:
            continue
        tx_date = _parse_optional_date(tx.get("txn_date"))
        if tx_date is None:
            continue
        if opening_date is not None and tx_date < opening_date:
            ignored_before += 1
            continue

        amt = Decimal(str(tx["amount"])).quantize(Decimal("0.01"))
        direction = tx.get("direction", "")
        delta = amt if direction == "In" else -amt
        details_parts = [p for p in (tx.get("person_name"), tx.get("purpose"), tx.get("remarks")) if p]
        raw_items.append(
            {
                "entry_date": tx_date.isoformat(),
                "sort_priority": 1,
                "created_at": str(tx.get("created_at", "")),
                "entry_type": f"{direction} ({tx.get('category_name', '')})",
                "credit": amt if direction == "In" else Decimal("0.00"),
                "debit": amt if direction == "Out" else Decimal("0.00"),
                "delta": delta,
                "details": " | ".join(details_parts) if details_parts else "-",
            }
        )

    for tr in transfers:
        from_id = tr.get("from_account_id")
        to_id = tr.get("to_account_id")
        if account_id not in (from_id, to_id):
            continue
        tr_date = _parse_optional_date(tr.get("transfer_date"))
        if tr_date is None:
            continue
        if opening_date is not None and tr_date < opening_date:
            ignored_before += 1
            continue

        amt = Decimal(str(tr["amount"])).quantize(Decimal("0.01"))
        is_in = to_id == account_id
        other_name = (
            tr.get("from_account_name", "Unknown")
            if is_in
            else tr.get("to_account_name", "Unknown")
        )
        label = f"Transfer In from {other_name}" if is_in else f"Transfer Out to {other_name}"
        raw_items.append(
            {
                "entry_date": tr_date.isoformat(),
                "sort_priority": 2,
                "created_at": str(tr.get("created_at", "")),
                "entry_type": label,
                "credit": amt if is_in else Decimal("0.00"),
                "debit": amt if not is_in else Decimal("0.00"),
                "delta": amt if is_in else -amt,
                "details": tr.get("remarks") or "-",
            }
        )

    raw_items.sort(
        key=lambda item: (item["entry_date"], item["sort_priority"], item["created_at"])
    )

    running = opening_balance
    full_rows: list[dict[str, Any]] = []
    if opening_balance != Decimal("0.00") or opening_date is not None:
        full_rows.append(
            {
                "entry_date": opening_date.isoformat() if opening_date else "",
                "entry_type": "Opening Balance / ओपनिंग बैलेंस",
                "credit": opening_balance if opening_balance > 0 else Decimal("0.00"),
                "debit": -opening_balance if opening_balance < 0 else Decimal("0.00"),
                "running_balance": running,
                "details": (
                    f"Cut-off from {opening_date.strftime('%d-%m-%Y')}"
                    if opening_date
                    else "Starting balance"
                ),
            }
        )

    for item in raw_items:
        running += item["delta"]
        full_rows.append(
            {
                "entry_date": item["entry_date"],
                "entry_type": item["entry_type"],
                "credit": item["credit"],
                "debit": item["debit"],
                "running_balance": running,
                "details": item["details"],
            }
        )

    filtered: list[dict[str, Any]] = []
    for row in full_rows:
        row_d = _parse_optional_date(row.get("entry_date"))
        if start_date is not None and (row_d is None or row_d < start_date):
            continue
        if end_date is not None and (row_d is not None and row_d > end_date):
            continue
        filtered.append(row)

    return filtered, ignored_before


# ---------------------------------------------------------------------------
# Import Batches (ph_import_batches) - Step 4
# ---------------------------------------------------------------------------

def fetch_import_batches() -> list[dict[str, Any]]:
    """Fetch import batches ordered newest first (paginated)."""
    client = get_supabase()
    return _fetch_all_paginated(
        lambda: client.table("ph_import_batches")
        .select("*")
        .order("created_at", desc=True)
    )


def fetch_batch_transactions(batch_id: str) -> list[dict[str, Any]]:
    """Fetch all transactions belonging to a given import_batch_id (paginated)."""
    client = get_supabase()
    return _fetch_all_paginated(
        lambda: client.table("ph_transactions")
        .select("*")
        .eq("import_batch_id", batch_id)
    )


def create_import_batch(
    file_name: str,
    rows_total: int,
    rows_imported: int,
    rows_skipped: int,
) -> dict[str, Any]:
    """Create a ph_import_batches record."""
    payload = {
        "file_name": (file_name or "import").strip() or "import",
        "rows_total": int(rows_total),
        "rows_imported": int(rows_imported),
        "rows_skipped": int(rows_skipped),
        "status": "Imported",
    }
    resp = get_supabase().table("ph_import_batches").insert(payload).execute()
    if not resp.data:
        raise RuntimeError("Could not create import batch record.")
    return resp.data[0]


def bulk_insert_transactions(payloads: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Insert multiple transactions atomically in one request."""
    if not payloads:
        return []
    resp = get_supabase().table("ph_transactions").insert(payloads).execute()
    if not resp.data or len(resp.data) != len(payloads):
        raise RuntimeError("Bulk transaction insert did not save all rows.")
    return resp.data


def delete_people_by_ids(person_ids: list[str]) -> None:
    """Delete auto-created people rows during rollback."""
    if not person_ids:
        return
    get_supabase().table("ph_people").delete().in_("id", person_ids).execute()


def delete_import_batch_record(batch_id: str) -> None:
    """Delete transactions for a batch (if any) and the batch header during rollback."""
    client = get_supabase()
    client.table("ph_transactions").delete().eq("import_batch_id", batch_id).execute()
    client.table("ph_import_batches").delete().eq("id", batch_id).execute()


def undo_import_batch(batch_id: str) -> dict[str, Any]:
    """Undo an import batch unless any row was edited, deleted, or locked later."""
    batches = fetch_import_batches()
    batch = next((b for b in batches if b["id"] == batch_id), None)
    if batch is None:
        raise ValueError("Import batch not found. / यह इम्पोर्ट बैच नहीं मिला।")
    if batch.get("status") != "Imported":
        raise ValueError(
            "This import batch is already undone. / यह इम्पोर्ट पहले ही वापस लिया जा चुका है।"
        )

    batch_rows = fetch_batch_transactions(batch_id)
    expected_count = int(batch.get("rows_imported", 0))

    edited_rows = [r for r in batch_rows if r.get("updated_at") is not None]
    if edited_rows:
        raise ValueError(
            f"Cannot undo: {len(edited_rows)} row(s) from this import were edited later. / "
            f"इस इम्पोर्ट की {len(edited_rows)} एंट्री बाद में बदली जा चुकी हैं, इसलिए Undo नहीं हो सकता।"
        )

    locked_rows = [r for r in batch_rows if r.get("is_locked")]
    if locked_rows:
        raise ValueError(
            f"Cannot undo: {len(locked_rows)} row(s) from this import are locked. / "
            f"इस इम्पोर्ट की {len(locked_rows)} एंट्री लॉक हैं, इसलिए Undo नहीं हो सकता।"
        )

    if len(batch_rows) != expected_count:
        raise ValueError(
            f"Cannot undo: expected {expected_count} row(s), found {len(batch_rows)} "
            "(some rows were deleted or modified later). / "
            "कुछ एंट्री बाद में हटाई या बदली जा चुकी हैं, इसलिए Undo नहीं हो सकता।"
        )

    batch_txn_ids = {r["id"] for r in batch_rows if r.get("id")}
    if batch_txn_ids:
        check_dates_not_closed([r.get("txn_date") for r in batch_rows])
        all_settlements = fetch_nikasi_settlements()
        has_settled = any(
            s.get("nikasi_txn_id") in batch_txn_ids
            or s.get("return_txn_id") in batch_txn_ids
            for s in all_settlements
        )
        if has_settled:
            raise ValueError(
                "Cannot undo this import because a Counter Nikasi entry in this batch "
                "already has settlement(s) or is linked to a Nikasi return. Please undo "
                "the settlement on the Counter Nikasi page first. / "
                "इस इम्पोर्ट की काउंटर निकासी एंट्री का सेटलमेंट हो चुका है — "
                "पहले Counter Nikasi पेज से सेटलमेंट Undo करें।"
            )

    client = get_supabase()
    client.table("ph_transactions").delete().eq("import_batch_id", batch_id).execute()
    resp = (
        client.table("ph_import_batches")
        .update(
            {
                "status": "Undone",
                "undone_at": datetime.now(timezone.utc).isoformat(),
            }
        )
        .eq("id", batch_id)
        .execute()
    )
    if not resp.data:
        raise RuntimeError("Could not mark import batch as Undone.")
    return resp.data[0]


# ---------------------------------------------------------------------------
# Counter Nikasi Settlements & Status (ph_nikasi_settlements) - Step 5
# ---------------------------------------------------------------------------

def get_transaction_nikasi_lock_reason(txn_id: str) -> str | None:
    """Return a clear reason if a transaction is locked by Counter Nikasi settlements."""
    if not txn_id:
        return None
    client = get_supabase()
    settled_resp = (
        client.table("ph_nikasi_settlements")
        .select("id")
        .eq("nikasi_txn_id", txn_id)
        .limit(1)
        .execute()
    )
    if settled_resp.data:
        return (
            "This Counter Nikasi entry has settlement(s) and cannot be edited or deleted here. "
            "Please undo its settlements on the Counter Nikasi page first. / "
            "इस काउंटर निकासी का सेटलमेंट हो चुका है — पहले Counter Nikasi पेज पर सेटलमेंट Undo करें।"
        )

    return_resp = (
        client.table("ph_nikasi_settlements")
        .select("id")
        .eq("return_txn_id", txn_id)
        .limit(1)
        .execute()
    )
    if return_resp.data:
        return (
            "This transaction is linked to a Counter Nikasi return settlement and cannot be "
            "edited or deleted here. Please undo it on the Counter Nikasi page. / "
            "यह एंट्री Counter Nikasi वापसी से जुड़ी है — इसे Counter Nikasi पेज से ही Undo करें।"
        )
    return None


def fetch_nikasi_settlements(
    nikasi_txn_id: str | None = None,
) -> list[dict[str, Any]]:
    """Fetch Counter Nikasi settlements (paginated), newest first, with wallet names."""
    client = get_supabase()

    def _build():
        q = (
            client.table("ph_nikasi_settlements")
            .select("*")
            .order("settle_date", desc=True)
            .order("created_at", desc=True)
        )
        if nikasi_txn_id:
            q = q.eq("nikasi_txn_id", nikasi_txn_id)
        return q

    rows = _fetch_all_paginated(_build)
    if not rows:
        return []
    accounts = {a["id"]: a["name"] for a in fetch_accounts(active_only=False)}
    for row in rows:
        wid = row.get("wallet_id")
        row["wallet_name"] = accounts.get(wid, "") if wid else "-"
    return rows


def compute_nikasi_entry_status(
    nikasi_txn: dict[str, Any],
    settlements: list[dict[str, Any]],
) -> dict[str, Any]:
    """Compute Returned, Adjusted, Settled, Pending amounts and Status for one Counter Nikasi entry."""
    taken = Decimal(str(nikasi_txn.get("amount") or 0)).quantize(Decimal("0.01"))
    nikasi_id = nikasi_txn.get("id")

    returned = Decimal("0.00")
    adjusted = Decimal("0.00")
    entry_settlements: list[dict[str, Any]] = []

    for s in settlements:
        if s.get("nikasi_txn_id") != nikasi_id:
            continue
        entry_settlements.append(s)
        amt = Decimal(str(s.get("amount") or 0)).quantize(Decimal("0.01"))
        if s.get("settle_type") == "Returned":
            returned += amt
        elif s.get("settle_type") == "Adjusted":
            adjusted += amt

    settled = returned + adjusted
    pending = taken - settled
    if pending < Decimal("0.00"):
        pending = Decimal("0.00")

    if pending == Decimal("0.00"):
        status = "Settled"
    elif settled == Decimal("0.00"):
        status = "Pending"
    else:
        status = "Partly settled"

    return {
        "taken_amount": taken,
        "returned_amount": returned,
        "adjusted_amount": adjusted,
        "settled_amount": settled,
        "pending_amount": pending,
        "status": status,
        "settlements": entry_settlements,
    }


def _validate_nikasi_settlement_inputs(
    nikasi_txn: dict[str, Any],
    settle_date: date,
    settle_type: str,
    amount: Any,
    wallet_id: str | None,
    existing_settlements: list[dict[str, Any]],
    today_ist: date | None = None,
) -> tuple[Decimal, str | None]:
    """Validate settlement inputs (type, amount, date bounds, pending limit, wallet)."""
    if settle_type not in NIKASI_SETTLE_TYPES:
        raise ValueError("Settlement type must be Returned or Adjusted.")
    if not isinstance(settle_date, date):
        raise ValueError("Valid settlement date is required / सही तारीख चुनें।")

    entry_date = _parse_optional_date(nikasi_txn.get("txn_date"))
    if entry_date is not None and settle_date < entry_date:
        raise ValueError(
            f"Settlement date ({settle_date.strftime('%d-%m-%Y')}) cannot be before the "
            f"Counter Nikasi entry date ({entry_date.strftime('%d-%m-%Y')}). / "
            "सेटलमेंट की तारीख निकासी की तारीख से पहले नहीं हो सकती।"
        )

    ist_today = today_ist or get_ist_today()
    if settle_date > ist_today:
        raise ValueError(
            f"Settlement date ({settle_date.strftime('%d-%m-%Y')}) cannot be in the future. / "
            "सेटलमेंट की तारीख भविष्य की नहीं हो सकती।"
        )

    dec_amt = _to_decimal_amount(amount)
    status_info = compute_nikasi_entry_status(nikasi_txn, existing_settlements)
    pending = status_info["pending_amount"]
    if dec_amt > pending:
        raise ValueError(
            f"Settlement amount cannot exceed pending amount ({pending:.2f}). / "
            "सेटलमेंट रकम बाकी रकम से ज़्यादा नहीं हो सकती।"
        )

    clean_wallet: str | None = None
    if settle_type == "Returned":
        if not (wallet_id or "").strip():
            raise ValueError(
                "Wallet is required for Returned settlements / वापस आए पैसे के लिए वॉलेट चुनें।"
            )
        clean_wallet = wallet_id.strip()

    return dec_amt, clean_wallet


def settle_nikasi_entry(
    nikasi_txn: dict[str, Any],
    settle_date: date,
    settle_type: str,
    amount: Any,
    wallet_id: str | None = None,
    remarks: str | None = None,
    existing_settlements: list[dict[str, Any]] | None = None,
) -> dict[str, Any]:
    """Atomically settle a Counter Nikasi entry via Postgres RPC ph_settle_nikasi."""
    settlements = (
        existing_settlements
        if existing_settlements is not None
        else fetch_nikasi_settlements(nikasi_txn_id=nikasi_txn["id"])
    )
    dec_amt, clean_wallet = _validate_nikasi_settlement_inputs(
        nikasi_txn=nikasi_txn,
        settle_date=settle_date,
        settle_type=settle_type,
        amount=amount,
        wallet_id=wallet_id,
        existing_settlements=settlements,
    )
    check_dates_not_closed([settle_date])

    resp = (
        get_supabase()
        .rpc(
            "ph_settle_nikasi",
            {
                "p_nikasi_txn_id": nikasi_txn["id"],
                "p_settle_date": settle_date.isoformat(),
                "p_settle_type": settle_type,
                "p_amount": float(dec_amt),
                "p_wallet_id": clean_wallet,
                "p_remarks": (remarks or "").strip() or None,
            },
        )
        .execute()
    )
    data = resp.data
    if isinstance(data, list):
        if not data:
            raise RuntimeError("Could not save Counter Nikasi settlement.")
        return data[0]
    if not data:
        raise RuntimeError("Could not save Counter Nikasi settlement.")
    return data


def undo_nikasi_settlement(settlement_id: str) -> str:
    """Atomically undo a Counter Nikasi settlement via Postgres RPC ph_undo_nikasi_settlement."""
    if not (settlement_id or "").strip():
        raise ValueError("Settlement id is required.")
    clean_id = settlement_id.strip()
    old_date = _fetch_single_date("ph_nikasi_settlements", clean_id, "settle_date")
    check_dates_not_closed([old_date])
    get_supabase().rpc(
        "ph_undo_nikasi_settlement",
        {"p_settlement_id": clean_id},
    ).execute()
    return clean_id


# ---------------------------------------------------------------------------
# Day Close & Lock Checks (ph_day_closes, ph_day_close_log) - Step 6
# ---------------------------------------------------------------------------

def _fetch_single_date(table_name: str, row_id: str, date_col: str) -> date | None:
    """Fetch one row's date column safely for pre-mutation closed-day validation."""
    if not row_id:
        return None
    resp = (
        get_supabase()
        .table(table_name)
        .select(date_col)
        .eq("id", row_id)
        .limit(1)
        .execute()
    )
    if not resp.data:
        return None
    return _parse_optional_date(resp.data[0].get(date_col))


def fetch_day_closes() -> list[dict[str, Any]]:
    """Fetch all Day Close rows (paginated), newest date first."""
    client = get_supabase()
    rows = _fetch_all_paginated(
        lambda: client.table("ph_day_closes")
        .select("*")
        .order("close_date", desc=True)
    )
    if not rows:
        return []
    accounts = {a["id"]: a["name"] for a in fetch_accounts(active_only=False)}
    for row in rows:
        row["wallet_name"] = accounts.get(row.get("wallet_id"), "Cash")
    return rows


def fetch_day_close_logs() -> list[dict[str, Any]]:
    """Fetch append-only Day Close audit logs (paginated), newest first."""
    client = get_supabase()
    return _fetch_all_paginated(
        lambda: client.table("ph_day_close_log")
        .select("*")
        .order("created_at", desc=True)
    )


def get_closed_dates(day_closes: list[dict[str, Any]] | None = None) -> set[date]:
    """Return the set of dates whose current Day Close status is Closed."""
    rows = day_closes if day_closes is not None else fetch_day_closes()
    closed: set[date] = set()
    for row in rows:
        if row.get("status") != "Closed":
            continue
        parsed = _parse_optional_date(row.get("close_date"))
        if parsed is not None:
            closed.add(parsed)
    return closed


def check_dates_not_closed(
    dates_to_check: list[date | str | None],
    closed_dates: set[date] | None = None,
) -> None:
    """Raise DayClosedError if any supplied date is currently Closed."""
    parsed_targets: list[date] = []
    for raw in dates_to_check:
        d = raw if isinstance(raw, date) else _parse_optional_date(raw)
        if d is not None:
            parsed_targets.append(d)
    if not parsed_targets:
        return

    closed_set = closed_dates if closed_dates is not None else get_closed_dates()
    blocked = sorted({d for d in parsed_targets if d in closed_set})
    if blocked:
        raise DayClosedError(blocked)


def find_later_closed_dates(
    target_date: date,
    day_closes: list[dict[str, Any]],
) -> list[date]:
    """Return sorted dates strictly after target_date that currently have status Closed."""
    later: list[date] = []
    for row in day_closes:
        if row.get("status") != "Closed":
            continue
        d = _parse_optional_date(row.get("close_date"))
        if d is not None and d > target_date:
            later.append(d)
    return sorted(set(later))


def compute_day_close_preview(
    close_date: date,
    wallet: dict[str, Any],
    transactions: list[dict[str, Any]],
    transfers: list[dict[str, Any]],
) -> dict[str, Decimal]:
    """Compute exact Step 6 Day Close preview figures matching ph_close_day SQL.

    opening_cash = wallet balance at end of (close_date - 1 day), respecting opening_date.
    expected_cash = opening_cash + day In - day Out + day Transfers In - day Transfers Out.
    ph_opening_balances entries never affect Day Close.
    """
    wallet_id = wallet["id"]
    opening_date = _parse_optional_date(wallet.get("opening_date"))
    prev_date = close_date - timedelta(days=1)

    prev_bal = compute_wallet_balance(
        account=wallet,
        transactions=transactions,
        transfers=transfers,
        as_of_date=prev_date,
    )
    opening_cash = prev_bal["balance"]

    total_in = Decimal("0.00")
    total_out = Decimal("0.00")
    transfers_in = Decimal("0.00")
    transfers_out = Decimal("0.00")

    for tx in transactions:
        if tx.get("account_id") != wallet_id:
            continue
        tx_date = _parse_optional_date(tx.get("txn_date"))
        if tx_date != close_date:
            continue
        if opening_date is not None and tx_date < opening_date:
            continue
        amt = Decimal(str(tx.get("amount") or 0)).quantize(Decimal("0.01"))
        if tx.get("direction") == "In":
            total_in += amt
        elif tx.get("direction") == "Out":
            total_out += amt

    for tr in transfers:
        tr_date = _parse_optional_date(tr.get("transfer_date"))
        if tr_date != close_date:
            continue
        if opening_date is not None and tr_date < opening_date:
            continue
        amt = Decimal(str(tr.get("amount") or 0)).quantize(Decimal("0.01"))
        if tr.get("to_account_id") == wallet_id:
            transfers_in += amt
        if tr.get("from_account_id") == wallet_id:
            transfers_out += amt

    expected_cash = (
        opening_cash + total_in - total_out + transfers_in - transfers_out
    ).quantize(Decimal("0.01"))

    return {
        "opening_cash": opening_cash,
        "total_in": total_in,
        "total_out": total_out,
        "transfers_in": transfers_in,
        "transfers_out": transfers_out,
        "expected_cash": expected_cash,
    }


def get_unclosed_earlier_dates(
    close_date: date,
    wallet: dict[str, Any],
    day_closes: list[dict[str, Any]],
    transactions: list[dict[str, Any]],
    transfers: list[dict[str, Any]],
) -> list[date]:
    """List earlier dates (after wallet opening_date) before close_date not currently Closed."""
    wallet_id = wallet.get("id")
    opening_date = _parse_optional_date(wallet.get("opening_date"))
    closed_set = get_closed_dates(day_closes)

    candidate_dates: set[date] = set()
    for tx in transactions:
        if tx.get("account_id") != wallet_id:
            continue
        d = _parse_optional_date(tx.get("txn_date"))
        if d is not None and d < close_date and (opening_date is None or d >= opening_date):
            candidate_dates.add(d)

    for tr in transfers:
        if wallet_id not in (tr.get("from_account_id"), tr.get("to_account_id")):
            continue
        d = _parse_optional_date(tr.get("transfer_date"))
        if d is not None and d < close_date and (opening_date is None or d >= opening_date):
            candidate_dates.add(d)

    # Also check calendar days from opening_date (or earliest known close) up to close_date - 1
    # capped at 60 days so old empty history doesn't overwhelm the warning.
    range_start: date | None = opening_date
    if range_start is None:
        all_known = [_parse_optional_date(r.get("close_date")) for r in day_closes]
        valid_known = [d for d in all_known if d is not None and d < close_date]
        if valid_known:
            range_start = min(valid_known)
    if range_start is not None and range_start < close_date:
        capped_start = max(range_start, close_date - timedelta(days=60))
        cur = capped_start
        while cur < close_date:
            candidate_dates.add(cur)
            cur += timedelta(days=1)

    return sorted(d for d in candidate_dates if d not in closed_set)


def recheck_closed_days(
    day_closes: list[dict[str, Any]],
    accounts: list[dict[str, Any]],
    transactions: list[dict[str, Any]],
    transfers: list[dict[str, Any]],
) -> dict[str, dict[str, Any]]:
    """Recompute opening and expected cash for every Closed row once using pre-fetched data."""
    acc_map = {a["id"]: a for a in accounts}
    results: dict[str, dict[str, Any]] = {}

    for row in day_closes:
        cdate_str = str(row.get("close_date", ""))[:10]
        if row.get("status") != "Closed":
            results[cdate_str] = {
                "recheck_status": "-",
                "recomputed_opening_cash": None,
                "recomputed_expected_cash": None,
            }
            continue

        cdate = _parse_optional_date(row.get("close_date"))
        wallet = acc_map.get(row.get("wallet_id"))
        if cdate is None or wallet is None:
            results[cdate_str] = {
                "recheck_status": "UNKNOWN",
                "recomputed_opening_cash": None,
                "recomputed_expected_cash": None,
            }
            continue

        preview = compute_day_close_preview(
            close_date=cdate,
            wallet=wallet,
            transactions=transactions,
            transfers=transfers,
        )
        saved_opening = Decimal(str(row.get("opening_cash") or 0)).quantize(Decimal("0.01"))
        saved_expected = Decimal(str(row.get("expected_cash") or 0)).quantize(Decimal("0.01"))
        is_same = (
            preview["opening_cash"] == saved_opening
            and preview["expected_cash"] == saved_expected
        )
        results[cdate_str] = {
            "recheck_status": "OK" if is_same else "CHANGED",
            "recomputed_opening_cash": preview["opening_cash"],
            "recomputed_expected_cash": preview["expected_cash"],
        }

    return results


def close_day(
    close_date: date,
    wallet_id: str,
    actual_cash: Any,
    remarks: str | None = None,
    wallets: list[dict[str, Any]] | None = None,
    existing_closes: list[dict[str, Any]] | None = None,
    transactions: list[dict[str, Any]] | None = None,
    transfers: list[dict[str, Any]] | None = None,
    today_ist: date | None = None,
) -> dict[str, Any]:
    """Validate Day Close rules and invoke atomic Postgres RPC ph_close_day."""
    if not isinstance(close_date, date):
        raise ValueError("Valid date is required / सही तारीख चुनें।")

    ist_today = today_ist or get_ist_today()
    if close_date > ist_today:
        raise ValueError(
            f"Close date ({close_date.strftime('%d-%m-%Y')}) cannot be in the future. / "
            "भविष्य की तारीख बंद नहीं की जा सकती।"
        )

    clean_wallet_id = (wallet_id or "").strip()
    if not clean_wallet_id:
        raise ValueError("Cash wallet is required / कृपया नकद वॉलेट चुनें।")

    all_wallets = wallets if wallets is not None else fetch_accounts(active_only=False)
    wallet = next((w for w in all_wallets if w.get("id") == clean_wallet_id), None)
    if wallet is None:
        raise ValueError("Selected wallet not found / चुना गया वॉलेट नहीं मिला।")
    if wallet.get("account_type") != "Cash":
        raise ValueError(
            "Only a Cash wallet can be used for Day Close / केवल Cash वॉलेट से ही दिन बंद किया जा सकता है।"
        )

    opening_date = _parse_optional_date(wallet.get("opening_date"))
    if opening_date is not None and close_date < opening_date:
        raise ValueError(
            "This date is before the wallet's opening date, nothing to close. / "
            "यह तारीख वॉलेट की ओपनिंग तारीख से पहले की है, बंद करने के लिए कुछ नहीं है।"
        )

    if actual_cash is None or str(actual_cash).strip() == "":
        raise ValueError("Actual counted cash is required / कृपया गिना गया नकद लिखें।")
    try:
        dec_actual = Decimal(str(actual_cash)).quantize(Decimal("0.01"))
    except (InvalidOperation, ValueError) as exc:
        raise ValueError("Invalid actual cash amount / कृपया सही रकम लिखें।") from exc
    if dec_actual < Decimal("0.00"):
        raise ValueError("Actual cash cannot be negative / नकद रकम 0 से कम नहीं हो सकती।")

    closes = existing_closes if existing_closes is not None else fetch_day_closes()
    if close_date in get_closed_dates(closes):
        raise ValueError(
            f"Date {close_date.strftime('%d-%m-%Y')} is already Closed. Reopen it first if needed. / "
            "यह तारीख पहले से बंद (Closed) है।"
        )

    txs = transactions if transactions is not None else fetch_transactions()
    trs = transfers if transfers is not None else fetch_transfers()
    preview = compute_day_close_preview(close_date, wallet, txs, trs)
    diff = (dec_actual - preview["expected_cash"]).quantize(Decimal("0.01"))
    clean_remarks = (remarks or "").strip() or None
    if diff != Decimal("0.00") and not clean_remarks:
        raise ValueError(
            "Remarks are required when actual cash differs from expected cash. / "
            "अंतर (difference) होने पर कारण / टिप्पणी लिखना ज़रूरी है।"
        )

    resp = (
        get_supabase()
        .rpc(
            "ph_close_day",
            {
                "p_close_date": close_date.isoformat(),
                "p_wallet_id": clean_wallet_id,
                "p_actual_cash": float(dec_actual),
                "p_remarks": clean_remarks,
            },
        )
        .execute()
    )
    data = resp.data
    if isinstance(data, list):
        if not data:
            raise RuntimeError("Could not close the day.")
        return data[0]
    if not data:
        raise RuntimeError("Could not close the day.")
    return data


def reopen_day(
    close_date: date,
    reason: str,
    existing_closes: list[dict[str, Any]] | None = None,
) -> dict[str, Any]:
    """Validate Reopen rules and invoke atomic Postgres RPC ph_reopen_day."""
    if not isinstance(close_date, date):
        raise ValueError("Valid date is required / सही तारीख चुनें।")

    clean_reason = (reason or "").strip()
    if len(clean_reason) < 5:
        raise ValueError(
            "A reason of at least 5 characters is required to reopen a closed day. / "
            "बंद दिन को फिर से खोलने के लिए कम से कम 5 अक्षरों का कारण लिखना ज़रूरी है।"
        )

    closes = existing_closes if existing_closes is not None else fetch_day_closes()
    if close_date not in get_closed_dates(closes):
        raise ValueError(
            f"Only a Closed date can be reopened ({close_date.strftime('%d-%m-%Y')} is not Closed). / "
            "केवल बंद (Closed) तारीख को ही फिर से खोला जा सकता है।"
        )

    resp = (
        get_supabase()
        .rpc(
            "ph_reopen_day",
            {
                "p_close_date": close_date.isoformat(),
                "p_reason": clean_reason,
            },
        )
        .execute()
    )
    data = resp.data
    if isinstance(data, list):
        if not data:
            raise RuntimeError("Could not reopen the day.")
        return data[0]
    if not data:
        raise RuntimeError("Could not reopen the day.")
    return data


# ---------------------------------------------------------------------------
# Step 9: JSON Backup Manifest, Validation, Atomic Restore & Verification
# ---------------------------------------------------------------------------


def is_restore_enabled() -> bool:
    """Return True only when secret/env ENABLE_RESTORE is explicitly set to 'true'."""
    val = get_setting("ENABLE_RESTORE")
    return str(val or "").strip().lower() == "true"


def _parse_uuid_str(val: Any) -> str | None:
    """Return normalized UUID string or None if invalid."""
    if val is None or isinstance(val, bool):
        return None
    s = str(val).strip()
    if not s:
        return None
    try:
        return str(uuid.UUID(s))
    except (ValueError, AttributeError, TypeError):
        return None


def _parse_decimal_val(val: Any) -> Decimal | None:
    """Parse numeric/string into quantized 2-decimal Decimal or None."""
    if val is None or isinstance(val, bool) or str(val).strip() == "":
        return None
    try:
        return Decimal(str(val)).quantize(Decimal("0.01"))
    except (InvalidOperation, ValueError, TypeError):
        return None


def compute_backup_snapshot(raw_tables: dict[str, list[dict[str, Any]]]) -> dict[str, Any]:
    """Compute manifest/verification snapshot (counts, In/Out, wallet balances, Nikasi, closed dates)."""
    row_counts = {
        tname: len(raw_tables.get(tname) or [])
        for tname in BACKUP_TABLE_ORDER
    }
    txs = raw_tables.get("ph_transactions") or []
    cats = raw_tables.get("ph_categories") or []
    accounts = raw_tables.get("ph_accounts") or []
    transfers = raw_tables.get("ph_transfers") or []
    settlements = raw_tables.get("ph_nikasi_settlements") or []
    day_closes = raw_tables.get("ph_day_closes") or []

    total_in = Decimal("0.00")
    total_out = Decimal("0.00")
    for tx in txs:
        amt = _parse_decimal_val(tx.get("amount")) or Decimal("0.00")
        if tx.get("direction") == "In":
            total_in += amt
        elif tx.get("direction") == "Out":
            total_out += amt

    wallet_balances: list[dict[str, Any]] = []
    for w in sorted(accounts, key=lambda x: (str(x.get("name") or ""), str(x.get("id") or ""))):
        bal_info = compute_wallet_balance(
            account=w,
            transactions=txs,
            transfers=transfers,
            as_of_date=None,
        )
        wallet_balances.append(
            {
                "id": str(w.get("id") or ""),
                "name": str(w.get("name") or ""),
                "account_type": str(w.get("account_type") or ""),
                "balance": f"{bal_info['balance']:.2f}",
            }
        )

    cat_name_by_id = {str(c.get("id") or ""): str(c.get("name") or "") for c in cats}
    nikasi_statuses: dict[str, dict[str, str]] = {}
    for tx in txs:
        if (
            tx.get("direction") == "Out"
            and cat_name_by_id.get(str(tx.get("category_id") or "")) == CAT_COUNTER_NIKASI
        ):
            st_info = compute_nikasi_entry_status(tx, settlements)
            nikasi_statuses[str(tx.get("id") or "")] = {
                "status": str(st_info["status"]),
                "pending_amount": f"{st_info['pending_amount']:.2f}",
                "settled_amount": f"{st_info['settled_amount']:.2f}",
            }

    closed_dates = sorted(d.isoformat() for d in get_closed_dates(day_closes))

    return {
        "row_counts": row_counts,
        "total_in": f"{total_in.quantize(Decimal('0.01')):.2f}",
        "total_out": f"{total_out.quantize(Decimal('0.01')):.2f}",
        "wallet_balances": wallet_balances,
        "nikasi_statuses": nikasi_statuses,
        "closed_dates": closed_dates,
    }


def build_json_backup_payload(
    raw_tables: dict[str, list[dict[str, Any]]] | None = None,
) -> dict[str, Any]:
    """Build full JSON backup dict including Step 9 manifest and all 10 tables."""
    tables_src = raw_tables if raw_tables is not None else fetch_all_tables_for_backup()
    ordered_tables = {
        tname: list(tables_src.get(tname) or [])
        for tname in BACKUP_TABLE_ORDER
    }
    now_ist = datetime.now(IST_TZ)
    today_str = now_ist.date().isoformat()
    snapshot = compute_backup_snapshot(ordered_tables)
    manifest = {
        "format_version": BACKUP_MANIFEST_FORMAT_VERSION,
        "created_at_ist": now_ist.isoformat(timespec="seconds"),
        "row_counts": snapshot["row_counts"],
        "total_in": snapshot["total_in"],
        "total_out": snapshot["total_out"],
        "wallet_balances": snapshot["wallet_balances"],
    }
    return {
        "exported_at_ist_date": today_str,
        "manifest": manifest,
        "tables": ordered_tables,
    }


def validate_backup_payload(raw_bytes: bytes) -> dict[str, Any]:
    """Validate an uploaded JSON backup in memory without modifying the database."""
    errors: list[str] = []
    warnings: list[str] = []
    checks: list[dict[str, str]] = []
    file_size = len(raw_bytes or b"")

    def _add_check(name: str, passed: bool, detail: str) -> None:
        checks.append({"check": name, "status": "PASS" if passed else "FAIL", "detail": detail})
        if not passed:
            errors.append(f"{name}: {detail}")

    size_mb = file_size / (1024 * 1024)
    limit_mb = RESTORE_MAX_BYTES / (1024 * 1024)
    if file_size == 0:
        _add_check("File Size", False, "Uploaded file is empty (0 bytes).")
        return {
            "ok": False,
            "checks": checks,
            "errors": errors,
            "warnings": warnings,
            "file_size_bytes": file_size,
            "total_rows": 0,
            "row_counts": {},
            "has_manifest": False,
            "snapshot": None,
            "manifest": None,
            "payload": None,
        }

    size_ok = file_size <= RESTORE_MAX_BYTES
    _add_check(
        "File Size Limit",
        size_ok,
        f"{size_mb:.2f} MB (max safe limit {limit_mb:.1f} MB for single atomic restore).",
    )

    try:
        parsed = json.loads(raw_bytes.decode("utf-8"))
    except Exception as exc:
        _add_check("JSON Format", False, f"Invalid UTF-8 JSON file: {exc}")
        return {
            "ok": False,
            "checks": checks,
            "errors": errors,
            "warnings": warnings,
            "file_size_bytes": file_size,
            "total_rows": 0,
            "row_counts": {},
            "has_manifest": False,
            "snapshot": None,
            "manifest": None,
            "payload": None,
        }

    if not isinstance(parsed, dict) or not isinstance(parsed.get("tables"), dict):
        _add_check("JSON Structure", False, "Top-level JSON object must contain a 'tables' dictionary.")
        return {
            "ok": False,
            "checks": checks,
            "errors": errors,
            "warnings": warnings,
            "file_size_bytes": file_size,
            "total_rows": 0,
            "row_counts": {},
            "has_manifest": False,
            "snapshot": None,
            "manifest": None,
            "payload": None,
        }
    _add_check("JSON Structure", True, "Valid JSON object with 'tables' section.")

    tables: dict[str, Any] = parsed["tables"]
    missing_tables = [t for t in BACKUP_TABLE_ORDER if t not in tables or not isinstance(tables[t], list)]
    if missing_tables:
        _add_check(
            "Required Tables",
            False,
            f"Missing or invalid table lists: {', '.join(missing_tables)}",
        )
        return {
            "ok": False,
            "checks": checks,
            "errors": errors,
            "warnings": warnings,
            "file_size_bytes": file_size,
            "total_rows": 0,
            "row_counts": {},
            "has_manifest": False,
            "snapshot": None,
            "manifest": None,
            "payload": None,
        }
    _add_check("Required Tables", True, "All 10 tables present as lists.")

    row_counts = {t: len(tables[t]) for t in BACKUP_TABLE_ORDER}
    total_rows = sum(row_counts.values())
    rows_ok = total_rows <= RESTORE_MAX_TOTAL_ROWS
    _add_check(
        "Total Row Limit",
        rows_ok,
        f"{total_rows} total rows (max safe limit {RESTORE_MAX_TOTAL_ROWS} rows).",
    )

    # Column completeness & dict-row check
    col_issues: list[str] = []
    for tname in BACKUP_TABLE_ORDER:
        req_cols = set(BACKUP_TABLE_COLUMNS[tname])
        for idx, row in enumerate(tables[tname], start=1):
            if not isinstance(row, dict):
                col_issues.append(f"{tname} row {idx} is not an object")
                break
            missing_cols = sorted(req_cols - set(row.keys()))
            if missing_cols:
                col_issues.append(f"{tname} row {idx} missing columns: {', '.join(missing_cols)}")
                break
    _add_check(
        "Table Columns",
        not col_issues,
        "; ".join(col_issues) if col_issues else "All expected columns present across all non-empty tables.",
    )

    # Manifest verification (optional for older pre-Step-9 backups with clear warning)
    manifest = parsed.get("manifest")
    has_manifest = manifest is not None
    if not has_manifest:
        warnings.append(
            "Older backup without manifest: accepted, but pre-backup manifest comparison is skipped. / "
            "यह पुराना बैकअप है (manifest नहीं है) — चेतावनी के साथ स्वीकार किया गया।"
        )
        _add_check("Backup Manifest", True, "No manifest found (legacy backup accepted with warning).")
    elif not isinstance(manifest, dict):
        _add_check("Backup Manifest", False, "'manifest' must be a JSON object when present.")
    else:
        m_counts = manifest.get("row_counts")
        if not isinstance(m_counts, dict):
            _add_check("Backup Manifest", False, "Manifest is missing 'row_counts' dictionary.")
        else:
            mismatches = [
                f"{t} (manifest={m_counts.get(t)}, actual={row_counts[t]})"
                for t in BACKUP_TABLE_ORDER
                if m_counts.get(t) != row_counts[t]
            ]
            _add_check(
                "Manifest Row Counts",
                not mismatches,
                "; ".join(mismatches) if mismatches else "All 10 table counts match manifest.",
            )

    # Unique UUID IDs per table
    id_sets: dict[str, set[str]] = {}
    id_errors: list[str] = []
    for tname in BACKUP_TABLE_ORDER:
        seen: set[str] = set()
        for idx, row in enumerate(tables[tname], start=1):
            if not isinstance(row, dict):
                continue
            uid = _parse_uuid_str(row.get("id"))
            if uid is None:
                id_errors.append(f"{tname} row {idx} has invalid/missing UUID 'id'")
                break
            if uid in seen:
                id_errors.append(f"{tname} has duplicate id '{uid}'")
                break
            seen.add(uid)
        id_sets[tname] = seen
    _add_check(
        "Unique Row IDs",
        not id_errors,
        "; ".join(id_errors) if id_errors else "Every row across all 10 tables has a unique UUID id.",
    )

    # Value & Referential Integrity rules
    ref_errors: list[str] = []
    val_errors: list[str] = []

    for idx, row in enumerate(tables["ph_people"], start=1):
        if not isinstance(row, dict):
            continue
        if not str(row.get("name") or "").strip():
            val_errors.append(f"ph_people row {idx}: empty name")
        if row.get("person_type") not in PERSON_TYPES:
            val_errors.append(f"ph_people row {idx}: invalid person_type '{row.get('person_type')}'")

    cat_names: set[str] = set()
    cat_by_id: dict[str, dict[str, Any]] = {}
    for idx, row in enumerate(tables["ph_categories"], start=1):
        if not isinstance(row, dict):
            continue
        cname = str(row.get("name") or "").strip()
        if not cname:
            val_errors.append(f"ph_categories row {idx}: empty name")
        elif cname in cat_names:
            val_errors.append(f"ph_categories row {idx}: duplicate category name '{cname}'")
        cat_names.add(cname)
        if row.get("direction_type") not in DIRECTION_TYPES:
            val_errors.append(f"ph_categories row {idx}: invalid direction_type '{row.get('direction_type')}'")
        cid = _parse_uuid_str(row.get("id"))
        if cid:
            cat_by_id[cid] = row

    if not tables["ph_categories"]:
        val_errors.append("ph_categories cannot be empty.")
    else:
        missing_prot = sorted(p for p in PROTECTED_REPORT_CATEGORIES if p not in cat_names)
        if missing_prot:
            val_errors.append(f"ph_categories missing required system categories: {', '.join(missing_prot)}")

    acc_names: set[str] = set()
    acc_by_id: dict[str, dict[str, Any]] = {}
    has_cash_wallet = False
    for idx, row in enumerate(tables["ph_accounts"], start=1):
        if not isinstance(row, dict):
            continue
        aname = str(row.get("name") or "").strip()
        if not aname:
            val_errors.append(f"ph_accounts row {idx}: empty name")
        elif aname in acc_names:
            val_errors.append(f"ph_accounts row {idx}: duplicate wallet name '{aname}'")
        acc_names.add(aname)
        atype = row.get("account_type")
        if atype not in ACCOUNT_TYPES:
            val_errors.append(f"ph_accounts row {idx}: invalid account_type '{atype}'")
        elif atype == "Cash":
            has_cash_wallet = True
        if _parse_decimal_val(row.get("opening_balance")) is None:
            val_errors.append(f"ph_accounts row {idx}: invalid opening_balance")
        if row.get("opening_date") not in (None, "") and _parse_optional_date(row.get("opening_date")) is None:
            val_errors.append(f"ph_accounts row {idx}: invalid opening_date")
        aid = _parse_uuid_str(row.get("id"))
        if aid:
            acc_by_id[aid] = row

    if not has_cash_wallet:
        val_errors.append("ph_accounts must contain at least one wallet of type 'Cash'.")

    for idx, row in enumerate(tables["ph_import_batches"], start=1):
        if not isinstance(row, dict):
            continue
        if not str(row.get("file_name") or "").strip():
            val_errors.append(f"ph_import_batches row {idx}: empty file_name")
        if row.get("status") not in IMPORT_BATCH_STATUSES:
            val_errors.append(f"ph_import_batches row {idx}: invalid status '{row.get('status')}'")
        for cnt_col in ("rows_total", "rows_imported", "rows_skipped"):
            try:
                if int(row.get(cnt_col)) < 0:
                    val_errors.append(f"ph_import_batches row {idx}: negative {cnt_col}")
            except (TypeError, ValueError):
                val_errors.append(f"ph_import_batches row {idx}: invalid {cnt_col}")

    txn_by_id: dict[str, dict[str, Any]] = {}
    for idx, row in enumerate(tables["ph_transactions"], start=1):
        if not isinstance(row, dict):
            continue
        if _parse_optional_date(row.get("txn_date")) is None:
            val_errors.append(f"ph_transactions row {idx}: invalid txn_date")
        if row.get("direction") not in DIRECTIONS:
            val_errors.append(f"ph_transactions row {idx}: invalid direction '{row.get('direction')}'")
        amt = _parse_decimal_val(row.get("amount"))
        if amt is None or amt <= Decimal("0.00"):
            val_errors.append(f"ph_transactions row {idx}: amount must be > 0")
        if row.get("payment_mode") not in PAYMENT_MODES:
            val_errors.append(f"ph_transactions row {idx}: invalid payment_mode '{row.get('payment_mode')}'")

        cid = _parse_uuid_str(row.get("category_id"))
        if cid is None or cid not in id_sets["ph_categories"]:
            ref_errors.append(f"ph_transactions row {idx}: missing/unknown category_id")
        pid = row.get("person_id")
        if pid is not None and str(pid).strip() != "":
            pid_u = _parse_uuid_str(pid)
            if pid_u is None or pid_u not in id_sets["ph_people"]:
                ref_errors.append(f"ph_transactions row {idx}: unknown person_id '{pid}'")
        aid = _parse_uuid_str(row.get("account_id"))
        if aid is None or aid not in id_sets["ph_accounts"]:
            ref_errors.append(f"ph_transactions row {idx}: missing/unknown account_id")
        bid = row.get("import_batch_id")
        if bid is not None and str(bid).strip() != "":
            bid_u = _parse_uuid_str(bid)
            if bid_u is None or bid_u not in id_sets["ph_import_batches"]:
                ref_errors.append(f"ph_transactions row {idx}: unknown import_batch_id '{bid}'")

        tid = _parse_uuid_str(row.get("id"))
        if tid:
            txn_by_id[tid] = row

    for idx, row in enumerate(tables["ph_opening_balances"], start=1):
        if not isinstance(row, dict):
            continue
        pid = _parse_uuid_str(row.get("person_id"))
        if pid is None or pid not in id_sets["ph_people"]:
            ref_errors.append(f"ph_opening_balances row {idx}: unknown person_id")
        if row.get("kind") not in OPENING_KINDS:
            val_errors.append(f"ph_opening_balances row {idx}: invalid kind '{row.get('kind')}'")
        amt = _parse_decimal_val(row.get("amount"))
        if amt is None or amt <= Decimal("0.00"):
            val_errors.append(f"ph_opening_balances row {idx}: amount must be > 0")
        if _parse_optional_date(row.get("as_of")) is None:
            val_errors.append(f"ph_opening_balances row {idx}: invalid as_of date")

    for idx, row in enumerate(tables["ph_transfers"], start=1):
        if not isinstance(row, dict):
            continue
        if _parse_optional_date(row.get("transfer_date")) is None:
            val_errors.append(f"ph_transfers row {idx}: invalid transfer_date")
        from_id = _parse_uuid_str(row.get("from_account_id"))
        to_id = _parse_uuid_str(row.get("to_account_id"))
        if from_id is None or from_id not in id_sets["ph_accounts"]:
            ref_errors.append(f"ph_transfers row {idx}: unknown from_account_id")
        if to_id is None or to_id not in id_sets["ph_accounts"]:
            ref_errors.append(f"ph_transfers row {idx}: unknown to_account_id")
        if from_id and to_id and from_id == to_id:
            val_errors.append(f"ph_transfers row {idx}: from_account_id and to_account_id cannot be the same")
        amt = _parse_decimal_val(row.get("amount"))
        if amt is None or amt <= Decimal("0.00"):
            val_errors.append(f"ph_transfers row {idx}: amount must be > 0")

    settled_sum_by_nikasi: dict[str, Decimal] = {}
    for idx, row in enumerate(tables["ph_nikasi_settlements"], start=1):
        if not isinstance(row, dict):
            continue
        if _parse_optional_date(row.get("settle_date")) is None:
            val_errors.append(f"ph_nikasi_settlements row {idx}: invalid settle_date")
        stype = row.get("settle_type")
        if stype not in NIKASI_SETTLE_TYPES:
            val_errors.append(f"ph_nikasi_settlements row {idx}: invalid settle_type '{stype}'")
        amt = _parse_decimal_val(row.get("amount"))
        if amt is None or amt <= Decimal("0.00"):
            val_errors.append(f"ph_nikasi_settlements row {idx}: amount must be > 0")

        ntx_id = _parse_uuid_str(row.get("nikasi_txn_id"))
        if ntx_id is None or ntx_id not in txn_by_id:
            ref_errors.append(f"ph_nikasi_settlements row {idx}: unknown nikasi_txn_id")
        else:
            ntx = txn_by_id[ntx_id]
            ntx_cat = str((cat_by_id.get(str(ntx.get("category_id") or "")) or {}).get("name") or "")
            if ntx.get("direction") != "Out" or ntx_cat != CAT_COUNTER_NIKASI:
                val_errors.append(f"ph_nikasi_settlements row {idx}: nikasi_txn_id does not point to a Counter Nikasi Out entry")
            if amt is not None:
                settled_sum_by_nikasi[ntx_id] = settled_sum_by_nikasi.get(ntx_id, Decimal("0.00")) + amt
                ntx_amt = _parse_decimal_val(ntx.get("amount")) or Decimal("0.00")
                if settled_sum_by_nikasi[ntx_id] > ntx_amt:
                    val_errors.append(f"ph_nikasi_settlements row {idx}: total settled exceeds Counter Nikasi amount")

        wid_raw = row.get("wallet_id")
        ret_raw = row.get("return_txn_id")
        if stype == "Returned":
            wid = _parse_uuid_str(wid_raw)
            if wid is None or wid not in id_sets["ph_accounts"]:
                ref_errors.append(f"ph_nikasi_settlements row {idx}: Returned settlement requires valid wallet_id")
            if ret_raw is not None and str(ret_raw).strip() != "":
                ret_id = _parse_uuid_str(ret_raw)
                if ret_id is None or ret_id not in txn_by_id:
                    ref_errors.append(f"ph_nikasi_settlements row {idx}: unknown return_txn_id")
        elif stype == "Adjusted":
            if wid_raw is not None and str(wid_raw).strip() != "":
                val_errors.append(f"ph_nikasi_settlements row {idx}: Adjusted settlement must have empty wallet_id")
            if ret_raw is not None and str(ret_raw).strip() != "":
                val_errors.append(f"ph_nikasi_settlements row {idx}: Adjusted settlement must have empty return_txn_id")

    seen_close_dates: set[date] = set()
    for idx, row in enumerate(tables["ph_day_closes"], start=1):
        if not isinstance(row, dict):
            continue
        cd = _parse_optional_date(row.get("close_date"))
        if cd is None:
            val_errors.append(f"ph_day_closes row {idx}: invalid close_date")
        elif cd in seen_close_dates:
            val_errors.append(f"ph_day_closes row {idx}: duplicate close_date '{cd}'")
        else:
            seen_close_dates.add(cd)
        wid = _parse_uuid_str(row.get("wallet_id"))
        if wid is None or wid not in id_sets["ph_accounts"]:
            ref_errors.append(f"ph_day_closes row {idx}: unknown wallet_id")
        elif (acc_by_id.get(wid) or {}).get("account_type") != "Cash":
            val_errors.append(f"ph_day_closes row {idx}: wallet_id must point to a Cash wallet")
        act = _parse_decimal_val(row.get("actual_cash"))
        if act is None or act < Decimal("0.00"):
            val_errors.append(f"ph_day_closes row {idx}: actual_cash must be >= 0")
        if row.get("status") not in DAY_CLOSE_STATUSES:
            val_errors.append(f"ph_day_closes row {idx}: invalid status '{row.get('status')}'")

    for idx, row in enumerate(tables["ph_day_close_log"], start=1):
        if not isinstance(row, dict):
            continue
        if _parse_optional_date(row.get("close_date")) is None:
            val_errors.append(f"ph_day_close_log row {idx}: invalid close_date")
        if row.get("action") not in DAY_CLOSE_ACTIONS:
            val_errors.append(f"ph_day_close_log row {idx}: invalid action '{row.get('action')}'")

    _add_check(
        "Foreign-Key References",
        not ref_errors,
        "; ".join(ref_errors[:8]) if ref_errors else "All cross-table references resolve to rows inside the file.",
    )
    _add_check(
        "Database Value Rules",
        not val_errors,
        "; ".join(val_errors[:8]) if val_errors else "All dates, amounts (> 0), directions, statuses, and protected categories are valid.",
    )

    snapshot: dict[str, Any] | None = None
    if not col_issues and not id_errors:
        snapshot = compute_backup_snapshot(tables)
        if isinstance(manifest, dict):
            m_in = _parse_decimal_val(manifest.get("total_in"))
            m_out = _parse_decimal_val(manifest.get("total_out"))
            s_in = _parse_decimal_val(snapshot["total_in"])
            s_out = _parse_decimal_val(snapshot["total_out"])
            if m_in is not None and m_out is not None and (m_in != s_in or m_out != s_out):
                _add_check(
                    "Manifest Totals Match",
                    False,
                    f"Manifest totals (In={m_in}, Out={m_out}) do not match rows (In={s_in}, Out={s_out}).",
                )
            elif m_in is not None and m_out is not None:
                _add_check("Manifest Totals Match", True, "Manifest Total In & Total Out match backup rows.")

    return {
        "ok": len(errors) == 0,
        "checks": checks,
        "errors": errors,
        "warnings": warnings,
        "file_size_bytes": file_size,
        "total_rows": total_rows,
        "row_counts": row_counts,
        "has_manifest": has_manifest,
        "snapshot": snapshot,
        "manifest": manifest if isinstance(manifest, dict) else None,
        "payload": {"tables": {t: tables[t] for t in BACKUP_TABLE_ORDER}} if len(errors) == 0 else None,
    }


def check_restore_target_empty(
    raw_tables: dict[str, list[dict[str, Any]]] | None = None,
) -> tuple[bool, str, dict[str, int]]:
    """Return (is_empty_ok, message, counts) verifying target DB holds no custom/business rows."""
    tables = raw_tables if raw_tables is not None else fetch_all_tables_for_backup()
    counts = {tname: len(tables.get(tname) or []) for tname in BACKUP_TABLE_ORDER}

    non_empty_ops = [
        f"{tname} ({counts[tname]})"
        for tname in BACKUP_TABLE_ORDER
        if tname not in ("ph_categories", "ph_accounts") and counts[tname] > 0
    ]
    if non_empty_ops:
        return (
            False,
            f"Target database already contains data: {', '.join(non_empty_ops)}. "
            "Restore only runs on an empty database (or untouched defaults). / "
            "डेटाबेस पहले से खाली नहीं है — सुरक्षा के लिए रिस्टोर रोक दिया गया।",
            counts,
        )

    for cat in tables.get("ph_categories") or []:
        pair = (str(cat.get("name") or ""), str(cat.get("direction_type") or ""))
        if not bool(cat.get("is_active", True)) or pair not in SEEDED_DEFAULT_CATEGORIES:
            return (
                False,
                f"Target database already has custom or modified category '{pair[0]}'. Restore refused.",
                counts,
            )

    for acc in tables.get("ph_accounts") or []:
        pair = (str(acc.get("name") or ""), str(acc.get("account_type") or ""))
        ob = _parse_decimal_val(acc.get("opening_balance")) or Decimal("0.00")
        if (
            not bool(acc.get("is_active", True))
            or ob != Decimal("0.00")
            or acc.get("opening_date") not in (None, "")
            or pair not in SEEDED_DEFAULT_WALLETS
        ):
            return (
                False,
                f"Target database already has custom or modified wallet '{pair[0]}'. Restore refused.",
                counts,
            )

    return (
        True,
        "Target database is empty (only untouched defaults or 0 rows). Safe to restore. / डेटाबेस खाली है, रिस्टोर किया जा सकता है।",
        counts,
    )


def restore_backup_json(
    payload: dict[str, Any],
    raw_bytes_len: int | None = None,
) -> dict[str, Any]:
    """Execute atomic all-or-nothing Step 9 restore via ph_restore_backup RPC."""
    if not is_restore_enabled():
        raise RestoreError(
            "Restore is disabled by default. Set ENABLE_RESTORE = \"true\" in st.secrets "
            "(or environment variable ENABLE_RESTORE=true) when needed, and turn it off afterwards. / "
            "रिस्टोर डिफ़ॉल्ट रूप से बंद है।"
        )

    if raw_bytes_len is not None and raw_bytes_len > RESTORE_MAX_BYTES:
        raise RestoreError(
            f"Backup file ({raw_bytes_len / (1024 * 1024):.2f} MB) exceeds safe limit of "
            f"{RESTORE_MAX_BYTES / (1024 * 1024):.1f} MB."
        )

    tables = (payload or {}).get("tables")
    if not isinstance(tables, dict):
        raise RestoreError("Invalid restore payload: missing 'tables'.")

    total_rows = sum(len(tables.get(t) or []) for t in BACKUP_TABLE_ORDER)
    if total_rows > RESTORE_MAX_TOTAL_ROWS:
        raise RestoreError(
            f"Backup has {total_rows} rows, exceeding safe single-restore limit of {RESTORE_MAX_TOTAL_ROWS} rows."
        )

    empty_ok, empty_msg, _ = check_restore_target_empty()
    if not empty_ok:
        raise RestoreError(empty_msg)

    clean_payload = {
        "tables": {
            tname: list(tables.get(tname) or [])
            for tname in BACKUP_TABLE_ORDER
        }
    }
    resp = (
        get_supabase()
        .rpc(
            "ph_restore_backup",
            {
                "p_payload": clean_payload,
                "p_enabled": True,
            },
        )
        .execute()
    )
    data = resp.data
    if isinstance(data, list):
        return data[0] if data else {}
    return data if isinstance(data, dict) else {}


def verify_restored_database(
    validation_result: dict[str, Any],
    live_tables: dict[str, list[dict[str, Any]]] | None = None,
) -> dict[str, Any]:
    """Compare live restored DB against backup snapshot & manifest (rows, balances, In/Out, Nikasi, Day Close)."""
    expected_snap = validation_result.get("snapshot") or {}
    manifest = validation_result.get("manifest")
    actual_tables = live_tables if live_tables is not None else fetch_all_tables_for_backup()
    actual_snap = compute_backup_snapshot(actual_tables)

    checks: list[dict[str, str]] = []

    def _rec(label: str, exp_val: str, act_val: str) -> None:
        checks.append(
            {
                "check": label,
                "expected": exp_val,
                "actual": act_val,
                "status": "PASS" if exp_val == act_val else "FAIL",
            }
        )

    # 1. Row counts per table (against manifest when present, plus backup rows)
    exp_counts = (manifest or {}).get("row_counts") or expected_snap.get("row_counts") or {}
    for tname in BACKUP_TABLE_ORDER:
        _rec(
            f"Rows: {tname}",
            str(exp_counts.get(tname, 0)),
            str(actual_snap["row_counts"].get(tname, 0)),
        )

    # 2. Total In & Total Out
    exp_in = str((manifest or {}).get("total_in") or expected_snap.get("total_in") or "0.00")
    exp_out = str((manifest or {}).get("total_out") or expected_snap.get("total_out") or "0.00")
    _rec("Total In (ph_transactions)", exp_in, actual_snap["total_in"])
    _rec("Total Out (ph_transactions)", exp_out, actual_snap["total_out"])

    # 3. Every wallet balance & original ID match
    exp_wallets = {
        w["id"]: w
        for w in ((manifest or {}).get("wallet_balances") or expected_snap.get("wallet_balances") or [])
    }
    act_wallets = {w["id"]: w for w in actual_snap["wallet_balances"]}
    if set(exp_wallets.keys()) != set(act_wallets.keys()):
        _rec(
            "Wallet IDs Present",
            str(len(exp_wallets)),
            str(len(act_wallets)),
        )
    for wid, ew in exp_wallets.items():
        aw = act_wallets.get(wid) or {}
        _rec(
            f"Wallet Balance: {ew.get('name', wid)}",
            f"{ew.get('balance')}",
            f"{aw.get('balance', 'MISSING')}",
        )

    # 4. Counter Nikasi statuses
    exp_nikasi = expected_snap.get("nikasi_statuses") or {}
    act_nikasi = actual_snap.get("nikasi_statuses") or {}
    if exp_nikasi or act_nikasi:
        exp_n_str = ", ".join(
            f"{k[:8]}:{v['status']}({v['pending_amount']})"
            for k, v in sorted(exp_nikasi.items())
        )
        act_n_str = ", ".join(
            f"{k[:8]}:{v['status']}({v['pending_amount']})"
            for k, v in sorted(act_nikasi.items())
        )
        _rec(
            f"Counter Nikasi Statuses ({len(exp_nikasi)} entries)",
            exp_n_str or "0 entries",
            act_n_str or "0 entries",
        )
    else:
        _rec("Counter Nikasi Statuses", "0 entries", "0 entries")

    # 5. Closed dates
    exp_closed = ", ".join(expected_snap.get("closed_dates") or []) or "None"
    act_closed = ", ".join(actual_snap.get("closed_dates") or []) or "None"
    _rec("Closed Dates (Day Close)", exp_closed, act_closed)

    all_ok = all(c["status"] == "PASS" for c in checks)
    return {
        "ok": all_ok,
        "checks": checks,
        "actual_snapshot": actual_snap,
    }
