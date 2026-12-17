"""Excel / CSV import helpers: template builder, parsing, validation, preview, and atomic import."""

from __future__ import annotations

import io
from datetime import date, datetime, timedelta
from decimal import Decimal
from typing import Any

import openpyxl
from openpyxl.worksheet.datavalidation import DataValidation
import pandas as pd

import db
import ui

MAX_IMPORT_ROWS = 2000

TEMPLATE_COLUMNS: tuple[str, ...] = (
    "Date",
    "In/Out",
    "Amount",
    "Category",
    "Person",
    "Wallet",
    "Purpose",
    "Remarks",
)

_HEADER_ALIASES: dict[str, str] = {
    "date": "Date",
    "txn_date": "Date",
    "in/out": "In/Out",
    "in / out": "In/Out",
    "direction": "In/Out",
    "type": "In/Out",
    "amount": "Amount",
    "amount_inr": "Amount",
    "category": "Category",
    "person": "Person",
    "wallet": "Wallet",
    "account": "Wallet",
    "payment_mode": "Wallet",
    "purpose": "Purpose",
    "reason": "Purpose",
    "remarks": "Remarks",
    "notes": "Remarks",
}


def normalize_name(value: Any) -> str:
    """Trim surrounding spaces and collapse multiple internal spaces."""
    if value is None:
        return ""
    try:
        if pd.isna(value):
            return ""
    except (TypeError, ValueError):
        pass
    return " ".join(str(value).strip().split())


def lookup_key(value: Any) -> str:
    """Case-insensitive normalized lookup key."""
    return normalize_name(value).casefold()


def parse_import_date(value: Any, today_ist: date | None = None) -> date:
    """Parse Excel date or dd-mm-yyyy / dd/mm/yyyy / yyyy-mm-dd text; reject future dates."""
    if value is None:
        raise ValueError("Date is missing / तारीख खाली है।")
    try:
        if pd.isna(value):
            raise ValueError("Date is missing / तारीख खाली है।")
    except (TypeError, ValueError):
        pass

    parsed: date | None = None
    if isinstance(value, pd.Timestamp):
        parsed = value.date()
    elif isinstance(value, datetime):
        parsed = value.date()
    elif isinstance(value, date):
        parsed = value
    elif isinstance(value, (int, float)) and not isinstance(value, bool):
        if 1 <= float(value) <= 100000:
            parsed = date(1899, 12, 30) + timedelta(days=int(float(value)))
        else:
            raise ValueError("Invalid Excel date number / तारीख सही नहीं है।")
    else:
        raw = normalize_name(value)
        if not raw:
            raise ValueError("Date is missing / तारीख खाली है।")
        for fmt in ("%d-%m-%Y", "%d/%m/%Y", "%Y-%m-%d", "%Y/%m/%d"):
            try:
                parsed = datetime.strptime(raw, fmt).date()
                break
            except ValueError:
                continue

    if parsed is None:
        raise ValueError(
            "Invalid date format (use dd-mm-yyyy, dd/mm/yyyy, or yyyy-mm-dd) / "
            "तारीख का फॉर्मेट गलत है।"
        )

    cutoff_today = today_ist or db.get_ist_today()
    if parsed > cutoff_today:
        raise ValueError(
            f"Date {parsed.strftime('%d-%m-%Y')} is in the future / भविष्य की तारीख मान्य नहीं है।"
        )
    return parsed


def parse_import_direction(value: Any) -> str:
    """Parse In / Out / आया / गया (case-insensitive)."""
    key = lookup_key(value)
    if key in ("in", "आया"):
        return "In"
    if key in ("out", "गया"):
        return "Out"
    raise ValueError(
        "In/Out must be 'In', 'Out', 'आया', or 'गया' / प्रकार सही नहीं है।"
    )


