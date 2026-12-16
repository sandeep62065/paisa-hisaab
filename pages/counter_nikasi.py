"""Counter Nikasi / काउंटर निकासी — track cash/money taken from counter (Out entries only)."""

from __future__ import annotations

from collections import defaultdict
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


def _init_filter_defaults() -> None:
    """Initialize filter session_state keys cleanly."""
    st.session_state.setdefault("cn_f_start", None)
    st.session_state.setdefault("cn_f_end", None)
    st.session_state.setdefault("cn_f_person", "All")
    st.session_state.setdefault("cn_f_account", "All")


def main() -> None:
    if not ui.require_auth():
        st.stop()
    _init_filter_defaults()

    st.title("Counter Nikasi / काउंटर निकासी")
    st.caption(
        "Counts Counter Nikasi Out entries only / केवल काउंटर निकासी (Out) एंट्री का हिसाब"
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
        c1, c2, c3, c4, c5 = st.columns([1.1, 1.1, 1.3, 1.3, 0.8])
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
            st.write("")
            st.write("")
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
        entries = db.fetch_counter_nikasi_entries(
            start_date=start_date,
            end_date=end_date,
            person_id=None if person_filter == "All" else person_filter,
            account_id=None if account_filter == "All" else account_filter,
        )
    except Exception as exc:
        ui.show_friendly_error(exc, "Could not load Counter Nikasi entries")
        return

    grand_total = sum(
        (Decimal(str(r["amount"])) for r in entries),
        Decimal("0.00"),
    )

    m1, m2 = st.columns(2)
    m1.metric("Grand Total / कुल काउंटर निकासी", ui.format_inr(grand_total))
    m2.metric("Entries Count / कुल एंट्री", len(entries))

    if not entries:
        st.info("No Counter Nikasi (Out) entries found for these filters. / कोई एंट्री नहीं मिली।")
        return

    # Person-wise totals
    person_totals: dict[str, dict] = defaultdict(
        lambda: {"count": 0, "total": Decimal("0.00")}
    )
    for r in entries:
        pname = r.get("person_name") or "Unassigned / बिना व्यक्ति"
        person_totals[pname]["count"] += 1
        person_totals[pname]["total"] += Decimal(str(r["amount"])).quantize(Decimal("0.01"))

    sorted_totals = sorted(
        person_totals.items(),
        key=lambda item: item[1]["total"],
        reverse=True,
    )

    st.subheader("Person-wise Totals / व्यक्ति के अनुसार कुल")
    totals_df = pd.DataFrame(
        [
            {
                "Person / व्यक्ति": pname,
                "Entries / एंट्री": stats["count"],
                "Total / कुल रकम": ui.format_inr(stats["total"]),
            }
            for pname, stats in sorted_totals
        ]
    )
    st.dataframe(totals_df, width="stretch", hide_index=True)

    st.subheader("Entries with Reason / सभी निकासी एंट्री")
    entries_df = pd.DataFrame(
        [
            {
                "Date / तारीख": ui.format_date_indian(r.get("txn_date")),
                "Person / व्यक्ति": r.get("person_name") or "Unassigned",
                "Amount / रकम": ui.format_inr(r.get("amount")),
                "Wallet / वॉलेट": r.get("account_name") or r.get("payment_mode", "Cash"),
                "Reason / कारण": r.get("purpose") or "-",
                "Remarks / नोट्स": r.get("remarks") or "-",
            }
            for r in entries
        ]
    )
    st.dataframe(entries_df, width="stretch", hide_index=True)

    export_totals_df = pd.DataFrame(
        [
            {
                "Person": pname,
                "Entries_Count": stats["count"],
                "Total_INR": float(stats["total"]),
                "Total_Formatted": ui.format_inr(stats["total"]),
            }
            for pname, stats in sorted_totals
        ]
    )
    export_entries_df = pd.DataFrame(
        [
            {
                "Date": str(r.get("txn_date", ""))[:10],
                "Person": r.get("person_name") or "Unassigned",
                "Amount_INR": float(r.get("amount", 0)),
                "Amount_Formatted": ui.format_inr(r.get("amount")),
                "Wallet": r.get("account_name") or r.get("payment_mode", ""),
                "Payment_Mode": r.get("payment_mode", "Cash"),
                "Reason": r.get("purpose") or "",
                "Remarks": r.get("remarks") or "",
            }
            for r in entries
        ]
    )
    excel_bytes = ui.build_excel_bytes(
        {
            "Person_Totals": export_totals_df,
            "Counter_Nikasi_Entries": export_entries_df,
        }
    )
    st.download_button(
        label="Export to Excel / एक्सेल डाउनलोड",
        data=excel_bytes,
        file_name=f"paisa_hisaab_counter_nikasi_{db.get_ist_today().isoformat()}.xlsx",
        mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        width="stretch",
    )


main()
