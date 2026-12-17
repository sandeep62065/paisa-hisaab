"""Quick Entry / तेज़ एंट्री — main fast notebook-entry page."""

from __future__ import annotations

import uuid
from decimal import Decimal

import pandas as pd
import streamlit as st

import db
import ui

ADD_NEW_PERSON_SENTINEL = "__ADD_NEW_PERSON__"


def _set_direction(direction: str) -> None:
    """Update selected In/Out direction via button callback."""
    st.session_state["qe_direction"] = direction


def _apply_pending_resets() -> None:
    """Apply pending session_state resets BEFORE widgets are created."""
    if st.session_state.get("qe_flash_toast"):
        st.toast(st.session_state.pop("qe_flash_toast"), icon="✅")

    st.session_state.setdefault("qe_direction", "Out")
    st.session_state.setdefault("qe_txn_date", db.get_ist_today())
    st.session_state.setdefault("qe_amount", None)
    st.session_state.setdefault("qe_category_id", None)
    st.session_state.setdefault("qe_person_id", "")
    st.session_state.setdefault("qe_account_id", None)
    st.session_state.setdefault("qe_purpose", "")
    st.session_state.setdefault("qe_remarks", "")
    st.session_state.setdefault("qe_reset_mode", None)
    st.session_state.setdefault("qe_pending_person_id", None)
    st.session_state.setdefault("qe_clear_new_person", False)
    st.session_state.setdefault("qe_entry_nonce", str(uuid.uuid4()))
    st.session_state.setdefault("qe_last_saved_nonce", None)

    reset_mode = st.session_state.get("qe_reset_mode")
    if reset_mode == "all":
        st.session_state["qe_txn_date"] = db.get_ist_today()
        st.session_state["qe_amount"] = None
        st.session_state["qe_person_id"] = ""
        st.session_state["qe_account_id"] = None
        st.session_state["qe_purpose"] = ""
        st.session_state["qe_remarks"] = ""
        st.session_state["qe_entry_nonce"] = str(uuid.uuid4())
        st.session_state["qe_reset_mode"] = None
    elif reset_mode == "next":
        # Keep same date, direction, category, and wallet for fast batch entry
        st.session_state["qe_amount"] = None
        st.session_state["qe_person_id"] = ""
        st.session_state["qe_purpose"] = ""
        st.session_state["qe_remarks"] = ""
        st.session_state["qe_entry_nonce"] = str(uuid.uuid4())
        st.session_state["qe_reset_mode"] = None

    if st.session_state.get("qe_pending_person_id"):
        st.session_state["qe_person_id"] = st.session_state.pop("qe_pending_person_id")

    if st.session_state.get("qe_clear_new_person"):
        st.session_state["qe_new_person_name"] = ""
        st.session_state["qe_new_person_mobile"] = ""
        st.session_state["qe_new_person_type"] = "Other"
        st.session_state["qe_clear_new_person"] = False


def render_today_summary() -> None:
    """Display today's live Total In, Total Out, and Net metrics as colored KPI cards."""
    today = db.get_ist_today()
    summary = db.fetch_today_summary(today)
    st.caption(f"Today's Summary / आज का हिसाब ({ui.format_date_indian(today)})")
    net_val = Decimal(str(summary["net"])) if summary["net"] is not None else Decimal("0.00")
    net_tone = "teal" if net_val >= 0 else "out"
    ui.render_kpi_cards(
        [
            {
                "label": "Today In / आज आया",
                "value": ui.format_inr(summary["total_in"]),
                "tone": "in",
            },
            {
                "label": "Today Out / आज गया",
                "value": ui.format_inr(summary["total_out"]),
                "tone": "out",
            },
            {
                "label": "Net / आज नेट (In - Out)",
                "value": ui.format_inr(summary["net"]),
                "tone": net_tone,
            },
        ]
    )


def render_recent_entries() -> None:
    """Display the last 5 recently saved entries in a clean, HTML-escaped summary table."""
    st.subheader("Last 5 Entries / पिछली 5 एंट्री")
    recent = db.fetch_recent_transactions(limit=5)
    if not recent:
        st.info("No entries yet. Add your first entry above! / अभी कोई एंट्री नहीं है।")
        return

    headers = [
        "Date / तारीख",
        "In / Out",
        "Amount / रकम",
        "Category / श्रेणी",
        "Person / व्यक्ति",
        "Wallet / वॉलेट",
        "Purpose / विवरण",
    ]
    styled_rows = []
    for r in recent:
        is_in = r.get("direction") == "In"
        styled_rows.append(
            [
                {"text": ui.format_date_indian(r.get("txn_date"))},
                {
                    "text": "In (आया)" if is_in else "Out (गया)",
                    "tone": "in" if is_in else "out",
                },
                {
                    "text": ui.format_inr(r.get("amount")),
                    "tone": "in" if is_in else "out",
                },
                {"text": r.get("category_name", "")},
                {"text": r.get("person_name", "") or "-"},
                {"text": r.get("account_name") or r.get("payment_mode", "Cash")},
                {"text": r.get("purpose") or "-"},
            ]
        )
    ui.render_styled_table(headers=headers, rows=styled_rows)