def parse_import_amount(value: Any) -> Decimal:
    """Parse positive numeric amount (also accepting commas / Rs prefix)."""
    if value is None:
        raise ValueError("Amount is missing / रकम खाली है।")
    try:
        if pd.isna(value):
            raise ValueError("Amount is missing / रकम खाली है।")
    except (TypeError, ValueError):
        pass

    cleaned = value
    if isinstance(value, str):
        cleaned = (
            value.replace("Rs", "")
            .replace("rs", "")
            .replace("₹", "")
            .replace(",", "")
            .strip()
        )
    return db._to_decimal_amount(cleaned)


def build_import_template_bytes(
    categories: list[dict[str, Any]],
    accounts: list[dict[str, Any]],
    people: list[dict[str, Any]] | None = None,
) -> bytes:
    """Create Excel template with 'Entries' (dropdowns + 2 samples), 'Instructions', and hidden '_Lists'."""
    today_str = db.get_ist_today().strftime("%d-%m-%Y")
    default_cash = next(
        (a["name"] for a in accounts if a.get("account_type") == "Cash"),
        "Cash / नकद",
    )
    entries_df = pd.DataFrame(
        [
            {
                "Date": today_str,
                "In/Out": "In",
                "Amount": 5000,
                "Category": "Business / व्यापार",
                "Person": "",
                "Wallet": default_cash,
                "Purpose": "Shop sale (Sample row - delete or replace)",
                "Remarks": "",
            },
            {
                "Date": today_str,
                "In/Out": "Out",
                "Amount": 500,
                "Category": "Ghar Kharch / घर खर्च",
                "Person": "",
                "Wallet": default_cash,
                "Purpose": "Groceries (Sample row - delete or replace)",
                "Remarks": "",
            },
        ],
        columns=list(TEMPLATE_COLUMNS),
    )

    inst_rows: list[dict[str, str]] = [
        {"Section / भाग": "Dropdowns / ड्रॉपडाउन", "Details / जानकारी": "Click any cell in Date, In/Out, Category, Person, or Wallet on the 'Entries' sheet to pick from the dropdown list."},
        {"Section / भाग": "Date Formats / तारीख", "Details / जानकारी": "Pick from the Date dropdown (last 90 days) or type dd-mm-yyyy / dd/mm/yyyy / yyyy-mm-dd. Tip: Leave Date blank on consecutive rows of the same date if 'Fill blank dates from above row' is ticked!"},
        {"Section / भाग": "In / Out", "Details / जानकारी": "In, Out, आया, or गया (case-insensitive)."},
        {"Section / भाग": "Max Rows / अधिकतम एंट्री", "Details / जानकारी": f"Maximum {MAX_IMPORT_ROWS} rows per file (.xlsx or .csv)."},
        {"Section / भाग": "Person Required / व्यक्ति जरूरी", "Details / जानकारी": "Required for all Advance, Udhaar, and Counter Nikasi entries."},
        {"Section / भाग": "Default Wallet / डिफ़ॉल्ट वॉलेट", "Details / जानकारी": f"If Wallet column is blank, '{default_cash}' is used automatically."},
        {"Section / भाग": "Opening Balances / पुराना उधार", "Details / जानकारी": "This import does NOT touch ph_opening_balances (old udhaar dues)."},
        {"Section / भाग": "---", "Details / जानकारी": "--- Allowed Categories (Live from DB) ---"},
    ]
    for c in categories:
        req = " (Person required)" if db.category_requires_person(c["name"]) else ""
        inst_rows.append(
            {
                "Section / भाग": f"Category ({c.get('direction_type', 'Both')})",
                "Details / जानकारी": f"{c['name']}{req}",
            }
        )
    inst_rows.append({"Section / भाग": "---", "Details / जानकारी": "--- Allowed Wallets (Live from DB) ---"})
    for a in accounts:
        inst_rows.append(
            {
                "Section / भाग": f"Wallet ({a.get('account_type', 'Other')})",
                "Details / जानकारी": a["name"],
            }
        )

    instructions_df = pd.DataFrame(inst_rows)
    base_bytes = ui.build_excel_bytes({"Entries": entries_df, "Instructions": instructions_df})

    wb = openpyxl.load_workbook(io.BytesIO(base_bytes))
    ws_entries = wb["Entries"]
    ws_lists = wb.create_sheet("_Lists")
    ws_lists.sheet_state = "hidden"

    directions = ["In", "Out", "आया", "गया"]
    cat_names = [c["name"] for c in categories if c.get("name")]
    wallet_names = [a["name"] for a in accounts if a.get("name")]
    people_names = [
        p["name"]
        for p in (people or [])
        if p.get("name") and p.get("is_active", True)
    ]

    ws_lists.cell(row=1, column=1, value="Directions")
    for idx, val in enumerate(directions, start=2):
        ws_lists.cell(row=idx, column=1, value=val)

    ws_lists.cell(row=1, column=2, value="Categories")
    for idx, val in enumerate(cat_names, start=2):
        ws_lists.cell(row=idx, column=2, value=val)

    ws_lists.cell(row=1, column=3, value="Wallets")
    for idx, val in enumerate(wallet_names, start=2):
        ws_lists.cell(row=idx, column=3, value=val)

    today_ist = db.get_ist_today()
    recent_dates = [
        (today_ist - timedelta(days=offset)).strftime("%d-%m-%Y")
        for offset in range(90)
    ]

    ws_lists.cell(row=1, column=4, value="People")
    for idx, val in enumerate(people_names, start=2):
        ws_lists.cell(row=idx, column=4, value=val)

    ws_lists.cell(row=1, column=5, value="Dates")
    for idx, val in enumerate(recent_dates, start=2):
        ws_lists.cell(row=idx, column=5, value=val)

    max_row = MAX_IMPORT_ROWS + 1

    dv_date = DataValidation(
        type="list",
        formula1=f"='_Lists'!$E$2:$E${1 + len(recent_dates)}",
        allow_blank=True,
        errorStyle="information",
        promptTitle="Select or Type Date",
        prompt="Pick a recent date (last 90 days) or type dd-mm-yyyy.",
    )
    ws_entries.add_data_validation(dv_date)
    dv_date.add(f"A2:A{max_row}")

    dv_dir = DataValidation(
        type="list",
        formula1=f"='_Lists'!$A$2:$A${1 + len(directions)}",
        allow_blank=False,
        errorStyle="stop",
        errorTitle="Invalid In/Out",
        error="Please select In, Out, आया, or गया from the dropdown.",
    )
    ws_entries.add_data_validation(dv_dir)
    dv_dir.add(f"B2:B{max_row}")

    if cat_names:
        dv_cat = DataValidation(
            type="list",
            formula1=f"='_Lists'!$B$2:$B${1 + len(cat_names)}",
            allow_blank=False,
            errorStyle="stop",
            errorTitle="Invalid Category",
            error="Please choose a Category from the dropdown list.",
        )
        ws_entries.add_data_validation(dv_cat)
        dv_cat.add(f"D2:D{max_row}")

    if people_names:
        dv_person = DataValidation(
            type="list",
            formula1=f"='_Lists'!$D$2:$D${1 + len(people_names)}",
            allow_blank=True,
            errorStyle="information",
            promptTitle="Person (Optional / Required for Advance/Udhaar)",
            prompt="Pick an existing person or type a new name.",
        )
        ws_entries.add_data_validation(dv_person)
        dv_person.add(f"E2:E{max_row}")

    if wallet_names:
        dv_wallet = DataValidation(
            type="list",
            formula1=f"='_Lists'!$C$2:$C${1 + len(wallet_names)}",
            allow_blank=True,
            errorStyle="stop",
            errorTitle="Invalid Wallet",
            error="Please choose a Wallet from the dropdown list.",
        )
        ws_entries.add_data_validation(dv_wallet)
        dv_wallet.add(f"F2:F{max_row}")

    col_widths = {"A": 14, "B": 12, "C": 14, "D": 34, "E": 24, "F": 20, "G": 34, "H": 26}
    for col_letter, width in col_widths.items():
        ws_entries.column_dimensions[col_letter].width = width

    out = io.BytesIO()
    wb.save(out)
    out.seek(0)
    return out.getvalue()


