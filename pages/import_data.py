"""Import / इम्पोर्ट — Excel/CSV batch import with preview, validation, and undo."""

from __future__ import annotations

from datetime import datetime
from decimal import Decimal

import pandas as pd
import streamlit as st

import db
import importer
import ui


def _apply_pending_resets() -> None:
    """Apply pending session_state resets BEFORE widgets are created."""
    if st.session_state.get("imp_flash_toast"):
        st.toast(st.session_state.pop("imp_flash_toast"), icon="✅")
    if st.session_state.get("imp_flash_summary"):
        st.session_state["imp_last_summary_msg"] = st.session_state.pop(
            "imp_flash_summary"
        )

    st.session_state.setdefault("imp_fill_blank_dates", True)
    st.session_state.setdefault("imp_auto_create_people", False)
    st.session_state.setdefault("imp_include_dupes", False)
    st.session_state.setdefault("imp_backup_confirmed", False)
    st.session_state.setdefault("imp_clear_confirm", False)

    if st.session_state.get("imp_clear_confirm"):
        st.session_state["imp_backup_confirmed"] = False
        st.session_state["imp_include_dupes"] = False
        st.session_state["imp_clear_confirm"] = False


def _format_ist_timestamp(ts_str: str | None) -> str:
    """Format ISO UTC timestamp into readable IST date-time string."""
    if not ts_str:
        return "-"
    try:
        dt = datetime.fromisoformat(str(ts_str).replace("Z", "+00:00"))
        return dt.astimezone(db.IST_TZ).strftime("%d-%m-%Y %I:%M %p")
    except ValueError:
        return str(ts_str)


def _render_import_history() -> None:
    """Display Import History batches and Undo option with confirmation."""
    st.divider()
    st.subheader("Import History / इम्पोर्ट इतिहास")

    try:
        batches = db.fetch_import_batches()
    except Exception as exc:
        ui.show_friendly_error(exc, "Could not load import history")
        return

    if not batches:
        st.info("No import batches yet. / अभी तक कोई फ़ाइल इम्पोर्ट नहीं हुई है।")
        return

    hist_df = pd.DataFrame(
        [
            {
                "Date & Time (IST) / समय": _format_ist_timestamp(b.get("created_at")),
                "File Name / फ़ाइल": b.get("file_name", ""),
                "Total Rows": b.get("rows_total", 0),
                "Imported": b.get("rows_imported", 0),
                "Skipped": b.get("rows_skipped", 0),
                "Status / स्थिति": b.get("status", "Imported"),
                "Undone At": _format_ist_timestamp(b.get("undone_at")),
            }
            for b in batches
        ]
    )
    st.dataframe(
        ui.style_dataframe(hist_df, status_col="Status / स्थिति"),
        width="stretch",
        hide_index=True,
    )

    active_batches = [b for b in batches if b.get("status") == "Imported"]
    if not active_batches:
        return

    st.write("**Undo an Import / इम्पोर्ट वापस लें**")
    batch_map = {b["id"]: b for b in active_batches}
    batch_labels = {
        b["id"]: (
            f"{_format_ist_timestamp(b.get('created_at'))} | "
            f"{b.get('file_name', '')} | Imported: {b.get('rows_imported', 0)}"
        )
        for b in active_batches
    }
    selected_batch_id = st.selectbox(
        "Select batch to undo / वापस लेने के लिए बैच चुनें",
        options=list(batch_map.keys()),
        format_func=lambda bid: batch_labels.get(bid, ""),
        key="imp_undo_select",
    )
    chosen = batch_map[selected_batch_id]

    confirm_undo = st.checkbox(
        f"Yes, delete all {chosen.get('rows_imported', 0)} row(s) of '{chosen.get('file_name', '')}' / "
        f"हाँ, इस इम्पोर्ट की सभी एंट्री हटाएँ",
        key=f"imp_undo_confirm_{selected_batch_id}",
    )
    ui.mark_next_button("delete")
    if st.button(
        "Undo this import / यह इम्पोर्ट वापस लें",
        type="secondary",
        disabled=not confirm_undo,
        width="stretch",
        key=f"imp_undo_btn_{selected_batch_id}",
    ):
        try:
            db.undo_import_batch(selected_batch_id)
            st.session_state["imp_flash_toast"] = (
                "Import undone! Rows deleted. / इम्पोर्ट वापस ले लिया गया!"
            )
            st.rerun()
        except Exception as exc:
            ui.show_friendly_error(exc, "Could not undo import")


