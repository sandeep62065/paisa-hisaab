"""Khata / उधार खाता — person-wise Lena Hai, Dena Hai, history, and opening balances."""

from __future__ import annotations

from datetime import date
from decimal import Decimal

import pandas as pd
import streamlit as st

import db
import ui


def _format_khata_balance(amount: Decimal, side: str) -> str:
    """Format Lena or Dena balance and clearly mark negative extra-paid/returned values."""
    base = ui.format_inr(amount)
    if amount < 0:
        if side == "Lena":
            return f"{base} (Extra returned / ज़्यादा वापस मिला)"
        return f"{base} (Extra paid / ज़्यादा चुकाया)"
    return base


def _apply_pending_resets() -> None:
    """Apply pending session_state resets BEFORE widgets are created."""
    if st.session_state.get("kh_flash_toast"):
        st.toast(st.session_state.pop("kh_flash_toast"), icon="✅")

    today_ist = db.get_ist_today()
    st.session_state.setdefault("kh_ob_person_id", "")
    st.session_state.setdefault("kh_ob_kind", "Lena")
    st.session_state.setdefault("kh_ob_amount", None)
    st.session_state.setdefault("kh_ob_as_of", today_ist)
    st.session_state.setdefault("kh_ob_remarks", "")
    st.session_state.setdefault("kh_ob_clear_new", False)

    if st.session_state.get("kh_ob_clear_new"):
        st.session_state["kh_ob_amount"] = None
        st.session_state["kh_ob_as_of"] = today_ist
        st.session_state["kh_ob_remarks"] = ""
        st.session_state["kh_ob_clear_new"] = False