def load_uploaded_dataframe(file_name: str, file_bytes: bytes) -> pd.DataFrame:
    """Load an uploaded .xlsx or .csv file into a normalized DataFrame."""
    lower = (file_name or "").lower()
    if lower.endswith(".xlsx"):
        xls = pd.ExcelFile(io.BytesIO(file_bytes), engine="openpyxl")
        sheet_to_read: str | int = "Entries" if "Entries" in xls.sheet_names else 0
        df = pd.read_excel(xls, sheet_name=sheet_to_read)
    elif lower.endswith(".csv"):
        df = None
        for encoding in ("utf-8-sig", "utf-8", "cp1252"):
            try:
                df = pd.read_csv(io.BytesIO(file_bytes), encoding=encoding)
                break
            except UnicodeDecodeError:
                continue
        if df is None:
            raise ValueError("Could not decode CSV file. Please save as UTF-8 CSV or Excel (.xlsx).")
    else:
        raise ValueError("Only .xlsx and .csv files are supported. / केवल .xlsx या .csv फ़ाइल अपलोड करें।")

    df = df.dropna(how="all").reset_index(drop=True)
    if df.empty:
        raise ValueError("Uploaded file has no rows. / अपलोड की गई फ़ाइल खाली है।")
    if len(df) > MAX_IMPORT_ROWS:
        raise ValueError(
            f"File has {len(df)} rows, which exceeds the limit of {MAX_IMPORT_ROWS} rows per file. / "
            f"फ़ाइल में {len(df)} एंट्री हैं; एक बार में अधिकतम {MAX_IMPORT_ROWS} एंट्री ही इम्पोर्ट हो सकती हैं।"
        )

    renamed: dict[Any, str] = {}
    for col in df.columns:
        key = lookup_key(col)
        renamed[col] = _HEADER_ALIASES.get(key, normalize_name(col))
    df = df.rename(columns=renamed)

    required_cols = {"Date", "In/Out", "Amount", "Category"}
    missing_cols = [c for c in ("Date", "In/Out", "Amount", "Category") if c not in df.columns]
    if missing_cols:
        raise ValueError(
            f"Missing required column(s): {', '.join(missing_cols)}. "
            f"Please use the provided Import Template. / जरूरी कॉलम गायब हैं: {', '.join(missing_cols)}"
        )

    for col in TEMPLATE_COLUMNS:
        if col not in df.columns:
            df[col] = ""

    return df[list(TEMPLATE_COLUMNS)]


