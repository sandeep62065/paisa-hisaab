"""Transactions / सभी एंट्री — view, filter, export, edit, and delete entries."""

from __future__ import annotations

from datetime import date
from decimal import Decimal

import pandas as pd
import streamlit as st

import db
import ui


def _reset_filters_callback() -> None:
    """Reset all transaction filter keys before widgets re-instantiate."""
    st.session_state["tx_f_start"] = None
    st.session_state["tx_f_end"] = None
    st.session_state["tx_f_dir"] = "All"
    st.session_state["tx_f_cat"] = "All"
    st.session_state["tx_f_person"] = "All"
    st.session_state["tx_f_account"] = "All"
    st.session_state["tx_f_search"] = ""


def _init_filter_defaults() -> None:
    """Initialize filter session_state keys cleanly."""
    if st.session_state.get("tx_flash_toast"):
        st.toast(st.session_state.pop("tx_flash_toast"), icon="✅")

    st.session_state.setdefault("tx_f_start", None)
    st.session_state.setdefault("tx_f_end", None)
    st.session_state.setdefault("tx_f_dir", "All")
    st.session_state.setdefault("tx_f_cat", "All")
    st.session_state.setdefault("tx_f_person", "All")
    st.session_state.setdefault("tx_f_account", "All")
    st.session_state.setdefault("tx_f_search", "")


