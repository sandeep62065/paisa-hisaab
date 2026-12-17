"""Counter Nikasi / काउंटर निकासी — track counter withdrawals, settlements, and pending status."""

from __future__ import annotations

from collections import defaultdict
from datetime import date
from decimal import Decimal

import pandas as pd
import streamlit as st

import db
import ui


def _reset_filters_callback() -> None:
    """Reset Counter Nikasi filter keys before widgets re-instantiate."""
    st.session_state["cn_f_start"] = None
    st.session_state["cn_f_end"] = None
    st.session_state["cn_f_person"] = "All"
    st.session_state["cn_f_account"] = "All"
    st.session_state["cn_f_status"] = "All"


def _init_filter_defaults() -> None:
    """Initialize filter and form reset session_state keys cleanly before widgets."""
    if st.session_state.get("cn_flash_toast"):
        st.toast(st.session_state.pop("cn_flash_toast"), icon="✅")

    st.session_state.setdefault("cn_f_start", None)
    st.session_state.setdefault("cn_f_end", None)
    st.session_state.setdefault("cn_f_person", "All")
    st.session_state.setdefault("cn_f_account", "All")
    st.session_state.setdefault("cn_f_status", "All")
    st.session_state.setdefault("cn_clear_settle", False)

    if st.session_state.get("cn_clear_settle"):
        st.session_state["cn_settle_remarks"] = ""
        st.session_state["cn_clear_settle"] = False