def _raw_cell_text(value: Any, is_date: bool = False) -> str:
    """Format a raw cell cleanly for error-row Excel export."""
    if value is None:
        return ""
    try:
        if pd.isna(value):
            return ""
    except (TypeError, ValueError):
        pass
    if is_date and isinstance(value, (pd.Timestamp, datetime, date)):
        return value.strftime("%d-%m-%Y")
    return str(value)


def _make_duplicate_key(
    txn_date: date,
    direction: str,
    amount: Decimal,
    person_id: str | None,
    purpose: str | None,
) -> tuple[str, str, Decimal, str, str]:
    """Canonical duplicate signature: (date, direction, amount, person_id, purpose)."""
    return (
        txn_date.isoformat(),
        direction,
        amount.quantize(Decimal("0.01")),
        person_id or "",
        lookup_key(purpose),
    )


def analyze_import_rows(
    df: pd.DataFrame,
    categories: list[dict[str, Any]],
    people: list[dict[str, Any]],
    accounts: list[dict[str, Any]],
    existing_transactions: list[dict[str, Any]],
    auto_create_people: bool = False,
    fill_blank_dates: bool = False,
    today_ist: date | None = None,
    closed_dates: set[date] | None = None,
) -> dict[str, Any]:
    """Validate every row, detect duplicates, closed days & opening-date warnings without saving."""
    cat_by_key = {lookup_key(c["name"]): c for c in categories}
    people_by_key = {lookup_key(p["name"]): p for p in people}
    acc_by_key = {lookup_key(a["name"]): a for a in accounts}
    default_cash_id = db.get_default_cash_account_id(accounts)
    acc_by_id = {a["id"]: a for a in accounts}
    closed_set = closed_dates or set()

    existing_dupes = set()
    for tx in existing_transactions:
        tx_d = db._parse_optional_date(tx.get("txn_date"))
        if tx_d is None:
            continue
        amt = Decimal(str(tx["amount"])).quantize(Decimal("0.01"))
        existing_dupes.add(
            _make_duplicate_key(
                txn_date=tx_d,
                direction=tx.get("direction", ""),
                amount=amt,
                person_id=tx.get("person_id"),
                purpose=tx.get("purpose"),
            )
        )

    parsed_rows: list[dict[str, Any]] = []
    new_people_map: dict[str, str] = {}
    ok_count = 0
    error_count = 0
    duplicate_count = 0
    before_opening_count = 0
    closed_day_dates_hit: set[date] = set()
    last_valid_date: date | None = None

    for idx, raw in df.iterrows():
        row_num = int(idx) + 2  # Excel row number assuming row 1 header
        errors: list[str] = []

        raw_date = raw.get("Date")
        raw_dir = raw.get("In/Out")
        raw_amt = raw.get("Amount")
        raw_cat = raw.get("Category")
        raw_person = raw.get("Person")
        raw_wallet = raw.get("Wallet")
        purpose_clean = normalize_name(raw.get("Purpose")) or None
        remarks_clean = normalize_name(raw.get("Remarks")) or None

        parsed_date: date | None = None
        date_carried_forward = False
        if fill_blank_dates and not _raw_cell_text(raw_date, is_date=True) and last_valid_date is not None:
            parsed_date = last_valid_date
            date_carried_forward = True
        else:
            try:
                parsed_date = parse_import_date(raw_date, today_ist=today_ist)
                last_valid_date = parsed_date
            except ValueError as exc:
                errors.append(str(exc))

        if parsed_date is not None and parsed_date in closed_set:
            closed_day_dates_hit.add(parsed_date)
            errors.append(
                f"Date {parsed_date.strftime('%d-%m-%Y')}: "
                "Day is closed, reopen it on the Day Close page / "
                "इस तारीख का हिसाब बंद (Closed) है।"
            )

        parsed_dir: str | None = None
        try:
            parsed_dir = parse_import_direction(raw_dir)
        except ValueError as exc:
            errors.append(str(exc))

        parsed_amt: Decimal | None = None
        try:
            parsed_amt = parse_import_amount(raw_amt)
        except ValueError as exc:
            errors.append(str(exc))

        # Category matching
        cat_name_in = normalize_name(raw_cat)
        cat_obj = cat_by_key.get(lookup_key(cat_name_in)) if cat_name_in else None
        if not cat_name_in:
            errors.append("Category is missing / श्रेणी खाली है।")
        elif cat_obj is None:
            errors.append(f"Category '{cat_name_in}' not found / श्रेणी '{cat_name_in}' नहीं मिली।")
        elif not cat_obj.get("is_active", True):
            errors.append(f"Category '{cat_obj['name']}' is inactive / यह श्रेणी निष्क्रिय है।")
        elif parsed_dir is not None:
            allowed_dir = cat_obj.get("direction_type", "Both")
            if allowed_dir not in ("Both", parsed_dir):
                errors.append(
                    f"Category '{cat_obj['name']}' only allows '{allowed_dir}', not '{parsed_dir}'."
                )

        # Wallet matching (default Cash when blank)
        wallet_name_in = normalize_name(raw_wallet)
        acc_obj: dict[str, Any] | None = None
        if not wallet_name_in:
            acc_obj = acc_by_id.get(default_cash_id) if default_cash_id else None
            if acc_obj is None:
                errors.append("Default Cash wallet not found / डिफ़ॉल्ट Cash वॉलेट नहीं मिला।")
        else:
            acc_obj = acc_by_key.get(lookup_key(wallet_name_in))
            if acc_obj is None:
                errors.append(f"Wallet '{wallet_name_in}' not found / वॉलेट '{wallet_name_in}' नहीं मिला।")
            elif not acc_obj.get("is_active", True):
                errors.append(f"Wallet '{acc_obj['name']}' is inactive / यह वॉलेट निष्क्रिय है।")

        # Person matching & required check
        person_name_in = normalize_name(raw_person)
        person_obj = people_by_key.get(lookup_key(person_name_in)) if person_name_in else None
        person_will_be_created = False

        if not person_name_in:
            if cat_obj and db.category_requires_person(cat_obj["name"]):
                errors.append(
                    f"Person is required for '{cat_obj['name']}' / "
                    f"'{cat_obj['name']}' के लिए व्यक्ति जरूरी है।"
                )
        else:
            if person_obj is None:
                if auto_create_people:
                    person_will_be_created = True
                    p_key = lookup_key(person_name_in)
                    if p_key not in new_people_map:
                        new_people_map[p_key] = person_name_in
                else:
                    errors.append(
                        f"Person '{person_name_in}' not found (tick 'Create missing people' or add first) / "
                        f"व्यक्ति '{person_name_in}' नहीं मिला।"
                    )
            elif not person_obj.get("is_active", True):
                errors.append(
                    f"Person '{person_obj['name']}' is inactive / व्यक्ति निष्क्रिय है।"
                )

        # Wallet opening_date cut-off check
        before_opening = False
        if acc_obj is not None and parsed_date is not None:
            op_date = db._parse_optional_date(acc_obj.get("opening_date"))
            if op_date is not None and parsed_date < op_date:
                before_opening = True

        # Status determination
        status = "OK"
        reason = ""
        if errors:
            status = "ERROR"
            reason = " | ".join(errors)
            error_count += 1
        else:
            assert parsed_date is not None and parsed_dir is not None and parsed_amt is not None
            dupe_key = _make_duplicate_key(
                txn_date=parsed_date,
                direction=parsed_dir,
                amount=parsed_amt,
                person_id=person_obj["id"] if person_obj else "__NEW__" if person_will_be_created else None,
                purpose=purpose_clean,
            )
            if not person_will_be_created and dupe_key in existing_dupes:
                status = "POSSIBLE DUPLICATE"
                reason = "Matching entry already exists in database / ऐसी एंट्री पहले से मौजूद है।"
                duplicate_count += 1
            else:
                ok_count += 1
                if person_will_be_created:
                    reason = f"New person '{new_people_map[lookup_key(person_name_in)]}' will be created (Other)"

            if before_opening:
                before_opening_count += 1
                op_note = "Before wallet opening date (ignored in wallet balance)"
                reason = f"{reason} | {op_note}" if reason else op_note

        parsed_rows.append(
            {
                "row_num": row_num,
                "status": status,
                "reason": reason,
                "before_opening_date": before_opening,
                "raw_date": _raw_cell_text(raw_date, is_date=True),
                "raw_direction": _raw_cell_text(raw_dir),
                "raw_amount": _raw_cell_text(raw_amt),
                "raw_category": cat_name_in,
                "raw_person": person_name_in,
                "raw_wallet": wallet_name_in,
                "txn_date": parsed_date,
                "direction": parsed_dir,
                "amount": parsed_amt,
                "category_id": cat_obj["id"] if cat_obj else None,
                "category_name": cat_obj["name"] if cat_obj else cat_name_in,
                "person_id": person_obj["id"] if person_obj else None,
                "person_key": lookup_key(person_name_in) if person_will_be_created else None,
                "person_name": (
                    person_obj["name"]
                    if person_obj
                    else new_people_map.get(lookup_key(person_name_in), person_name_in)
                ),
                "person_will_be_created": person_will_be_created,
                "account_id": acc_obj["id"] if acc_obj else None,
                "account_name": acc_obj["name"] if acc_obj else wallet_name_in,
                "payment_mode": acc_obj.get("account_type", "Other") if acc_obj else "Other",
                "purpose": purpose_clean,
                "remarks": remarks_clean,
            }
        )

    return {
        "rows": parsed_rows,
        "total_count": len(parsed_rows),
        "ok_count": ok_count,
        "error_count": error_count,
        "duplicate_count": duplicate_count,
        "before_opening_count": before_opening_count,
        "closed_day_dates": sorted(closed_day_dates_hit),
        "new_people": list(new_people_map.values()),
    }