def _render_edit_delete_section(
    rows: list[dict],
    all_categories: list[dict],
    all_people: list[dict],
    all_accounts: list[dict],
) -> None:
    """Render Edit and Delete controls (with confirmation) for a chosen entry."""
    st.divider()
    st.subheader("Edit or Delete Entry / एंट्री बदलें या हटाएँ")

    row_map = {r["id"]: r for r in rows}
    row_labels = {
        r["id"]: (
            f"{ui.format_date_indian(r.get('txn_date'))} | "
            f"{r.get('direction')} | {ui.format_inr(r.get('amount'))} | "
            f"{r.get('category_name', '')} | {r.get('purpose') or '-'}"
        )
        for r in rows
    }

    selected_id = st.selectbox(
        "Select an entry / एंट्री चुनें",
        options=list(row_map.keys()),
        format_func=lambda tid: row_labels.get(tid, ""),
        key="tx_selected_entry_id",
    )
    entry = row_map[selected_id]
    nikasi_lock_reason = db.get_transaction_nikasi_lock_reason(selected_id)
    if nikasi_lock_reason:
        st.warning(nikasi_lock_reason)

    entry_date = date.fromisoformat(str(entry["txn_date"])[:10])
    try:
        closed_dates = db.get_closed_dates()
    except Exception:
        closed_dates = set()

    if entry_date in closed_dates:
        ui.show_closed_day_error(entry_date)

    tab_edit, tab_delete = st.tabs(
        ["Edit Entry / बदलें", "Delete Entry / हटाएँ"]
    )

    with tab_edit:
        e_col1, e_col2 = st.columns(2)
        with e_col1:
            edit_dir = st.radio(
                "Type / प्रकार",
                options=["In", "Out"],
                index=0 if entry.get("direction") == "In" else 1,
                horizontal=True,
                key=f"edit_{selected_id}_dir",
            )
        with e_col2:
            parsed_date = date.fromisoformat(str(entry["txn_date"])[:10])
            edit_date = st.date_input(
                "Date / तारीख",
                value=parsed_date,
                format="DD/MM/YYYY",
                key=f"edit_{selected_id}_date",
            )

        valid_cats = [
            c
            for c in all_categories
            if c.get("direction_type") in (edit_dir, "Both")
            or c["id"] == entry.get("category_id")
        ]
        cat_ids = [c["id"] for c in valid_cats]
        cat_names = {
            c["id"]: (
                c["name"] if c.get("is_active", True) else f"{c['name']} (Inactive)"
            )
            for c in valid_cats
        }
        default_cat_idx = (
            cat_ids.index(entry["category_id"])
            if entry.get("category_id") in cat_ids
            else 0
        )

        e_col3, e_col4 = st.columns(2)
        with e_col3:
            edit_amount = st.number_input(
                "Amount (Rs) / रकम (₹)",
                min_value=0.0,
                value=float(entry["amount"]),
                step=10.0,
                format="%.2f",
                key=f"edit_{selected_id}_amount",
            )
        with e_col4:
            edit_cat_id = st.selectbox(
                "Category / श्रेणी",
                options=cat_ids,
                index=default_cat_idx,
                format_func=lambda cid: cat_names.get(cid, ""),
                key=f"edit_{selected_id}_cat",
            )

        person_opts = [""] + [p["id"] for p in all_people]
        person_names = {
            "": "-- Optional / कोई नहीं --",
            **{
                p["id"]: (
                    p["name"]
                    if p.get("is_active", True)
                    else f"{p['name']} (Inactive)"
                )
                for p in all_people
            },
        }
        current_pid = entry.get("person_id") or ""
        default_p_idx = person_opts.index(current_pid) if current_pid in person_opts else 0

        edit_cat_name = cat_names.get(edit_cat_id, "")
        edit_person_required = db.category_requires_person(edit_cat_name)
        edit_person_label = (
            "Person * (Required) / व्यक्ति *"
            if edit_person_required
            else "Person / व्यक्ति"
        )

        e_col5, e_col6 = st.columns(2)
        with e_col5:
            edit_person_id = st.selectbox(
                edit_person_label,
                options=person_opts,
                index=default_p_idx,
                format_func=lambda pid: person_names.get(pid, ""),
                key=f"edit_{selected_id}_person",
            )
        with e_col6:
            acc_opts = [a["id"] for a in all_accounts]
            acc_names = {
                a["id"]: (
                    f"{a['name']} ({a['account_type']})"
                    if a.get("is_active", True)
                    else f"{a['name']} (Inactive)"
                )
                for a in all_accounts
            }
            cur_acc_id = entry.get("account_id") or db.map_payment_mode_to_account_id(
                entry.get("payment_mode"), all_accounts
            )
            acc_idx = acc_opts.index(cur_acc_id) if cur_acc_id in acc_opts else 0
            edit_account_id = st.selectbox(
                "Wallet * / वॉलेट *",
                options=acc_opts,
                index=acc_idx,
                format_func=lambda aid: acc_names.get(aid, ""),
                key=f"edit_{selected_id}_account",
            )

        edit_purpose = st.text_input(
            "Purpose / विवरण",
            value=entry.get("purpose") or "",
            key=f"edit_{selected_id}_purpose",
        )
        edit_remarks = st.text_input(
            "Remarks / नोट्स",
            value=entry.get("remarks") or "",
            key=f"edit_{selected_id}_remarks",
        )

        ui.mark_next_button("save")
        if st.button(
            "Update Entry / एंट्री अपडेट करें",
            type="primary",
            disabled=bool(nikasi_lock_reason),
            width="stretch",
            key=f"edit_{selected_id}_save",
        ):
            if edit_amount <= 0:
                st.error("Amount must be greater than 0 / रकम 0 से बड़ी होनी चाहिए।")
            elif edit_person_required and not edit_person_id:
                st.error(
                    f"Person is required for '{edit_cat_name}'. / "
                    f"'{edit_cat_name}' के लिए व्यक्ति चुनना जरूरी है।"
                )
            elif entry_date in closed_dates or edit_date in closed_dates:
                blocked = [d for d in (entry_date, edit_date) if d in closed_dates]
                ui.show_closed_day_error(blocked)
            else:
                try:
                    db.update_transaction(
                        txn_id=selected_id,
                        txn_date=edit_date,
                        direction=edit_dir,
                        amount=edit_amount,
                        category_id=edit_cat_id,
                        person_id=edit_person_id or None,
                        account_id=edit_account_id,
                        purpose=edit_purpose,
                        remarks=edit_remarks,
                    )
                    st.session_state["tx_flash_toast"] = "Entry updated! / एंट्री अपडेट हो गई!"
                    st.rerun()
                except Exception as exc:
                    ui.show_friendly_error(exc, "Could not update entry")

    with tab_delete:
        st.warning(
            f"You are about to permanently delete:\n\n"
            f"- **Date:** {ui.format_date_indian(entry.get('txn_date'))}\n"
            f"- **Type:** {entry.get('direction')}\n"
            f"- **Amount:** {ui.format_inr(entry.get('amount'))}\n"
            f"- **Category:** {entry.get('category_name', '')}\n"
            f"- **Purpose:** {entry.get('purpose') or '-'}"
        )
        confirm_del = st.checkbox(
            "Yes, I want to permanently delete this entry / हाँ, इस एंट्री को हमेशा के लिए हटाएँ",
            key=f"del_confirm_{selected_id}",
        )
        ui.mark_next_button("delete")
        if st.button(
            "Delete Permanently / हमेशा के लिए हटाएँ",
            type="primary",
            disabled=(not confirm_del or bool(nikasi_lock_reason)),
            width="stretch",
            key=f"del_btn_{selected_id}",
        ):
            try:
                if entry_date in closed_dates:
                    ui.show_closed_day_error(entry_date)
                else:
                    db.delete_transaction(selected_id)
                    st.session_state["tx_flash_toast"] = "Entry deleted! / एंट्री हटा दी गई!"
                    st.rerun()
            except Exception as exc:
                ui.show_friendly_error(exc, "Could not delete entry")


