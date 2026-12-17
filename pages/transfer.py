"""Transfer / ट्रांसफर — move money between wallets (never counted in In/Out)."""

from __future__ import annotations

from datetime import date
from decimal import Decimal

import pandas as pd
import streamlit as st

import db
import ui


def _reset_filters_callback() -> None:
    """Reset transfer filter keys before widgets re-instantiate."""
    st.session_state["tr_f_start"] = None
    st.session_state["tr_f_end"] = None
    st.session_state["tr_f_account"] = "All"


def _apply_pending_resets() -> None:
    """Initialize and reset Transfer page session_state keys before widgets."""
    if st.session_state.get("tr_flash_toast"):
        st.toast(st.session_state.pop("tr_flash_toast"), icon="✅")

    today_ist = db.get_ist_today()
    st.session_state.setdefault("tr_new_date", today_ist)
    st.session_state.setdefault("tr_new_from", "")
    st.session_state.setdefault("tr_new_to", "")
    st.session_state.setdefault("tr_new_amount", None)
    st.session_state.setdefault("tr_new_remarks", "")
    st.session_state.setdefault("tr_clear_new", False)

    st.session_state.setdefault("tr_f_start", None)
    st.session_state.setdefault("tr_f_end", None)
    st.session_state.setdefault("tr_f_account", "All")

    if st.session_state.get("tr_clear_new"):
        st.session_state["tr_new_date"] = today_ist
        st.session_state["tr_new_amount"] = None
        st.session_state["tr_new_remarks"] = ""
        st.session_state["tr_clear_new"] = False