def _render_person_detail(
    people: list[dict],
    opening_balances: list[dict],
    transactions: list[dict],
    summary_rows: list[dict],
) -> None:
    """Render date-wise history with running balances and separate Purana Hisaab."""
    st.divider()
    st.subheader("Person-wise History / व्यक्ति का पूरा हिसाब")

    if not people:
        st.info("No people found yet. Add someone on the People page first.")
        return

    summary_map = {r["person_id"]: r for r in summary_rows}
    person_ids = [p["id"] for p in people]
    person_labels = {
        p["id"]: (
            f"{p['name']} ({p.get('person_type', 'Other')})"
            + ("" if p.get("is_active", True) else " [Inactive]")
        )
        for p in people
    }

    selected_pid = st.selectbox(
        "Select Person for Date-wise History / इतिहास देखने के लिए व्यक्ति चुनें",
        options=person_ids,
        format_func=lambda pid: person_labels.get(pid, ""),
        key="kh_detail_person_id",
    )

    person_summary = summary_map.get(selected_pid)
    if person_summary:
        ui.render_kpi_cards(
            [
                {
                    "label": "Lena Hai / लेना है",
                    "value": _format_khata_balance(person_summary["lena_hai"], "Lena"),
                    "tone": "in" if person_summary["lena_hai"] >= 0 else "warning",
                },
                {
                    "label": "Dena Hai / देना है",
                    "value": _format_khata_balance(person_summary["dena_hai"], "Dena"),
                    "tone": "out" if person_summary["dena_hai"] >= 0 else "warning",
                },
            ]
        )

    ledger_rows, purana_rows = db.build_person_khata_ledger(
        person_id=selected_pid,
        opening_balances=opening_balances,
        transactions=transactions,
    )

    if not ledger_rows:
        st.info("No Advance, Udhaar, or Opening Balance entries for this person yet.")
    else:
        display_df = pd.DataFrame(
            [
                {
                    "Date / तारीख": ui.format_date_indian(r["entry_date"]),
                    "Entry / विवरण": r["source"],
                    "In / Out": r["direction"],
                    "Amount / रकम": ui.format_inr(r["amount"]),
                    "Running Lena / चल रहा लेना": _format_khata_balance(
                        r["running_lena"], "Lena"
                    ),
                    "Running Dena / चल रहा देना": _format_khata_balance(
                        r["running_dena"], "Dena"
                    ),
                    "Mode / माध्यम": r["payment_mode"],
                    "Details / नोट्स": r["details"],
                }
                for r in ledger_rows
            ]
        )
        st.dataframe(
            ui.style_dataframe(display_df, direction_col="In / Out"),
            width="stretch",
            hide_index=True,
        )

        export_history_df = pd.DataFrame(
            [
                {
                    "Date": r["entry_date"],
                    "Entry_Type": r["source"],
                    "Direction": r["direction"],
                    "Amount_INR": float(r["amount"]),
                    "Running_Lena_INR": float(r["running_lena"]),
                    "Running_Dena_INR": float(r["running_dena"]),
                    "Payment_Mode": r["payment_mode"],
                    "Details": r["details"],
                }
                for r in ledger_rows
            ]
        )
        sheets: dict[str, pd.DataFrame] = {"Khata_History": export_history_df}
        if purana_rows:
            sheets["Purana_Hisaab"] = pd.DataFrame(
                [
                    {
                        "Date": str(p.get("txn_date", ""))[:10],
                        "Direction": p.get("direction", ""),
                        "Amount_INR": float(p.get("amount", 0)),
                        "Payment_Mode": p.get("payment_mode", ""),
                        "Purpose": p.get("purpose") or "",
                        "Remarks": p.get("remarks") or "",
                    }
                    for p in purana_rows
                ]
            )

        safe_name = "".join(
            ch if ch.isalnum() else "_" for ch in person_labels[selected_pid].split("(")[0].strip()
        ).strip("_") or "person"
        st.download_button(
            label="Export Person Khata to Excel / व्यक्ति का खाता एक्सेल डाउनलोड",
            data=ui.build_excel_bytes(sheets),
            file_name=f"paisa_hisaab_khata_{safe_name}_{db.get_ist_today().isoformat()}.xlsx",
            mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
            width="stretch",
        )

    # Separate Purana Hisaab section (never mixed into Lena/Dena balances)
    st.write("")
    st.subheader("Purana Hisaab (Separate) / पुराना हिसाब (अलग से)")
    st.caption(
        "Purana Hisaab entries are displayed separately and are NOT mixed into "
        "Lena Hai / Dena Hai balances. / पुराना हिसाब यहाँ अलग दिखता है और ऊपर के बैलेंस में नहीं जुड़ता।"
    )
    if not purana_rows:
        st.info("No Purana Hisaab entries for this person. / कोई पुराना हिसाब एंट्री नहीं है।")
    else:
        purana_df = pd.DataFrame(
            [
                {
                    "Date / तारीख": ui.format_date_indian(p.get("txn_date")),
                    "In / Out": "In (आया)" if p.get("direction") == "In" else "Out (गया)",
                    "Amount / रकम": ui.format_inr(p.get("amount")),
                    "Mode / माध्यम": p.get("payment_mode", "Cash"),
                    "Purpose / विवरण": p.get("purpose") or "-",
                    "Remarks / नोट्स": p.get("remarks") or "-",
                }
                for p in purana_rows
            ]
        )
        st.dataframe(
            ui.style_dataframe(purana_df, direction_col="In / Out"),
            width="stretch",
            hide_index=True,
        )