def build_error_rows_excel(analyzed_rows: list[dict[str, Any]]) -> bytes:
    """Export ERROR rows in template columns + Error_Reason so user can fix and re-upload."""
    err_df = pd.DataFrame(
        [
            {
                "Date": r["raw_date"],
                "In/Out": r["raw_direction"],
                "Amount": r["raw_amount"],
                "Category": r["raw_category"],
                "Person": r["raw_person"],
                "Wallet": r["raw_wallet"],
                "Purpose": r["purpose"] or "",
                "Remarks": r["remarks"] or "",
                "Error_Reason": r["reason"],
            }
            for r in analyzed_rows
            if r["status"] == "ERROR"
        ]
    )
    return ui.build_excel_bytes({"Errors": err_df})


def execute_import_batch(
    file_name: str,
    analysis: dict[str, Any],
    include_duplicates: bool = False,
) -> dict[str, Any]:
    """Commit all valid rows in one all-or-nothing batch (rolling back on any failure)."""
    all_rows = analysis["rows"]
    allowed_statuses = {"OK", "POSSIBLE DUPLICATE"} if include_duplicates else {"OK"}
    to_import = [r for r in all_rows if r["status"] in allowed_statuses]

    if not to_import:
        raise ValueError("No rows selected for import. / इम्पोर्ट के लिए कोई सही एंट्री नहीं है।")

    db.check_dates_not_closed([r["txn_date"] for r in to_import])

    rows_total = len(all_rows)
    rows_imported = len(to_import)
    rows_skipped = rows_total - rows_imported

    # Collect only the missing people actually needed by rows_to_import
    needed_new_people: dict[str, str] = {}
    for r in to_import:
        if r.get("person_will_be_created") and r.get("person_key"):
            needed_new_people[r["person_key"]] = r["person_name"]

    created_people_ids: list[str] = []
    created_person_id_by_key: dict[str, str] = {}
    batch_id: str | None = None

    try:
        for p_key, p_name in needed_new_people.items():
            created_p = db.create_person(name=p_name, mobile=None, person_type="Other")
            created_people_ids.append(created_p["id"])
            created_person_id_by_key[p_key] = created_p["id"]

        batch = db.create_import_batch(
            file_name=file_name,
            rows_total=rows_total,
            rows_imported=rows_imported,
            rows_skipped=rows_skipped,
        )
        batch_id = batch["id"]

        payloads: list[dict[str, Any]] = []
        for r in to_import:
            pid = r["person_id"]
            if r.get("person_will_be_created") and r.get("person_key"):
                pid = created_person_id_by_key[r["person_key"]]

            payloads.append(
                {
                    "txn_date": r["txn_date"].isoformat(),
                    "direction": r["direction"],
                    "amount": float(r["amount"]),
                    "category_id": r["category_id"],
                    "person_id": pid,
                    "account_id": r["account_id"],
                    "payment_mode": r["payment_mode"],
                    "import_batch_id": batch_id,
                    "purpose": r["purpose"],
                    "remarks": r["remarks"],
                }
            )

        db.bulk_insert_transactions(payloads)
        return {
            "batch_id": batch_id,
            "rows_imported": rows_imported,
            "rows_skipped": rows_skipped,
            "created_people_count": len(created_people_ids),
        }
    except Exception:
        # All-or-nothing rollback
        if batch_id is not None:
            try:
                db.delete_import_batch_record(batch_id)
            except Exception:
                pass
        if created_people_ids:
            try:
                db.delete_people_by_ids(created_people_ids)
            except Exception:
                pass
        raise