def main() -> None:
    if not ui.require_auth():
        st.stop()
    _apply_pending_resets()

    ui.render_page_header(
        title="Transfer / ट्रांसफर",
        subtitle="Move money between your own wallets (never counted in In/Out) | अपने वॉलेट के बीच पैसे भेजें",
        icon="🔁",
        group="wallets_transfer",
    )

    try:
        all_accounts = db.fetch_accounts(active_only=False)
        closed_dates = db.get_closed_dates()
    except Exception as exc:
        ui.show_friendly_error(exc, "Could not load wallets")
        return

    active_accounts = [a for a in all_accounts if a.get("is_active", True)]
    if len(active_accounts) < 2:
        st.warning(
            "You need at least 2 active wallets to record a transfer. "
            "Please add or activate wallets on the Wallets page."
        )
    else:
        active_ids = [a["id"] for a in active_accounts]
        active_labels = {
            a["id"]: f"{a['name']} ({a['account_type']})" for a in active_accounts
        }
        if st.session_state.get("tr_new_from") not in active_ids:
            st.session_state["tr_new_from"] = active_ids[0]
        if st.session_state.get("tr_new_to") not in active_ids:
            st.session_state["tr_new_to"] = (
                active_ids[1] if len(active_ids) > 1 else active_ids[0]
            )

        with st.container(border=True):
            st.subheader("New Transfer / नया ट्रांसफर")
            c1, c2 = st.columns(2)
            with c1:
                tr_date = st.date_input(
                    "Transfer Date / तारीख",
                    format="DD/MM/YYYY",
                    key="tr_new_date",
                )
            with c2:
                tr_amount = st.number_input(
                    "Amount (Rs) * / रकम (₹)",
                    min_value=0.0,
                    step=100.0,
                    format="%.2f",
                    placeholder="Enter amount",
                    key="tr_new_amount",
                )

            c3, c4 = st.columns(2)
            with c3:
                from_id = st.selectbox(
                    "From Wallet / किस वॉलेट से *",
                    options=active_ids,
                    format_func=lambda aid: active_labels.get(aid, ""),
                    key="tr_new_from",
                )
            with c4:
                to_id = st.selectbox(
                    "To Wallet / किस वॉलेट में *",
                    options=active_ids,
                    format_func=lambda aid: active_labels.get(aid, ""),
                    key="tr_new_to",
                )

            tr_remarks = st.text_input(
                "Remarks (Optional) / विवरण",
                placeholder="e.g. ATM withdrawal for shop cash...",
                key="tr_new_remarks",
            )

            ui.mark_next_button("save")
            if st.button(
                "Save Transfer / ट्रांसफर सेव करें",
                type="primary",
                width="stretch",
                key="tr_save_btn",
            ):
                if from_id == to_id:
                    st.error(
                        "From Wallet and To Wallet must be different. / "
                        "दोनों वॉलेट अलग-अलग चुनें।"
                    )
                elif tr_amount is None or tr_amount <= 0:
                    st.error(
                        "Please enter an amount greater than 0. / कृपया 0 से बड़ी रकम डालें।"
                    )
                elif tr_date in closed_dates:
                    ui.show_closed_day_error(tr_date)
                else:
                    try:
                        db.create_transfer(
                            transfer_date=tr_date,
                            from_account_id=from_id,
                            to_account_id=to_id,
                            amount=tr_amount,
                            remarks=tr_remarks,
                        )
                        st.session_state["tr_clear_new"] = True
                        st.session_state["tr_flash_toast"] = (
                            f"Transfer saved: {ui.format_inr(tr_amount)}"
                        )
                        st.rerun()
                    except Exception as exc:
                        ui.show_friendly_error(exc, "Could not save transfer")

    st.divider()

    with st.expander("Filters / फ़िल्टर", expanded=True):
        f1, f2, f3, f4 = st.columns([1.2, 1.2, 1.5, 0.8])
        with f1:
            f_start = st.date_input(
                "From Date / से तारीख",
                format="DD/MM/YYYY",
                key="tr_f_start",
            )
        with f2:
            f_end = st.date_input(
                "To Date / तक तारीख",
                format="DD/MM/YYYY",
                key="tr_f_end",
            )
        acc_opts = ["All"] + [a["id"] for a in all_accounts]
        acc_labels = {"All": "All / सभी", **{a["id"]: a["name"] for a in all_accounts}}
        with f3:
            f_acc = st.selectbox(
                "Wallet / वॉलेट",
                options=acc_opts,
                format_func=lambda aid: acc_labels.get(aid, ""),
                key="tr_f_account",
            )
        with f4:
            st.write("")
            st.write("")
            ui.mark_next_button("clear")
            st.button(
                "Reset / रीसेट",
                on_click=_reset_filters_callback,
                width="stretch",
                key="tr_f_reset",
            )

    if f_start and f_end and f_start > f_end:
        st.error("'From Date' cannot be after 'To Date' / शुरू की तारीख अंत की तारीख से बड़ी नहीं हो सकती।")
        return

    try:
        transfers = db.fetch_transfers(
            start_date=f_start,
            end_date=f_end,
            account_id=None if f_acc == "All" else f_acc,
        )
    except Exception as exc:
        ui.show_friendly_error(exc, "Could not load transfers")
        return

    total_transferred = sum(
        (Decimal(str(t["amount"])) for t in transfers),
        Decimal("0.00"),
    )
    ui.render_kpi_cards(
        [
            {
                "label": "Total Transferred / कुल ट्रांसफर",
                "value": ui.format_inr(total_transferred),
                "tone": "teal",
            },
            {
                "label": "Transfers Count / कुल संख्या",
                "value": str(len(transfers)),
                "tone": "bright_blue",
            },
        ]
    )

    if not transfers:
        st.info("No transfers found for these filters. / कोई ट्रांसफर नहीं मिला।")
        return

    display_df = pd.DataFrame(
        [
            {
                "Date / तारीख": ui.format_date_indian(t.get("transfer_date")),
                "From / से": t.get("from_account_name", ""),
                "To / में": t.get("to_account_name", ""),
                "Amount / रकम": ui.format_inr(t.get("amount")),
                "Remarks / विवरण": t.get("remarks") or "-",
            }
            for t in transfers
        ]
    )
    st.dataframe(display_df, width="stretch", hide_index=True)

    export_df = pd.DataFrame(
        [
            {
                "Date": str(t.get("transfer_date", ""))[:10],
                "From_Wallet": t.get("from_account_name", ""),
                "To_Wallet": t.get("to_account_name", ""),
                "Amount_INR": float(t.get("amount", 0)),
                "Amount_Formatted": ui.format_inr(t.get("amount")),
                "Remarks": t.get("remarks") or "",
                "Created_At": str(t.get("created_at", "")),
            }
            for t in transfers
        ]
    )
    today_str = db.get_ist_today().isoformat()
    c_ex, c_csv = st.columns(2)
    with c_ex:
        st.download_button(
            label="Export to Excel / एक्सेल डाउनलोड",
            data=ui.build_excel_bytes({"Transfers": export_df}),
            file_name=f"paisa_hisaab_transfers_{today_str}.xlsx",
            mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
            width="stretch",
        )
    with c_csv:
        st.download_button(
            label="Export to CSV / सीएसवी डाउनलोड",
            data=export_df.to_csv(index=False).encode("utf-8-sig"),
            file_name=f"paisa_hisaab_transfers_{today_str}.csv",
            mime="text/csv",
            width="stretch",
        )

    st.divider()
    st.subheader("Edit or Delete Transfer / ट्रांसफर बदलें या हटाएँ")

    tr_map = {t["id"]: t for t in transfers}
    tr_labels = {
        t["id"]: (
            f"{ui.format_date_indian(t.get('transfer_date'))} | "
            f"{t.get('from_account_name', '')} -> {t.get('to_account_name', '')} | "
            f"{ui.format_inr(t.get('amount'))}"
        )
        for t in transfers
    }
    selected_tr_id = st.selectbox(
        "Select Transfer / ट्रांसफर चुनें",
        options=list(tr_map.keys()),
        format_func=lambda tid: tr_labels.get(tid, ""),
        key="tr_edit_select",
    )
    tr = tr_map[selected_tr_id]

    all_ids = [a["id"] for a in all_accounts]
    all_labels = {
        a["id"]: (
            f"{a['name']} ({a['account_type']})"
            + ("" if a.get("is_active", True) else " [Inactive]")
        )
        for a in all_accounts
    }

    t_edit, t_del = st.tabs(["Edit / बदलें", "Delete / हटाएँ"])
    with t_edit:
        ec1, ec2 = st.columns(2)
        with ec1:
            e_date = st.date_input(
                "Date / तारीख",
                value=date.fromisoformat(str(tr["transfer_date"])[:10]),
                format="DD/MM/YYYY",
                key=f"tr_edit_{selected_tr_id}_date",
            )
        with ec2:
            e_amt = st.number_input(
                "Amount (Rs) / रकम (₹)",
                min_value=0.0,
                value=float(tr["amount"]),
                step=100.0,
                format="%.2f",
                key=f"tr_edit_{selected_tr_id}_amt",
            )

        from_idx = (
            all_ids.index(tr["from_account_id"])
            if tr.get("from_account_id") in all_ids
            else 0
        )
        to_idx = (
            all_ids.index(tr["to_account_id"])
            if tr.get("to_account_id") in all_ids
            else 0
        )
        ec3, ec4 = st.columns(2)
        with ec3:
            e_from = st.selectbox(
                "From Wallet / से",
                options=all_ids,
                index=from_idx,
                format_func=lambda aid: all_labels.get(aid, ""),
                key=f"tr_edit_{selected_tr_id}_from",
            )
        with ec4:
            e_to = st.selectbox(
                "To Wallet / में",
                options=all_ids,
                index=to_idx,
                format_func=lambda aid: all_labels.get(aid, ""),
                key=f"tr_edit_{selected_tr_id}_to",
            )

        e_remarks = st.text_input(
            "Remarks / विवरण",
            value=tr.get("remarks") or "",
            key=f"tr_edit_{selected_tr_id}_remarks",
        )

        ui.mark_next_button("save")
        if st.button(
            "Update Transfer / अपडेट करें",
            type="primary",
            width="stretch",
            key=f"tr_edit_{selected_tr_id}_save",
        ):
            if e_from == e_to:
                st.error("From Wallet and To Wallet must be different. / दोनों वॉलेट अलग चुनें।")
            elif e_amt <= 0:
                st.error("Amount must be greater than 0 / रकम 0 से बड़ी होनी चाहिए।")
            else:
                tr_old_date = db._parse_optional_date(tr.get("transfer_date"))
                if (tr_old_date in closed_dates) or (e_date in closed_dates):
                    blocked = [d for d in (tr_old_date, e_date) if d is not None and d in closed_dates]
                    ui.show_closed_day_error(blocked)
                else:
                    try:
                        db.update_transfer(
                            transfer_id=selected_tr_id,
                            transfer_date=e_date,
                            from_account_id=e_from,
                            to_account_id=e_to,
                            amount=e_amt,
                            remarks=e_remarks,
                        )
                        st.session_state["tr_flash_toast"] = "Transfer updated! / अपडेट हो गया!"
                        st.rerun()
                    except Exception as exc:
                        ui.show_friendly_error(exc, "Could not update transfer")

    with t_del:
        st.warning(
            f"You are about to permanently delete:\n\n"
            f"- **Date:** {ui.format_date_indian(tr.get('transfer_date'))}\n"
            f"- **From:** {tr.get('from_account_name', '')}\n"
            f"- **To:** {tr.get('to_account_name', '')}\n"
            f"- **Amount:** {ui.format_inr(tr.get('amount'))}"
        )
        confirm_del = st.checkbox(
            "Yes, permanently delete this transfer / हाँ, इसे हटाएँ",
            key=f"tr_del_confirm_{selected_tr_id}",
        )
        ui.mark_next_button("delete")
        if st.button(
            "Delete Permanently / हमेशा के लिए हटाएँ",
            type="primary",
            disabled=not confirm_del,
            width="stretch",
            key=f"tr_del_btn_{selected_tr_id}",
        ):
            tr_old_date = db._parse_optional_date(tr.get("transfer_date"))
            if tr_old_date in closed_dates:
                ui.show_closed_day_error(tr_old_date)
            else:
                try:
                    db.delete_transfer(selected_tr_id)
                    st.session_state["tr_flash_toast"] = "Transfer deleted! / हटा दिया गया!"
                    st.rerun()
                except Exception as exc:
                    ui.show_friendly_error(exc, "Could not delete transfer")


main()