def _render_opening_balances_tab(
    people: list[dict],
    opening_balances: list[dict],
) -> None:
    """Render Add, Edit, and Delete (with confirmation) for ph_opening_balances."""
    st.info(
        "Opening Balances are for old dues before starting this app (where no cash moves today). "
        "They are included in Khata balances and NEVER counted in daily In/Out totals.\n\n"
        "ओपनिंग बैलेंस पुराने बाकी हिसाब के लिए है (जहाँ आज नकद लेन-देन नहीं हुआ)। "
        "यह आज के रोज़ाना आया/गया हिसाब में नहीं जुड़ता।"
    )

    active_people = [p for p in people if p.get("is_active", True)]
    if not active_people:
        st.warning("Please add an active person on the People page first.")
        return

    active_ids = [p["id"] for p in active_people]
    active_labels = {p["id"]: f"{p['name']} ({p.get('person_type', 'Other')})" for p in active_people}
    if st.session_state.get("kh_ob_person_id") not in active_ids:
        st.session_state["kh_ob_person_id"] = active_ids[0]

    with st.container(border=True):
        st.subheader("Add Opening Balance / पुराना बाकी जोड़ें")
        c1, c2 = st.columns(2)
        with c1:
            ob_person_id = st.selectbox(
                "Person * / व्यक्ति *",
                options=active_ids,
                format_func=lambda pid: active_labels.get(pid, ""),
                key="kh_ob_person_id",
            )
        with c2:
            ob_kind = st.selectbox(
                "Type / प्रकार",
                options=list(db.OPENING_KINDS),
                format_func=lambda k: (
                    "Lena Hai (लेना है — they owe me)"
                    if k == "Lena"
                    else "Dena Hai (देना है — I owe them)"
                ),
                key="kh_ob_kind",
            )

        c3, c4 = st.columns(2)
        with c3:
            ob_amount = st.number_input(
                "Amount (Rs) * / रकम (₹)",
                min_value=0.0,
                step=50.0,
                format="%.2f",
                placeholder="Enter opening amount",
                key="kh_ob_amount",
            )
        with c4:
            ob_as_of = st.date_input(
                "As-of Date / किस तारीख तक का",
                format="DD/MM/YYYY",
                key="kh_ob_as_of",
            )

        ob_remarks = st.text_input(
            "Remarks (Optional) / नोट्स",
            placeholder="e.g. Purani diary page 4...",
            key="kh_ob_remarks",
        )

        ui.mark_next_button("save")
        if st.button(
            "Save Opening Balance / सेव करें",
            type="primary",
            width="stretch",
            key="kh_ob_add_btn",
        ):
            if ob_amount is None or ob_amount <= 0:
                st.error("Please enter an amount greater than 0. / कृपया 0 से बड़ी रकम डालें।")
            else:
                try:
                    db.create_opening_balance(
                        person_id=ob_person_id,
                        kind=ob_kind,
                        amount=ob_amount,
                        as_of=ob_as_of,
                        remarks=ob_remarks,
                    )
                    st.session_state["kh_ob_clear_new"] = True
                    st.session_state["kh_flash_toast"] = "Opening balance saved! / सेव हो गया!"
                    st.rerun()
                except Exception as exc:
                    ui.show_friendly_error(exc, "Could not save opening balance")

    st.divider()
    st.subheader("Existing Opening Balances / दर्ज किए गए ओपनिंग बैलेंस")

    if not opening_balances:
        st.info("No opening balances added yet. / अभी कोई ओपनिंग बैलेंस नहीं है।")
        return

    ob_df = pd.DataFrame(
        [
            {
                "As-of Date": ui.format_date_indian(ob.get("as_of")),
                "Person": ob.get("person_name", ""),
                "Kind": "Lena (लेना है)" if ob.get("kind") == "Lena" else "Dena (देना है)",
                "Amount": ui.format_inr(ob.get("amount")),
                "Remarks": ob.get("remarks") or "-",
            }
            for ob in opening_balances
        ]
    )
    st.dataframe(ob_df, width="stretch", hide_index=True)

    st.divider()
    st.subheader("Edit or Delete Opening Balance / बदलें या हटाएँ")

    ob_map = {ob["id"]: ob for ob in opening_balances}
    ob_labels = {
        ob["id"]: (
            f"{ui.format_date_indian(ob.get('as_of'))} | {ob.get('person_name', '')} | "
            f"{ob.get('kind')} | {ui.format_inr(ob.get('amount'))}"
        )
        for ob in opening_balances
    }
    selected_ob_id = st.selectbox(
        "Select Opening Balance / एंट्री चुनें",
        options=list(ob_map.keys()),
        format_func=lambda oid: ob_labels.get(oid, ""),
        key="kh_ob_edit_select",
    )
    ob = ob_map[selected_ob_id]

    all_pids = [p["id"] for p in people]
    all_plabels = {
        p["id"]: p["name"] if p.get("is_active", True) else f"{p['name']} (Inactive)"
        for p in people
    }
    p_idx = all_pids.index(ob["person_id"]) if ob.get("person_id") in all_pids else 0

    t_edit, t_del = st.tabs(["Edit / बदलें", "Delete / हटाएँ"])
    with t_edit:
        ec1, ec2 = st.columns(2)
        with ec1:
            e_pid = st.selectbox(
                "Person * / व्यक्ति",
                options=all_pids,
                index=p_idx,
                format_func=lambda pid: all_plabels.get(pid, ""),
                key=f"ob_edit_{selected_ob_id}_pid",
            )
        with ec2:
            k_idx = 0 if ob.get("kind") == "Lena" else 1
            e_kind = st.selectbox(
                "Type / प्रकार",
                options=list(db.OPENING_KINDS),
                index=k_idx,
                key=f"ob_edit_{selected_ob_id}_kind",
            )

        ec3, ec4 = st.columns(2)
        with ec3:
            e_amount = st.number_input(
                "Amount (Rs) / रकम (₹)",
                min_value=0.0,
                value=float(ob["amount"]),
                step=50.0,
                format="%.2f",
                key=f"ob_edit_{selected_ob_id}_amt",
            )
        with ec4:
            e_as_of = st.date_input(
                "As-of Date / तारीख",
                value=date.fromisoformat(str(ob["as_of"])[:10]),
                format="DD/MM/YYYY",
                key=f"ob_edit_{selected_ob_id}_date",
            )

        e_remarks = st.text_input(
            "Remarks / नोट्स",
            value=ob.get("remarks") or "",
            key=f"ob_edit_{selected_ob_id}_remarks",
        )

        ui.mark_next_button("save")
        if st.button(
            "Update Opening Balance / अपडेट करें",
            type="primary",
            width="stretch",
            key=f"ob_edit_{selected_ob_id}_save",
        ):
            if e_amount <= 0:
                st.error("Amount must be greater than 0 / रकम 0 से बड़ी होनी चाहिए।")
            else:
                try:
                    db.update_opening_balance(
                        ob_id=selected_ob_id,
                        person_id=e_pid,
                        kind=e_kind,
                        amount=e_amount,
                        as_of=e_as_of,
                        remarks=e_remarks,
                    )
                    st.session_state["kh_flash_toast"] = "Opening balance updated! / अपडेट हो गया!"
                    st.rerun()
                except Exception as exc:
                    ui.show_friendly_error(exc, "Could not update opening balance")

    with t_del:
        st.warning(
            f"You are about to permanently delete:\n\n"
            f"- **Person:** {ob.get('person_name', '')}\n"
            f"- **Kind:** {ob.get('kind')}\n"
            f"- **Amount:** {ui.format_inr(ob.get('amount'))}\n"
            f"- **As-of Date:** {ui.format_date_indian(ob.get('as_of'))}"
        )
        confirm_ob_del = st.checkbox(
            "Yes, delete this opening balance / हाँ, इसे हटाएँ",
            key=f"ob_del_confirm_{selected_ob_id}",
        )
        ui.mark_next_button("delete")
        if st.button(
            "Delete Permanently / हमेशा के लिए हटाएँ",
            type="primary",
            disabled=not confirm_ob_del,
            width="stretch",
            key=f"ob_del_btn_{selected_ob_id}",
        ):
            try:
                db.delete_opening_balance(selected_ob_id)
                st.session_state["kh_flash_toast"] = "Opening balance deleted! / हटा दिया गया!"
                st.rerun()
            except Exception as exc:
                ui.show_friendly_error(exc, "Could not delete opening balance")