def _render_settle_and_undo_section(
    enriched_entries: list[dict],
    active_accounts: list[dict],
) -> None:
    """Render Settle form and Undo settlement controls for Counter Nikasi entries."""
    st.divider()
    st.subheader("Settle or Undo Settlement / सेटलमेंट दर्ज करें या वापस लें")

    entry_map = {e["id"]: e for e in enriched_entries}
    entry_labels = {
        e["id"]: (
            f"{ui.format_date_indian(e.get('txn_date'))} | "
            f"{e.get('person_name') or 'Unassigned'} | "
            f"Taken: {ui.format_inr(e['taken_amount'])} | "
            f"Pending: {ui.format_inr(e['pending_amount'])} ({e['status']})"
        )
        for e in enriched_entries
    }

    selected_id = st.selectbox(
        "Select Counter Nikasi Entry / एंट्री चुनें",
        options=list(entry_map.keys()),
        format_func=lambda eid: entry_labels.get(eid, ""),
        key="cn_selected_entry_id",
    )
    entry = entry_map[selected_id]
    pending = entry["pending_amount"]
    settlements = entry["settlements"]

    c1, c2, c3, c4 = st.columns(4)
    c1.metric("Taken / ली गई", ui.format_inr(entry["taken_amount"]))
    c2.metric("Returned / वापस", ui.format_inr(entry["returned_amount"]))
    c3.metric("Adjusted / एडजस्ट", ui.format_inr(entry["adjusted_amount"]))
    c4.metric("Pending / बाकी", f"{ui.format_inr(pending)} ({entry['status']})")

    tab_settle, tab_undo = st.tabs(
        ["Settle / सेटल करें", f"Settlements & Undo ({len(settlements)}) / वापस लें"]
    )

    with tab_settle:
        if pending <= Decimal("0.00"):
            st.success(
                "This Counter Nikasi entry is fully Settled! / यह एंट्री पूरी तरह सेटल हो चुकी है।"
            )
        else:
            entry_date = db._parse_optional_date(entry.get("txn_date")) or db.get_ist_today()
            today_ist = db.get_ist_today()

            s_col1, s_col2 = st.columns(2)
            with s_col1:
                settle_type = st.radio(
                    "Settlement Type / प्रकार",
                    options=list(db.NIKASI_SETTLE_TYPES),
                    format_func=lambda x: (
                        "Returned (पैसा वापस मिला)"
                        if x == "Returned"
                        else "Adjusted (सैलरी/हिसाब में एडजस्ट)"
                    ),
                    horizontal=True,
                    key=f"cn_settle_type_{selected_id}",
                )
            with s_col2:
                default_s_date = today_ist if today_ist >= entry_date else entry_date
                settle_date = st.date_input(
                    "Settlement Date / तारीख",
                    value=default_s_date,
                    min_value=entry_date,
                    max_value=today_ist,
                    format="DD/MM/YYYY",
                    key=f"cn_settle_date_{selected_id}",
                )

            a_col1, a_col2 = st.columns(2)
            with a_col1:
                settle_amount = st.number_input(
                    "Amount (Rs) * / रकम (₹)",
                    min_value=0.0,
                    value=float(pending),
                    step=50.0,
                    format="%.2f",
                    key=f"cn_settle_amt_{selected_id}_{pending}",
                )
            with a_col2:
                wallet_id: str | None = None
                if settle_type == "Returned":
                    if not active_accounts:
                        st.error("No active wallets found. Activate a wallet first.")
                    else:
                        acc_ids = [a["id"] for a in active_accounts]
                        acc_labels = {
                            a["id"]: f"{a['name']} ({a['account_type']})"
                            for a in active_accounts
                        }
                        default_cash_id = db.get_default_cash_account_id(active_accounts)
                        def_idx = (
                            acc_ids.index(default_cash_id)
                            if default_cash_id in acc_ids
                            else 0
                        )
                        wallet_id = st.selectbox(
                            "Wallet Received Into * / किस वॉलेट में आया *",
                            options=acc_ids,
                            index=def_idx,
                            format_func=lambda aid: acc_labels.get(aid, ""),
                            key=f"cn_settle_wallet_{selected_id}",
                        )
                else:
                    st.info(
                        "Adjusted creates **no** money transaction and does not change any wallet balance or daily totals."
                    )

            settle_remarks = st.text_input(
                "Remarks (Optional) / नोट्स",
                placeholder="e.g. Returned to counter / Adjusted in Dec salary...",
                key="cn_settle_remarks",
            )

            ui.mark_next_button("save")
            if st.button(
                "Save Settlement / सेटलमेंट सेव करें",
                type="primary",
                width="stretch",
                key=f"cn_settle_save_{selected_id}",
            ):
                if settle_date < entry_date:
                    st.error(
                        f"Settlement date cannot be before {ui.format_date_indian(entry_date)}. / "
                        "सेटलमेंट की तारीख निकासी की तारीख से पहले नहीं हो सकती।"
                    )
                elif settle_date > today_ist:
                    st.error(
                        "Settlement date cannot be in the future. / सेटलमेंट की तारीख भविष्य की नहीं हो सकती।"
                    )
                elif settle_amount <= 0:
                    st.error("Amount must be greater than 0 / रकम 0 से बड़ी होनी चाहिए।")
                elif Decimal(str(settle_amount)).quantize(Decimal("0.01")) > pending:
                    st.error(
                        f"Amount cannot exceed pending {ui.format_inr(pending)}. / "
                        "सेटलमेंट रकम बाकी से ज़्यादा नहीं हो सकती।"
                    )
                elif settle_type == "Returned" and not wallet_id:
                    st.error("Please select a wallet / कृपया वॉलेट चुनें।")
                else:
                    try:
                        closed_dates = db.get_closed_dates()
                    except Exception:
                        closed_dates = set()
                    if settle_date in closed_dates:
                        ui.show_closed_day_error(settle_date)
                    else:
                        try:
                            db.settle_nikasi_entry(
                                nikasi_txn=entry,
                                settle_date=settle_date,
                                settle_type=settle_type,
                                amount=settle_amount,
                                wallet_id=wallet_id,
                                remarks=settle_remarks,
                                existing_settlements=settlements,
                            )
                            st.session_state["cn_clear_settle"] = True
                            st.session_state["cn_flash_toast"] = (
                                f"Settlement saved ({settle_type}): {ui.format_inr(settle_amount)}"
                            )
                            st.rerun()
                        except Exception as exc:
                            ui.show_friendly_error(exc, "Could not save settlement")

    with tab_undo:
        if not settlements:
            st.info("No settlements recorded for this entry yet. / अभी कोई सेटलमेंट नहीं है।")
        else:
            st.caption(
                "Undoing a 'Returned' settlement removes both the settlement and its linked 'Nikasi Wapas' In transaction."
            )
            s_df = pd.DataFrame(
                [
                    {
                        "Date / तारीख": ui.format_date_indian(s.get("settle_date")),
                        "Type / प्रकार": s.get("settle_type", ""),
                        "Amount / रकम": ui.format_inr(s.get("amount")),
                        "Wallet / वॉलेट": s.get("wallet_name") or "-",
                        "Remarks / नोट्स": s.get("remarks") or "-",
                    }
                    for s in settlements
                ]
            )
            st.dataframe(s_df, width="stretch", hide_index=True)

            s_map = {s["id"]: s for s in settlements}
            s_labels = {
                s["id"]: (
                    f"{ui.format_date_indian(s.get('settle_date'))} | "
                    f"{s.get('settle_type')} | {ui.format_inr(s.get('amount'))} | "
                    f"{s.get('remarks') or '-'}"
                )
                for s in settlements
            }
            chosen_sid = st.selectbox(
                "Select settlement to undo / वापस लेने के लिए सेटलमेंट चुनें",
                options=list(s_map.keys()),
                format_func=lambda sid: s_labels.get(sid, ""),
                key=f"cn_undo_select_{selected_id}",
            )
            chosen_s = s_map[chosen_sid]
            confirm_undo = st.checkbox(
                f"Yes, undo this {chosen_s.get('settle_type')} settlement of {ui.format_inr(chosen_s.get('amount'))} / "
                "हाँ, इस सेटलमेंट को वापस लें",
                key=f"cn_undo_confirm_{chosen_sid}",
            )
            ui.mark_next_button("delete")
            if st.button(
                "Undo Settlement / सेटलमेंट वापस लें",
                type="secondary",
                disabled=not confirm_undo,
                width="stretch",
                key=f"cn_undo_btn_{chosen_sid}",
            ):
                chosen_s_date = db._parse_optional_date(chosen_s.get("settle_date"))
                try:
                    closed_dates = db.get_closed_dates()
                except Exception:
                    closed_dates = set()
                if chosen_s_date is not None and chosen_s_date in closed_dates:
                    ui.show_closed_day_error(chosen_s_date)
                else:
                    try:
                        db.undo_nikasi_settlement(chosen_sid)
                        st.session_state["cn_flash_toast"] = (
                            "Settlement undone! / सेटलमेंट वापस ले लिया गया!"
                        )
                        st.rerun()
                    except Exception as exc:
                        ui.show_friendly_error(exc, "Could not undo settlement")