def main() -> None:
    if not ui.require_auth():
        st.stop()
    _init_filter_defaults()

    ui.render_page_header(
        title="Transactions / सभी एंट्री",
        subtitle="Filter, inspect, edit, delete & export entries | सभी एंट्री देखें और बदलें",
        icon="📒",
        group="entry",
    )

    try:
        ui.render_missing_person_warning()
    except Exception:
        pass

    try:
        all_categories = db.fetch_categories(active_only=False)
        all_people = db.fetch_people(active_only=False)
        all_accounts = db.fetch_accounts(active_only=False)
    except Exception as exc:
        ui.show_friendly_error(exc, "Could not load filter options")
        return

    with st.expander("Filters / फ़िल्टर", expanded=True):
        f_col1, f_col2, f_col3 = st.columns(3)
        with f_col1:
            start_date = st.date_input(
                "From Date / से तारीख",
                format="DD/MM/YYYY",
                key="tx_f_start",
            )
        with f_col2:
            end_date = st.date_input(
                "To Date / तक तारीख",
                format="DD/MM/YYYY",
                key="tx_f_end",
            )
        with f_col3:
            dir_filter = st.selectbox(
                "In / Out",
                options=["All", "In", "Out"],
                format_func=lambda x: {
                    "All": "All / सभी",
                    "In": "In (आया)",
                    "Out": "Out (गया)",
                }[x],
                key="tx_f_dir",
            )

        cat_options = ["All"] + [c["id"] for c in all_categories]
        cat_labels = {"All": "All / सभी", **{c["id"]: c["name"] for c in all_categories}}

        person_options = ["All", "__NONE__"] + [p["id"] for p in all_people]
        person_labels = {
            "All": "All / सभी",
            "__NONE__": "No Person / कोई व्यक्ति नहीं",
            **{p["id"]: p["name"] for p in all_people},
        }

        f_col4, f_col5, f_col6 = st.columns(3)
        with f_col4:
            cat_filter = st.selectbox(
                "Category / श्रेणी",
                options=cat_options,
                format_func=lambda x: cat_labels.get(x, x),
                key="tx_f_cat",
            )
        with f_col5:
            person_filter = st.selectbox(
                "Person / व्यक्ति",
                options=person_options,
                format_func=lambda x: person_labels.get(x, x),
                key="tx_f_person",
            )
        with f_col6:
            acc_filter_opts = ["All"] + [a["id"] for a in all_accounts]
            acc_filter_labels = {
                "All": "All / सभी",
                **{a["id"]: a["name"] for a in all_accounts},
            }
            account_filter = st.selectbox(
                "Wallet / वॉलेट",
                options=acc_filter_opts,
                format_func=lambda x: acc_filter_labels.get(x, x),
                key="tx_f_account",
            )

        s_col1, s_col2 = st.columns([3, 1])
        with s_col1:
            search_purpose = st.text_input(
                "Search in Purpose / विवरण में खोजें",
                placeholder="Type keyword (e.g. diesel, rent, chai)...",
                key="tx_f_search",
            )
        with s_col2:
            st.write("")
            st.write("")
            ui.mark_next_button("clear")
            st.button(
                "Reset Filters / रीसेट",
                on_click=_reset_filters_callback,
                width="stretch",
            )

    if start_date and end_date and start_date > end_date:
        st.error("'From Date' cannot be after 'To Date' / शुरू की तारीख अंत की तारीख से बड़ी नहीं हो सकती।")
        return

    try:
        rows = db.fetch_transactions(
            start_date=start_date,
            end_date=end_date,
            direction=None if dir_filter == "All" else dir_filter,
            category_id=None if cat_filter == "All" else cat_filter,
            person_id=None if person_filter in ("All", "__NONE__") else person_filter,
            only_without_person=(person_filter == "__NONE__"),
            account_id=None if account_filter == "All" else account_filter,
            search_purpose=search_purpose,
        )
    except Exception as exc:
        ui.show_friendly_error(exc, "Could not load transactions")
        return

    st.caption(f"Showing {len(rows)} transaction(s) / कुल {len(rows)} एंट्री")

    if not rows:
        st.info("No matching transactions found. / कोई एंट्री नहीं मिली।")
        return

    display_df = pd.DataFrame(
        [
            {
                "Date": ui.format_date_indian(r.get("txn_date")),
                "In / Out": "In (आया)" if r.get("direction") == "In" else "Out (गया)",
                "Amount": ui.format_inr(r.get("amount")),
                "Category": r.get("category_name", ""),
                "Person": r.get("person_name", "") or "-",
                "Wallet": r.get("account_name") or r.get("payment_mode", "Cash"),
                "Purpose": r.get("purpose") or "-",
                "Remarks": r.get("remarks") or "-",
            }
            for r in rows
        ]
    )
    st.dataframe(
        ui.style_dataframe(display_df, direction_col="In / Out"),
        width="stretch",
        hide_index=True,
    )

    # Totals at the bottom
    total_in = sum(
        (Decimal(str(r["amount"])) for r in rows if r["direction"] == "In"),
        Decimal("0.00"),
    )
    total_out = sum(
        (Decimal(str(r["amount"])) for r in rows if r["direction"] == "Out"),
        Decimal("0.00"),
    )
    net = total_in - total_out

    st.write("**Totals (Filtered) / कुल हिसाब**")
    ui.render_kpi_cards(
        [
            {"label": "Total In / कुल आया", "value": ui.format_inr(total_in), "tone": "in"},
            {"label": "Total Out / कुल गया", "value": ui.format_inr(total_out), "tone": "out"},
            {
                "label": "Net / कुल नेट (In - Out)",
                "value": ui.format_inr(net),
                "tone": "teal" if net >= 0 else "out",
            },
        ]
    )

    # Export to Excel
    export_df = pd.DataFrame(
        [
            {
                "Date": str(r.get("txn_date", ""))[:10],
                "Direction": r.get("direction", ""),
                "Amount_INR": float(r.get("amount", 0)),
                "Amount_Formatted": ui.format_inr(r.get("amount")),
                "Category": r.get("category_name", ""),
                "Person": r.get("person_name", ""),
                "Wallet": r.get("account_name") or r.get("payment_mode", ""),
                "Payment_Mode": r.get("payment_mode", ""),
                "Purpose": r.get("purpose") or "",
                "Remarks": r.get("remarks") or "",
                "Created_At": str(r.get("created_at", "")),
            }
            for r in rows
        ]
    )
    today_str = db.get_ist_today().isoformat()
    excel_bytes = ui.build_excel_bytes({"Transactions": export_df})
    csv_bytes = export_df.to_csv(index=False).encode("utf-8-sig")

    ex_col1, ex_col2 = st.columns(2)
    with ex_col1:
        st.download_button(
            label="Export to Excel / एक्सेल डाउनलोड",
            data=excel_bytes,
            file_name=f"paisa_hisaab_transactions_{today_str}.xlsx",
            mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
            width="stretch",
        )
    with ex_col2:
        st.download_button(
            label="Export to CSV / सीएसवी डाउनलोड",
            data=csv_bytes,
            file_name=f"paisa_hisaab_transactions_{today_str}.csv",
            mime="text/csv",
            width="stretch",
        )

    _render_edit_delete_section(rows, all_categories, all_people, all_accounts)


main()
