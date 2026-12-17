"""Backup / बैकअप — download a full multi-sheet Excel backup of all tables."""

from __future__ import annotations

import json

import pandas as pd
import streamlit as st

import db
import ui

_TABLE_COLUMNS: dict[str, list[str]] = {
    "ph_transactions": [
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
    ],
    "ph_categories": [
        "id",
        "name",
        "direction_type",
        "is_active",
        "created_at",
    ],
    "ph_people": [
        "id",
        "name",
        "mobile",
        "person_type",
        "is_active",
        "created_at",
    ],
    "ph_opening_balances": [
        "id",
        "person_id",
        "kind",
        "amount",
        "as_of",
        "remarks",
        "created_at",
    ],
    "ph_accounts": [
        "id",
        "name",
        "account_type",
        "opening_balance",
        "opening_date",
        "is_active",
        "created_at",
    ],
    "ph_transfers": [
        "id",
        "transfer_date",
        "from_account_id",
        "to_account_id",
        "amount",
        "remarks",
        "created_at",
    ],
    "ph_import_batches": [
        "id",
        "created_at",
        "file_name",
        "rows_total",
        "rows_imported",
        "rows_skipped",
        "status",
        "undone_at",
    ],
    "ph_nikasi_settlements": [
        "id",
        "nikasi_txn_id",
        "settle_date",
        "settle_type",
        "amount",
        "wallet_id",
        "return_txn_id",
        "remarks",
        "created_at",
    ],
    "ph_day_closes": [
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
    ],
    "ph_day_close_log": [
        "id",
        "close_date",
        "action",
        "reason",
        "expected_cash",
        "actual_cash",
        "difference",
        "created_at",
    ],
}


def main() -> None:
    if not ui.require_auth():
        st.stop()
    ui.render_page_header(
        title="Backup / बैकअप",
        subtitle="Download complete Excel or JSON backup of all tables | पूरा बैकअप डाउनलोड करें",
        icon="💾",
        group="import_backup",
    )

    st.warning(
        "**Important Weekly Backup Reminder / जरूरी सलाह:**\n\n"
        "Please download this Excel backup **every week** and save it safely on your "
        "computer, Google Drive, or pen drive. The free Supabase plan does **not** "
        "include automatic backups.\n\n"
        "कृपया **हर हफ्ते** यह एक्सेल बैकअप डाउनलोड करके सुरक्षित जगह सेव करें। "
        "फ्री Supabase प्लान में ऑटोमैटिक बैकअप नहीं मिलता।"
    )

    try:
        raw_tables = db.fetch_all_tables_for_backup()
    except Exception as exc:
        ui.show_friendly_error(exc, "Could not prepare backup data")
        return

    sheets: dict[str, pd.DataFrame] = {}
    counts: dict[str, int] = {}
    for table_name, cols in _TABLE_COLUMNS.items():
        rows = raw_tables.get(table_name, [])
        counts[table_name] = len(rows)
        df = pd.DataFrame(rows) if rows else pd.DataFrame(columns=cols)
        # Keep consistent column ordering when rows exist
        ordered_cols = [c for c in cols if c in df.columns] + [
            c for c in df.columns if c not in cols
        ]
        sheets[table_name] = df[ordered_cols]

    c1, c2, c3 = st.columns(3)
    c1.metric("Transactions", counts["ph_transactions"])
    c2.metric("Categories", counts["ph_categories"])
    c3.metric("People", counts["ph_people"])

    c4, c5, c6, c7 = st.columns(4)
    c4.metric("Opening Balances", counts["ph_opening_balances"])
    c5.metric("Wallets", counts["ph_accounts"])
    c6.metric("Transfers", counts["ph_transfers"])
    c7.metric("Import Batches", counts["ph_import_batches"])

    c8, c9, c10 = st.columns(3)
    c8.metric("Nikasi Settlements", counts["ph_nikasi_settlements"])
    c9.metric("Day Closes", counts["ph_day_closes"])
    c10.metric("Day Close Log", counts["ph_day_close_log"])

    excel_bytes = ui.build_excel_bytes(sheets)
    today_str = db.get_ist_today().isoformat()
    excel_filename = f"paisa_hisaab_backup_{today_str}.xlsx"
    json_filename = f"paisa_hisaab_backup_{today_str}.json"

    json_payload = {
        "exported_at_ist_date": today_str,
        "tables": {
            table_name: raw_tables.get(table_name, [])
            for table_name in _TABLE_COLUMNS
        },
    }
    json_bytes = json.dumps(
        json_payload, indent=2, ensure_ascii=False, default=str
    ).encode("utf-8")

    st.write("")
    b_col1, b_col2 = st.columns(2)
    with b_col1:
        st.download_button(
            label="Download Full Excel Backup / पूरा एक्सेल बैकअप डाउनलोड करें",
            data=excel_bytes,
            file_name=excel_filename,
            mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
            type="primary",
            width="stretch",
        )
    with b_col2:
        st.download_button(
            label="Download Full JSON Backup / JSON बैकअप डाउनलोड करें",
            data=json_bytes,
            file_name=json_filename,
            mime="application/json",
            type="secondary",
            width="stretch",
        )
    st.caption(
        f"Excel: `{excel_filename}` (10 sheets) | JSON: `{json_filename}` (all 10 tables)"
    )


main()