def main() -> None:
    if not ui.require_auth():
        st.stop()
    _apply_pending_resets()

    ui.render_page_header(
        title="Import / इम्पोर्ट",
        subtitle="Bulk import entries from Excel (.xlsx) or CSV (.csv) with preview and undo",
        icon="📥",
        group="import_backup",
    )

    st.info(
        "**Note / ध्यान दें:** This import adds daily money transactions (`ph_transactions`) only. "
        "It does **not** touch `ph_opening_balances` (old udhaar dues).\n\n"
        "यह इम्पोर्ट केवल रोज़ाना की एंट्री जोड़ता है — पुराना उधार बाकी (`ph_opening_balances`) इसमें नहीं बदलता।"
    )

    if st.session_state.get("imp_last_summary_msg"):
        st.success(st.session_state.pop("imp_last_summary_msg"))

    try:
        active_categories = db.fetch_categories(active_only=True)
        all_categories = db.fetch_categories(active_only=False)
        all_people = db.fetch_people(active_only=False)
        active_accounts = db.fetch_accounts(active_only=True)
        all_accounts = db.fetch_accounts(active_only=False)
    except Exception as exc:
        ui.show_friendly_error(exc, "Could not load categories, people, or wallets")
        return

    template_bytes = importer.build_import_template_bytes(
        categories=active_categories,
        accounts=active_accounts,
        people=[p for p in all_people if p.get("is_active", True)],
    )
    st.download_button(
        label="Download Import Template (.xlsx) / इम्पोर्ट टेम्पलेट डाउनलोड करें",
        data=template_bytes,
        file_name=f"paisa_hisaab_import_template_{db.get_ist_today().isoformat()}.xlsx",
        mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        width="stretch",
    )

    st.divider()
    uploaded = st.file_uploader(
        f"Upload Excel (.xlsx) or CSV (.csv) — max {importer.MAX_IMPORT_ROWS} rows / फ़ाइल चुनें",
        type=["xlsx", "csv"],
        key="imp_uploader",
    )

    opt_col1, opt_col2, opt_col3 = st.columns(3)
    with opt_col1:
        fill_blank_dates = st.checkbox(
            "Fill blank dates from above row / खाली तारीख में ऊपर वाली तारीख लें",
            key="imp_fill_blank_dates",
        )
    with opt_col2:
        auto_create_people = st.checkbox(
            "Create missing people automatically (as type 'Other') / नए लोग अपने आप जोड़ें",
            key="imp_auto_create_people",
        )
    with opt_col3:
        include_dupes = st.checkbox(
            "Import possible duplicates anyway / संभावित डुप्लीकेट भी इम्पोर्ट करें",
            key="imp_include_dupes",
        )

    if uploaded is not None:
        try:
            df = importer.load_uploaded_dataframe(uploaded.name, uploaded.getvalue())
            existing_txns = db.fetch_transactions()
            closed_dates = db.get_closed_dates()
            analysis = importer.analyze_import_rows(
                df=df,
                categories=all_categories,
                people=all_people,
                accounts=all_accounts,
                existing_transactions=existing_txns,
                auto_create_people=auto_create_people,
                fill_blank_dates=fill_blank_dates,
                closed_dates=closed_dates,
            )
        except Exception as exc:
            ui.show_friendly_error(exc, "Could not read or validate file")
            _render_import_history()
            return

        rows = analysis["rows"]
        allowed_statuses = {"OK", "POSSIBLE DUPLICATE"} if include_dupes else {"OK"}
        will_import_rows = [r for r in rows if r["status"] in allowed_statuses]
        will_import_in = sum(
            (r["amount"] for r in will_import_rows if r["direction"] == "In"),
            Decimal("0.00"),
        )
        will_import_out = sum(
            (r["amount"] for r in will_import_rows if r["direction"] == "Out"),
            Decimal("0.00"),
        )

        st.subheader("Step 1: Preview / पूर्वावलोकन (Nothing saved yet)")
        ui.render_kpi_cards(
            [
                {"label": "Total Rows / कुल", "value": str(analysis["total_count"]), "tone": "blue"},
                {"label": "OK / सही", "value": str(analysis["ok_count"]), "tone": "in"},
                {"label": "Errors / गलती", "value": str(analysis["error_count"]), "tone": "out" if analysis["error_count"] > 0 else "teal"},
                {"label": "Possible Duplicates / डुप्लीकेट", "value": str(analysis["duplicate_count"]), "tone": "warning"},
                {"label": "Will Import / इम्पोर्ट होंगी", "value": str(len(will_import_rows)), "tone": "teal"},
                {"label": "Import Total In / कुल आया", "value": ui.format_inr(will_import_in), "tone": "in"},
                {"label": "Import Total Out / कुल गया", "value": ui.format_inr(will_import_out), "tone": "out"},
            ]
        )

        if analysis["new_people"]:
            st.info(
                "**New people to be created automatically (type 'Other') / "
                "ये नए व्यक्ति अपने आप जुड़ेंगे:**\n\n"
                + ", ".join(analysis["new_people"])
            )

        if analysis.get("closed_day_dates"):
            ui.show_closed_day_error(
                analysis["closed_day_dates"],
                extra_note="Rows falling on closed date(s) are marked ERROR and will be skipped.",
            )

        if analysis["before_opening_count"] > 0:
            st.warning(
                f"**Wallet Opening Date Warning / चेतावनी:** {analysis['before_opening_count']} row(s) "
                "are dated before their wallet's opening date. They can be imported as records, "
                "but they will **not** count in that wallet's balance.\n\n"
                "इन एंट्री की तारीख वॉलेट की ओपनिंग तारीख से पहले की है — ये सेव तो होंगी, "
                "पर वॉलेट बैलेंस में नहीं जुड़ेंगी।"
            )

        preview_df = pd.DataFrame(
            [
                {
                    "Row": r["row_num"],
                    "Status": r["status"],
                    "Reason / Note": r["reason"] or "-",
                    "Date": (
                        ui.format_date_indian(r["txn_date"])
                        if r["txn_date"]
                        else r["raw_date"]
                    ),
                    "In / Out": r["direction"] or r["raw_direction"],
                    "Amount": (
                        ui.format_inr(r["amount"])
                        if r["amount"] is not None
                        else r["raw_amount"]
                    ),
                    "Category": r["category_name"],
                    "Person": r["person_name"] or "-",
                    "Wallet": r["account_name"] or "-",
                    "Purpose": r["purpose"] or "-",
                }
                for r in rows
            ]
        )
        st.dataframe(
            ui.style_dataframe(preview_df, direction_col="In / Out", status_col="Status"),
            width="stretch",
            hide_index=True,
        )

        if analysis["error_count"] > 0:
            err_bytes = importer.build_error_rows_excel(rows)
            st.download_button(
                label=f"Download {analysis['error_count']} Error Row(s) (.xlsx) / गलत एंट्री डाउनलोड करें",
                data=err_bytes,
                file_name=f"paisa_hisaab_import_errors_{db.get_ist_today().isoformat()}.xlsx",
                mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                width="stretch",
            )

        st.divider()
        st.subheader("Step 2: Confirm Import / इम्पोर्ट पक्का करें")
        backup_ok = st.checkbox(
            "I have taken a backup / मैंने बैकअप ले लिया है",
            key="imp_backup_confirmed",
        )

        ui.mark_next_button("save")
        if st.button(
            f"Import {len(will_import_rows)} row(s) / {len(will_import_rows)} एंट्री इम्पोर्ट करें",
            type="primary",
            disabled=(not backup_ok or len(will_import_rows) == 0),
            width="stretch",
            key="imp_confirm_btn",
        ):
            try:
                res = importer.execute_import_batch(
                    file_name=uploaded.name,
                    analysis=analysis,
                    include_duplicates=include_dupes,
                )
                st.session_state["imp_clear_confirm"] = True
                st.session_state["imp_flash_toast"] = (
                    f"Imported {res['rows_imported']} rows! / इम्पोर्ट सफल!"
                )
                st.session_state["imp_flash_summary"] = (
                    f"Successfully imported **{res['rows_imported']}** row(s) from `{uploaded.name}` "
                    f"(Skipped: {res['rows_skipped']}, New people created: {res['created_people_count']})."
                )
                st.rerun()
            except Exception as exc:
                ui.show_friendly_error(exc, "Import failed (all changes rolled back)")

    _render_import_history()


main()