def main() -> None:
    if not ui.require_auth():
        st.stop()
    _apply_pending_resets()

    ui.render_page_header(
        title="Khata / उधार खाता",
        subtitle="Advance & Udhaar Ledger (Lena Hai and Dena Hai shown separately)",
        icon="📖",
        group="khata_nikasi",
    )

    try:
        ui.render_missing_person_warning(
            category_names=db.KHATA_ALL_CATS,
            heading="Khata Entries Missing Person / बिना व्यक्ति वाली उधार-एडवांस एंट्री",
        )
        people = db.fetch_people(active_only=False)
        opening_balances = db.fetch_opening_balances()
        transactions = db.fetch_transactions()
    except Exception as exc:
        ui.show_friendly_error(exc, "Could not load Khata data")
        return

    summary_rows = db.compute_khata_summary(
        people=people,
        opening_balances=opening_balances,
        transactions=transactions,
    )

    tab_ledger, tab_opening = st.tabs(
        ["Khata Summary & History / खाता हिसाब", "Opening Balances / पुराना बाकी"]
    )

    with tab_ledger:
        total_lena_pending = sum(
            (r["lena_hai"] for r in summary_rows if r["lena_hai"] > 0),
            Decimal("0.00"),
        )
        total_dena_pending = sum(
            (r["dena_hai"] for r in summary_rows if r["dena_hai"] > 0),
            Decimal("0.00"),
        )
        extra_returned_count = sum(1 for r in summary_rows if r["lena_hai"] < 0)
        extra_paid_count = sum(1 for r in summary_rows if r["dena_hai"] < 0)

        ui.render_kpi_cards(
            [
                {
                    "label": "Grand Total Lena Hai / कुल लेना है",
                    "value": ui.format_inr(total_lena_pending),
                    "tone": "in",
                },
                {
                    "label": "Grand Total Dena Hai / कुल देना है",
                    "value": ui.format_inr(total_dena_pending),
                    "tone": "out",
                },
            ]
        )

        if extra_returned_count or extra_paid_count:
            st.warning(
                f"Note: {extra_returned_count} person(s) show extra returned (negative Lena) and "
                f"{extra_paid_count} person(s) show extra paid (negative Dena). Check the table below."
            )

        only_pending = st.checkbox(
            "Only Pending / केवल बाकी हिसाब दिखाएं (hide 0-0 settled)",
            value=True,
            key="kh_only_pending",
        )

        visible_rows = (
            [r for r in summary_rows if r["lena_hai"] != 0 or r["dena_hai"] != 0]
            if only_pending
            else summary_rows
        )

        if not visible_rows:
            st.info("No Khata balances to show for this filter. / कोई बाकी हिसाब नहीं है।")
        else:
            headers = [
                "Person / व्यक्ति",
                "Type / प्रकार",
                "Lena Hai / लेना है",
                "Dena Hai / देना है",
                "Opening Lena",
                "Advance (Net)",
                "Udhaar Diya (Net)",
                "Opening Dena",
                "Udhaar Liya (Net)",
            ]
            styled_rows = [
                [
                    {"text": r["person_name"], "tone": "bold"},
                    {"text": r["person_type"]},
                    {
                        "text": _format_khata_balance(r["lena_hai"], "Lena"),
                        "tone": "in" if r["lena_hai"] > 0 else ("out" if r["lena_hai"] < 0 else ""),
                    },
                    {
                        "text": _format_khata_balance(r["dena_hai"], "Dena"),
                        "tone": "out" if r["dena_hai"] != 0 else "",
                    },
                    {"text": ui.format_inr(r["opening_lena"])},
                    {"text": ui.format_inr(r["advance_diya"] - r["advance_wapas"])},
                    {"text": ui.format_inr(r["udhaar_diya"] - r["udhaar_wapas"])},
                    {"text": ui.format_inr(r["opening_dena"])},
                    {"text": ui.format_inr(r["udhaar_liya"] - r["udhaar_chukaya"])},
                ]
                for r in visible_rows
            ]
            vis_lena = sum((r["lena_hai"] for r in visible_rows if r["lena_hai"] > 0), Decimal("0.00"))
            vis_dena = sum((r["dena_hai"] for r in visible_rows if r["dena_hai"] > 0), Decimal("0.00"))
            totals_row = [
                {"text": f"Total ({len(visible_rows)})"},
                {"text": ""},
                {"text": ui.format_inr(vis_lena)},
                {"text": ui.format_inr(vis_dena)},
                {"text": ""},
                {"text": ""},
                {"text": ""},
                {"text": ""},
                {"text": ""},
            ]
            ui.render_styled_table(headers=headers, rows=styled_rows, totals_row=totals_row)

        _render_person_detail(
            people=people,
            opening_balances=opening_balances,
            transactions=transactions,
            summary_rows=summary_rows,
        )

    with tab_opening:
        _render_opening_balances_tab(people=people, opening_balances=opening_balances)


main()