def main() -> None:
    if not ui.require_auth():
        st.stop()
    _init_filter_defaults()

    ui.render_page_header(
        title="Counter Nikasi / काउंटर निकासी",
        subtitle="Counts Counter Nikasi Out entries only, with Returned / Adjusted / Pending tracking",
        icon="🏧",
        group="khata_nikasi",
    )

    try:
        ui.render_missing_person_warning(
            category_names=frozenset({db.CAT_COUNTER_NIKASI}),
            heading="Counter Nikasi Missing Person / बिना व्यक्ति वाली काउंटर निकासी",
        )
        all_people = db.fetch_people(active_only=False)
        all_accounts = db.fetch_accounts(active_only=False)
    except Exception as exc:
        ui.show_friendly_error(exc, "Could not load Counter Nikasi page")
        return

    with st.expander("Filters / फ़िल्टर", expanded=True):
        c1, c2, c3, c4, c5, c6 = st.columns([1.0, 1.0, 1.2, 1.2, 1.1, 0.8])
        with c1:
            start_date = st.date_input(
                "From Date / से तारीख",
                format="DD/MM/YYYY",
                key="cn_f_start",
            )
        with c2:
            end_date = st.date_input(
                "To Date / तक तारीख",
                format="DD/MM/YYYY",
                key="cn_f_end",
            )
        person_options = ["All"] + [p["id"] for p in all_people]
        person_labels = {
            "All": "All / सभी",
            **{p["id"]: p["name"] for p in all_people},
        }
        with c3:
            person_filter = st.selectbox(
                "Person / व्यक्ति",
                options=person_options,
                format_func=lambda pid: person_labels.get(pid, ""),
                key="cn_f_person",
            )
        acc_options = ["All"] + [a["id"] for a in all_accounts]
        acc_labels = {
            "All": "All / सभी",
            **{a["id"]: a["name"] for a in all_accounts},
        }
        with c4:
            account_filter = st.selectbox(
                "Wallet / वॉलेट",
                options=acc_options,
                format_func=lambda aid: acc_labels.get(aid, ""),
                key="cn_f_account",
            )
        with c5:
            status_filter = st.selectbox(
                "Status / स्थिति",
                options=["All", *db.NIKASI_STATUSES],
                format_func=lambda s: "All / सभी" if s == "All" else s,
                key="cn_f_status",
            )
        with c6:
            st.write("")
            st.write("")
            ui.mark_next_button("clear")
            st.button(
                "Reset / रीसेट",
                on_click=_reset_filters_callback,
                width="stretch",
            )

    if start_date and end_date and start_date > end_date:
        st.error(
            "'From Date' cannot be after 'To Date' / शुरू की तारीख अंत की तारीख से बड़ी नहीं हो सकती।"
        )
        return

    try:
        raw_entries = db.fetch_counter_nikasi_entries(
            start_date=start_date,
            end_date=end_date,
            person_id=None if person_filter == "All" else person_filter,
            account_id=None if account_filter == "All" else account_filter,
        )
        all_settlements = db.fetch_nikasi_settlements()
    except Exception as exc:
        ui.show_friendly_error(exc, "Could not load Counter Nikasi entries")
        return

    enriched_all: list[dict] = []
    for r in raw_entries:
        st_info = db.compute_nikasi_entry_status(r, all_settlements)
        enriched_all.append({**r, **st_info})

    entries = (
        [e for e in enriched_all if e["status"] == status_filter]
        if status_filter != "All"
        else enriched_all
    )

    grand_taken = sum((e["taken_amount"] for e in entries), Decimal("0.00"))
    grand_returned = sum((e["returned_amount"] for e in entries), Decimal("0.00"))
    grand_adjusted = sum((e["adjusted_amount"] for e in entries), Decimal("0.00"))
    grand_pending = sum((e["pending_amount"] for e in entries), Decimal("0.00"))

    ui.render_kpi_cards(
        [
            {"label": "Total Taken / कुल निकासी", "value": ui.format_inr(grand_taken), "tone": "out"},
            {"label": "Total Returned / कुल वापस", "value": ui.format_inr(grand_returned), "tone": "in"},
            {"label": "Total Adjusted / कुल एडजस्ट", "value": ui.format_inr(grand_adjusted), "tone": "teal"},
            {
                "label": "Total Pending / कुल बाकी",
                "value": ui.format_inr(grand_pending),
                "tone": "warning" if grand_pending > 0 else "teal",
            },
        ]
    )
    st.caption(f"Showing {len(entries)} Counter Nikasi entry/entries")

    if not entries:
        st.info("No Counter Nikasi (Out) entries found for these filters. / कोई एंट्री नहीं मिली।")
        return

    # Person-wise totals
    person_totals: dict[str, dict] = defaultdict(
        lambda: {
            "count": 0,
            "taken": Decimal("0.00"),
            "returned": Decimal("0.00"),
            "adjusted": Decimal("0.00"),
            "pending": Decimal("0.00"),
        }
    )
    for e in entries:
        pname = e.get("person_name") or "Unassigned / बिना व्यक्ति"
        person_totals[pname]["count"] += 1
        person_totals[pname]["taken"] += e["taken_amount"]
        person_totals[pname]["returned"] += e["returned_amount"]
        person_totals[pname]["adjusted"] += e["adjusted_amount"]
        person_totals[pname]["pending"] += e["pending_amount"]

    sorted_totals = sorted(
        person_totals.items(),
        key=lambda item: (item[1]["pending"], item[1]["taken"]),
        reverse=True,
    )

    st.subheader("Person-wise Totals / व्यक्ति के अनुसार कुल")
    totals_headers = [
        "Person / व्यक्ति",
        "Entries / एंट्री",
        "Taken / ली गई",
        "Returned / वापस",
        "Adjusted / एडजस्ट",
        "Pending / बाकी",
    ]
    totals_styled = [
        [
            {"text": pname, "tone": "bold"},
            {"text": str(stats["count"])},
            {"text": ui.format_inr(stats["taken"]), "tone": "out"},
            {"text": ui.format_inr(stats["returned"]), "tone": "in"},
            {"text": ui.format_inr(stats["adjusted"])},
            {
                "text": ui.format_inr(stats["pending"]),
                "tone": "out" if stats["pending"] > 0 else "in",
            },
        ]
        for pname, stats in sorted_totals
    ]
    ui.render_styled_table(
        headers=totals_headers,
        rows=totals_styled,
        totals_row=[
            {"text": f"Grand Total ({len(entries)} entries)"},
            {"text": str(len(entries))},
            {"text": ui.format_inr(grand_taken)},
            {"text": ui.format_inr(grand_returned)},
            {"text": ui.format_inr(grand_adjusted)},
            {"text": ui.format_inr(grand_pending)},
        ],
    )

    st.subheader("Entries with Status / सभी निकासी एंट्री")
    entries_df = pd.DataFrame(
        [
            {
                "Date / तारीख": ui.format_date_indian(e.get("txn_date")),
                "Person / व्यक्ति": e.get("person_name") or "Unassigned",
                "Wallet / वॉलेट": e.get("account_name") or e.get("payment_mode", "Cash"),
                "Taken / ली गई": ui.format_inr(e["taken_amount"]),
                "Settled / सेटल": ui.format_inr(e["settled_amount"]),
                "Pending / बाकी": ui.format_inr(e["pending_amount"]),
                "Status / स्थिति": e["status"],
                "Reason / कारण": e.get("purpose") or "-",
                "Remarks / नोट्स": e.get("remarks") or "-",
            }
            for e in entries
        ]
    )
    st.dataframe(
        ui.style_dataframe(entries_df, status_col="Status / स्थिति"),
        width="stretch",
        hide_index=True,
    )

    export_totals_df = pd.DataFrame(
        [
            {
                "Person": pname,
                "Entries_Count": stats["count"],
                "Taken_INR": float(stats["taken"]),
                "Returned_INR": float(stats["returned"]),
                "Adjusted_INR": float(stats["adjusted"]),
                "Pending_INR": float(stats["pending"]),
            }
            for pname, stats in sorted_totals
        ]
    )
    export_entries_df = pd.DataFrame(
        [
            {
                "Date": str(e.get("txn_date", ""))[:10],
                "Person": e.get("person_name") or "Unassigned",
                "Wallet": e.get("account_name") or e.get("payment_mode", ""),
                "Taken_INR": float(e["taken_amount"]),
                "Returned_INR": float(e["returned_amount"]),
                "Adjusted_INR": float(e["adjusted_amount"]),
                "Settled_INR": float(e["settled_amount"]),
                "Pending_INR": float(e["pending_amount"]),
                "Status": e["status"],
                "Reason": e.get("purpose") or "",
                "Remarks": e.get("remarks") or "",
            }
            for e in entries
        ]
    )
    today_str = db.get_ist_today().isoformat()
    c_ex, c_csv = st.columns(2)
    with c_ex:
        st.download_button(
            label="Export to Excel / एक्सेल डाउनलोड",
            data=ui.build_excel_bytes(
                {
                    "Person_Totals": export_totals_df,
                    "Counter_Nikasi_Entries": export_entries_df,
                }
            ),
            file_name=f"paisa_hisaab_counter_nikasi_{today_str}.xlsx",
            mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
            width="stretch",
        )
    with c_csv:
        st.download_button(
            label="Export Entries (CSV) / सीएसवी डाउनलोड",
            data=export_entries_df.to_csv(index=False).encode("utf-8-sig"),
            file_name=f"paisa_hisaab_counter_nikasi_{today_str}.csv",
            mime="text/csv",
            width="stretch",
        )

    active_accounts = [a for a in all_accounts if a.get("is_active", True)]
    _render_settle_and_undo_section(entries, active_accounts)


main()