def main() -> None:
    if not ui.require_auth():
        st.stop()
    _apply_pending_resets()

    ui.render_page_header(
        title="Quick Entry / तेज़ एंट्री",
        subtitle="Fast daily In / Out cashbook entry | रोज़ाना आया-गया की तेज़ एंट्री",
        icon="⚡",
        group="entry",
    )

    try:
        render_today_summary()
    except Exception as exc:
        ui.show_friendly_error(exc, "Could not load today's summary")
        return

    st.divider()

    # Big, touch-friendly In / Out toggle
    current_dir = st.session_state["qe_direction"]
    st.write("**Select Type / प्रकार चुनें**")
    dir_col1, dir_col2 = st.columns(2)
    with dir_col1:
        ui.mark_next_button("in-active" if current_dir == "In" else "in-idle")
        st.button(
            "In (आया) — Money Received",
            key="qe_btn_in",
            type="primary" if current_dir == "In" else "secondary",
            width="stretch",
            on_click=_set_direction,
            args=("In",),
        )
    with dir_col2:
        ui.mark_next_button("out-active" if current_dir == "Out" else "out-idle")
        st.button(
            "Out (गया) — Money Paid / Spent",
            key="qe_btn_out",
            type="primary" if current_dir == "Out" else "secondary",
            width="stretch",
            on_click=_set_direction,
            args=("Out",),
        )

    try:
        categories = db.fetch_categories(active_only=True, direction=current_dir)
        people = db.fetch_people(active_only=True)
        accounts = db.fetch_accounts(active_only=True)
    except Exception as exc:
        ui.show_friendly_error(exc, "Could not load categories, people, or wallets")
        return

    if not categories:
        st.warning(
            f"No active categories found for '{current_dir}'. "
            "Please add or activate one on the Categories page."
        )
        return

    if not accounts:
        st.warning(
            "No active wallets found. Please run `step3.sql` or activate a wallet on the Wallets page."
        )
        return

    cat_ids = [c["id"] for c in categories]
    cat_labels = {c["id"]: c["name"] for c in categories}
    if st.session_state.get("qe_category_id") not in cat_ids:
        st.session_state["qe_category_id"] = cat_ids[0]

    account_ids = [a["id"] for a in accounts]
    account_labels = {a["id"]: f"{a['name']} ({a['account_type']})" for a in accounts}
    if st.session_state.get("qe_account_id") not in account_ids:
        st.session_state["qe_account_id"] = db.get_default_cash_account_id(accounts)

    person_options = ["", ADD_NEW_PERSON_SENTINEL] + [p["id"] for p in people]
    person_labels = {
        "": "-- Optional / कोई नहीं --",
        ADD_NEW_PERSON_SENTINEL: "+ Add New Person / नया व्यक्ति जोड़ें",
        **{p["id"]: f"{p['name']} ({p['person_type']})" for p in people},
    }
    if st.session_state.get("qe_person_id") not in person_options:
        st.session_state["qe_person_id"] = ""

    # Entry inputs
    row1_col1, row1_col2 = st.columns(2)
    with row1_col1:
        txn_date = st.date_input(
            "Date / तारीख",
            key="qe_txn_date",
            format="DD/MM/YYYY",
        )
    with row1_col2:
        amount = st.number_input(
            "Amount (Rs) / रकम (₹)",
            min_value=0.0,
            step=10.0,
            format="%.2f",
            placeholder="Enter amount (e.g. 500)",
            key="qe_amount",
        )

    row2_col1, row2_col2 = st.columns(2)
    with row2_col1:
        category_id = st.selectbox(
            f"Category / श्रेणी ({current_dir})",
            options=cat_ids,
            format_func=lambda cid: cat_labels.get(cid, ""),
            key="qe_category_id",
        )
    with row2_col2:
        account_id = st.selectbox(
            "Wallet * / वॉलेट *",
            options=account_ids,
            format_func=lambda aid: account_labels.get(aid, ""),
            key="qe_account_id",
        )

    selected_cat_name = cat_labels.get(category_id, "")
    person_is_required = db.category_requires_person(selected_cat_name)
    person_label = (
        "Person * (Required for this category) / व्यक्ति *"
        if person_is_required
        else "Person (Optional) / व्यक्ति (वैकल्पिक)"
    )

    person_selection = st.selectbox(
        person_label,
        options=person_options,
        format_func=lambda pid: person_labels.get(pid, ""),
        key="qe_person_id",
    )

    if person_selection == ADD_NEW_PERSON_SENTINEL:
        with st.container(border=True):
            st.write("**Add New Person / नया व्यक्ति जोड़ें**")
            np_col1, np_col2, np_col3 = st.columns([2, 1.5, 1.5])
            with np_col1:
                new_p_name = st.text_input(
                    "Name * / नाम",
                    placeholder="e.g. Ramesh Ji",
                    key="qe_new_person_name",
                )
            with np_col2:
                new_p_mobile = st.text_input(
                    "Mobile / मोबाइल",
                    placeholder="Optional",
                    key="qe_new_person_mobile",
                )
            with np_col3:
                new_p_type = st.selectbox(
                    "Type / प्रकार",
                    options=list(db.PERSON_TYPES),
                    index=list(db.PERSON_TYPES).index("Other"),
                    key="qe_new_person_type",
                )
            if st.button("Add Person / व्यक्ति जोड़ें", width="stretch"):
                try:
                    created = db.create_person(
                        name=new_p_name,
                        mobile=new_p_mobile,
                        person_type=new_p_type,
                    )
                    st.session_state["qe_pending_person_id"] = created["id"]
                    st.session_state["qe_clear_new_person"] = True
                    st.session_state["qe_flash_toast"] = (
                        f"Added person: {created['name']}"
                    )
                    st.rerun()
                except Exception as exc:
                    ui.show_friendly_error(exc, "Could not add person")

    purpose = st.text_input(
        "Purpose / Reason / विवरण",
        placeholder="e.g. Petrol, Tea, Shop rent, Client payment...",
        key="qe_purpose",
    )

    with st.expander("Remarks (Optional) / अतिरिक्त टिप्पणी", expanded=False):
        remarks = st.text_input(
            "Remarks / नोट्स",
            placeholder="Any extra note from notebook...",
            key="qe_remarks",
        )

    st.write("")
    btn_col1, btn_col2 = st.columns(2)
    with btn_col1:
        ui.mark_next_button("save")
        save_clicked = st.button(
            "Save / सेव करें",
            type="secondary",
            width="stretch",
        )
    with btn_col2:
        ui.mark_next_button("save")
        save_next_clicked = st.button(
            "Save & Add Next / सेव + अगली एंट्री",
            type="primary",
            width="stretch",
        )

    if save_clicked or save_next_clicked:
        current_nonce = st.session_state["qe_entry_nonce"]
        if st.session_state.get("qe_last_saved_nonce") == current_nonce:
            return

        if person_selection == ADD_NEW_PERSON_SENTINEL:
            st.error(
                "Please click 'Add Person' to save the new person first, or change Person to Optional. / "
                "कृपया पहले नया व्यक्ति जोड़ें या 'कोई नहीं' चुनें।"
            )
            return

        if amount is None or amount <= 0:
            st.error(
                "Please enter an amount greater than 0. / कृपया 0 से बड़ी रकम दर्ज करें।"
            )
            return

        if person_is_required and not person_selection:
            st.error(
                f"Person is required for '{selected_cat_name}'. / "
                f"'{selected_cat_name}' के लिए व्यक्ति चुनना जरूरी है।"
            )
            return

        try:
            closed_dates = db.get_closed_dates()
        except Exception:
            closed_dates = set()

        if txn_date in closed_dates:
            ui.show_closed_day_error(txn_date)
            return

        try:
            db.insert_transaction(
                txn_date=txn_date,
                direction=current_dir,
                amount=amount,
                category_id=category_id,
                person_id=person_selection or None,
                account_id=account_id,
                purpose=purpose,
                remarks=remarks,
            )
            st.session_state["qe_last_saved_nonce"] = current_nonce
            st.session_state["qe_reset_mode"] = "next" if save_next_clicked else "all"
            dir_label = "In (आया)" if current_dir == "In" else "Out (गया)"
            st.session_state["qe_flash_toast"] = (
                f"Saved {dir_label}: {ui.format_inr(amount)}"
            )
            st.rerun()
        except Exception as exc:
            ui.show_friendly_error(exc, "Could not save entry")

    st.divider()
    try:
        render_recent_entries()
    except Exception as exc:
        ui.show_friendly_error(exc, "Could not load recent entries")


main()
