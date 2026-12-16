"""Database and configuration helper for Paisa Hisaab (Supabase / Postgres)."""

from __future__ import annotations

import os
from datetime import date, datetime
from decimal import Decimal, InvalidOperation
from typing import Any
from urllib.parse import urlsplit
from zoneinfo import ZoneInfo

import streamlit as st
from supabase import Client, create_client

IST_TZ = ZoneInfo("Asia/Kolkata")

PERSON_TYPES: tuple[str, ...] = ("Staff", "Family", "Party", "Friend", "Other")
PAYMENT_MODES: tuple[str, ...] = ("Cash", "UPI", "Bank", "Other")
DIRECTION_TYPES: tuple[str, ...] = ("In", "Out", "Both")
DIRECTIONS: tuple[str, ...] = ("In", "Out")
OPENING_KINDS: tuple[str, ...] = ("Lena", "Dena")

CAT_ADVANCE_DIYA = "Advance Diya / एडवांस दिया"
CAT_ADVANCE_WAPAS = "Advance Wapas / एडवांस वापस"
CAT_UDHAAR_DIYA = "Udhaar Diya / उधार दिया"
CAT_UDHAAR_WAPAS = "Udhaar Wapas Mila / उधार वापस मिला"
CAT_UDHAAR_LIYA = "Udhaar Liya / उधार लिया"
CAT_UDHAAR_CHUKAYA = "Udhaar Chukaya / उधार चुकाया"
CAT_COUNTER_NIKASI = "Counter Nikasi / काउंटर निकासी"
CAT_PURANA_HISAAB = "Purana Hisaab / पुराना हिसाब"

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
    payment_mode: str,
    person_id: str | None = None,
) -> tuple[str, Decimal, str]:
    """Validate common transaction fields and return normalized values."""
    if not isinstance(txn_date, date):
        raise ValueError("Valid date is required / सही तारीख चुनें।")
    if direction not in DIRECTIONS:
        raise ValueError("Direction must be In or Out / प्रकार In या Out चुनें।")
    dec_amount = _to_decimal_amount(amount)
    if not category_id:
        raise ValueError("Category is required / कृपया श्रेणी चुनें।")
    if payment_mode not in PAYMENT_MODES:
        raise ValueError(f"Invalid payment mode: {payment_mode}")

    categories = {c["id"]: c["name"] for c in fetch_categories(active_only=False)}
    cat_name = categories.get(category_id, "")
    if category_requires_person(cat_name) and not (person_id or "").strip():
        raise ValueError(
            f"Person is required for '{cat_name}'. / '{cat_name}' के लिए व्यक्ति चुनना जरूरी है।"
        )

    return txn_date.isoformat(), dec_amount, payment_mode


def insert_transaction(
    txn_date: date,
    direction: str,
    amount: Any,
    category_id: str,
    person_id: str | None = None,
    payment_mode: str = "Cash",
    purpose: str | None = None,
    remarks: str | None = None,
) -> dict[str, Any]:
    """Insert a new In/Out money transaction."""
    iso_date, dec_amount, clean_mode = _validate_txn_fields(
        txn_date=txn_date,
        direction=direction,
        amount=amount,
        category_id=category_id,
        payment_mode=payment_mode,
        person_id=person_id,
    )
    payload = {
        "txn_date": iso_date,
        "direction": direction,
        "amount": float(dec_amount),
        "category_id": category_id,
        "person_id": person_id or None,
        "payment_mode": clean_mode,
        "purpose": (purpose or "").strip() or None,
        "remarks": (remarks or "").strip() or None,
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
    payment_mode: str = "Cash",
    purpose: str | None = None,
    remarks: str | None = None,
) -> dict[str, Any]:
    """Update an existing transaction."""
    iso_date, dec_amount, clean_mode = _validate_txn_fields(
        txn_date=txn_date,
        direction=direction,
        amount=amount,
        category_id=category_id,
        payment_mode=payment_mode,
        person_id=person_id,
    )
    payload = {
        "txn_date": iso_date,
        "direction": direction,
        "amount": float(dec_amount),
        "category_id": category_id,
        "person_id": person_id or None,
        "payment_mode": clean_mode,
        "purpose": (purpose or "").strip() or None,
        "remarks": (remarks or "").strip() or None,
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
    """Permanently delete a transaction by id."""
    get_supabase().table("ph_transactions").delete().eq("id", txn_id).execute()


def _attach_lookup_names(rows: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Attach readable category_name and person_name to transaction rows."""
    if not rows:
        return []
    categories = {c["id"]: c["name"] for c in fetch_categories(active_only=False)}
    people = {p["id"]: p["name"] for p in fetch_people(active_only=False)}

    enriched: list[dict[str, Any]] = []
    for row in rows:
        item = dict(row)
        item["category_name"] = categories.get(row.get("category_id"), "Unknown")
        pid = row.get("person_id")
        item["person_name"] = people.get(pid, "") if pid else ""
        enriched.append(item)
    return enriched


def fetch_transactions(
    start_date: date | None = None,
    end_date: date | None = None,
    direction: str | None = None,
    category_id: str | None = None,
    person_id: str | None = None,
    only_without_person: bool = False,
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
