"""Wallets / वॉलेट — balances, statements, cash check, opening balance, and management."""

from __future__ import annotations

from datetime import date
from decimal import Decimal

import pandas as pd
import streamlit as st

import db
import ui


def _reset_statement_filters() -> None:
    """Reset wallet statement date filters before widgets re-instantiate."""
    st.session_state["wl_st_start"] = None
    st.session_state["wl_st_end"] = None


def _apply_pending_resets() -> None:
    """Apply pending session_state resets BEFORE widgets are created."""
    if st.session_state.get("wl_flash_toast"):
        st.toast(st.session_state.pop("wl_flash_toast"), icon="✅")

    st.session_state.setdefault("wl_st_start", None)
    st.session_state.setdefault("wl_st_end", None)
    st.session_state.setdefault("wl_new_name", "")
    st.session_state.setdefault("wl_new_type", "Cash")
    st.session_state.setdefault("wl_new_ob", 0.0)
    st.session_state.setdefault("wl_new_has_date", False)
    st.session_state.setdefault("wl_new_ob_date", db.get_ist_today())
    st.session_state.setdefault("wl_clear_new", False)

    if st.session_state.get("wl_clear_new"):
        st.session_state["wl_new_name"] = ""
        st.session_state["wl_new_type"] = "Cash"
        st.session_state["wl_new_ob"] = 0.0
        st.session_state["wl_new_has_date"] = False
        st.session_state["wl_new_ob_date"] = db.get_ist_today()
        st.session_state["wl_clear_new"] = False


def _render_wallet_cards(
    active_accounts: list[dict],
    transactions: list[dict],
    transfers: list[dict],
    as_of_date: date,
) -> dict[str, dict[str, Decimal]]:
    """Render grand total and per-wallet balance cards for `as_of_date`."""
    balances: dict[str, dict[str, Decimal]] = {}
    grand_total = Decimal("0.00")

    for acc in active_accounts:
        res = db.compute_wallet_balance(
            account=acc,
            transactions=transactions,
            transfers=transfers,
            as_of_date=as_of_date,
        )
        balances[acc["id"]] = res
        grand_total += res["balance"]

    grand_tone = "teal" if grand_total >= 0 else "out"
    ui.render_kpi_cards(
        [
            {
                "label": f"Grand Total (All Active Wallets) / कुल बैलेंस ({ui.format_date_indian(as_of_date)})",
                "value": ui.format_inr(grand_total),
                "tone": grand_tone,
            }
        ]
    )

    if not active_accounts:
        st.info("No active wallets found. Add one in the Manage Wallets tab.")
        return balances

    type_tones = {"Cash": "in", "Bank": "blue", "UPI": "purple", "Other": "warning"}
    wallet_cards = []
    for acc in active_accounts:
        bal = balances[acc["id"]]["balance"]
        ob_date = db._parse_optional_date(acc.get("opening_date"))
        cutoff_note = (
            f"From {ui.format_date_indian(ob_date)}" if ob_date else "All dates"
        )
        acc_type = acc.get("account_type", "Other")
        tone = "out" if bal < 0 else type_tones.get(acc_type, "warning")
        wallet_cards.append(
            {
                "label": f"{acc['name']} ({acc_type})",
                "value": ui.format_inr(bal),
                "tone": tone,
                "subtext": cutoff_note,
            }
        )
    ui.render_kpi_cards(wallet_cards)

    return balances


def _render_statement_tab(
    all_accounts: list[dict],
    transactions: list[dict],
    transfers: list[dict],
) -> None:
    """Render per-wallet date-wise statement with running balance and exports."""
    acc_map = {a["id"]: a for a in all_accounts}
    acc_labels = {
        a["id"]: (
            f"{a['name']} ({a['account_type']})"
            + ("" if a.get("is_active", True) else " [Inactive]")
        )
        for a in all_accounts
    }

    selected_id = st.selectbox(
        "Select Wallet / वॉलेट चुनें",
        options=list(acc_map.keys()),
        format_func=lambda aid: acc_labels.get(aid, ""),
        key="wl_st_account_id",
    )
    account = acc_map[selected_id]

    f1, f2, f3 = st.columns([1.2, 1.2, 0.8])
    with f1:
        st_start = st.date_input(
            "From Date / से तारीख",
            format="DD/MM/YYYY",
            key="wl_st_start",
        )
    with f2:
        st_end = st.date_input(
            "To Date / तक तारीख",
            format="DD/MM/YYYY",
            key="wl_st_end",
        )
    with f3:
        st.write("")
        st.write("")
        ui.mark_next_button("clear")
        st.button(
            "Reset / रीसेट",
            on_click=_reset_statement_filters,
            width="stretch",
            key="wl_st_reset",
        )

    if st_start and st_end and st_start > st_end:
        st.error("'From Date' cannot be after 'To Date' / शुरू की तारीख अंत की तारीख से बड़ी नहीं हो सकती।")
        return

    rows, ignored_count = db.build_wallet_statement(
        account=account,
        transactions=transactions,
        transfers=transfers,
        start_date=st_start,
        end_date=st_end,
    )

    ob_date = db._parse_optional_date(account.get("opening_date"))
    if ignored_count > 0 and ob_date is not None:
        st.info(
            f"{ignored_count} older entry/transfer(s) dated before opening date "
            f"({ui.format_date_indian(ob_date)}) are excluded from this wallet's balance."
        )

    if not rows:
        st.info("No entries found for this wallet and date range. / कोई एंट्री नहीं मिली।")
        return

    display_df = pd.DataFrame(
        [
            {
                "Date / तारीख": (
                    ui.format_date_indian(r["entry_date"]) if r["entry_date"] else "-"
                ),
                "Type / विवरण": r["entry_type"],
                "In (+) / आया": ui.format_inr(r["credit"]) if r["credit"] > 0 else "-",
                "Out (-) / गया": ui.format_inr(r["debit"]) if r["debit"] > 0 else "-",
                "Balance / बैलेंस": ui.format_inr(r["running_balance"]),
                "Details / नोट्स": r["details"],
            }
            for r in rows
        ]
    )
    st.dataframe(
        ui.style_dataframe(display_df, direction_col="Type / विवरण"),
        width="stretch",
        hide_index=True,
    )

    export_df = pd.DataFrame(
        [
            {
                "Date": r["entry_date"],
                "Type": r["entry_type"],
                "In_INR": float(r["credit"]),
                "Out_INR": float(r["debit"]),
                "Running_Balance_INR": float(r["running_balance"]),
                "Details": r["details"],
            }
            for r in rows
        ]
    )
    safe_name = "".join(ch if ch.isalnum() else "_" for ch in account["name"]).strip("_") or "wallet"
    today_str = db.get_ist_today().isoformat()

    c_ex, c_csv = st.columns(2)
    with c_ex:
        st.download_button(
            label="Export Statement (Excel) / एक्सेल डाउनलोड",
            data=ui.build_excel_bytes({"Wallet_Statement": export_df}),
            file_name=f"paisa_hisaab_wallet_{safe_name}_{today_str}.xlsx",
            mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
            width="stretch",
        )
    with c_csv:
        st.download_button(
            label="Export Statement (CSV) / सीएसवी डाउनलोड",
            data=export_df.to_csv(index=False).encode("utf-8-sig"),
            file_name=f"paisa_hisaab_wallet_{safe_name}_{today_str}.csv",
            mime="text/csv",
            width="stretch",
        )


def _render_cash_check_tab(
    all_accounts: list[dict],
    transactions: list[dict],
    transfers: list[dict],
    as_of_date: date,
) -> None:
    """Render Cash Check / नकद मिलान (display-only comparison, no auto-entries)."""
    st.caption(
        "Compare actual money in hand against the app balance. Display only — "
        "no automatic entry is created. / हाथ में गिने हुए पैसे से मिलान करें (सिर्फ जांच के लिए)।"
    )

    acc_map = {a["id"]: a for a in all_accounts}
    selected_id = st.selectbox(
        "Wallet to Check / जांच के लिए वॉलेट चुनें",
        options=list(acc_map.keys()),
        format_func=lambda aid: f"{acc_map[aid]['name']} ({acc_map[aid]['account_type']})",
        key="wl_cc_account_id",
    )
    account = acc_map[selected_id]

    expected = db.compute_wallet_balance(
        account=account,
        transactions=transactions,
        transfers=transfers,
        as_of_date=as_of_date,
    )["balance"]

    actual_val = st.number_input(
        "Actual Amount Counted in Hand (Rs) / हाथ में असली रकम (₹)",
        step=10.0,
        value=None,
        format="%.2f",
        placeholder="Type counted amount...",
        key="wl_cc_actual",
    )

    if actual_val is None:
        st.metric(
            f"Expected Balance ({ui.format_date_indian(as_of_date)}) / ऐप के हिसाब से बैलेंस",
            ui.format_inr(expected),
        )
        return

    actual_dec = Decimal(str(actual_val)).quantize(Decimal("0.01"))
    diff = actual_dec - expected

    c1, c2, c3 = st.columns(3)
    c1.metric("Expected / ऐप बैलेंस", ui.format_inr(expected))
    c2.metric("Actual / गिना हुआ", ui.format_inr(actual_dec))
    c3.metric("Difference / अंतर", ui.format_inr(diff))

    if diff == Decimal("0.00"):
        st.success("Exact Match! / हिसाब बिल्कुल सही मिला है।")
    elif diff > 0:
        st.info(
            f"Actual is {ui.format_inr(diff)} MORE than expected. / "
            f"असली पैसा {ui.format_inr(diff)} ज़्यादा है।"
        )
    else:
        st.warning(
            f"Actual is {ui.format_inr(abs(diff))} LESS than expected. / "
            f"असली पैसा {ui.format_inr(abs(diff))} कम है।"
        )


def _render_opening_balance_tab(all_accounts: list[dict]) -> None:
    """Render Set Opening Balance form per wallet with clear cut-off warning."""
    st.warning(
        "**Important / जरूरी चेतावनी:** Setting an opening date means any entries "
        "dated **before** that date are ignored when calculating this wallet's balance.\n\n"
        "ओपनिंग तारीख सेट करने पर उस तारीख से **पहले** की एंट्री इस वॉलेट के बैलेंस में नहीं गिनी जाएंगी।"
    )

    acc_map = {a["id"]: a for a in all_accounts}
    selected_id = st.selectbox(
        "Select Wallet / वॉलेट चुनें",
        options=list(acc_map.keys()),
        format_func=lambda aid: f"{acc_map[aid]['name']} ({acc_map[aid]['account_type']})",
        key="wl_ob_account_id",
    )
    account = acc_map[selected_id]

    try:
        wallet_closed_dates = sorted(
            {
                d
                for dc in db.fetch_day_closes()
                if dc.get("status") == "Closed" and dc.get("wallet_id") == selected_id
                for d in (db._parse_optional_date(dc.get("close_date")),)
                if d is not None
            }
        )
    except Exception:
        wallet_closed_dates = []

    if wallet_closed_dates:
        ui.show_closed_day_error(
            wallet_closed_dates,
            extra_note="Changing opening balance or opening date affects these closed days.",
        )

    cur_ob = float(account.get("opening_balance") or 0.0)
    cur_date = db._parse_optional_date(account.get("opening_date"))

    new_ob = st.number_input(
        "Opening Balance (Rs) / ओपनिंग बैलेंस (₹)",
        value=cur_ob,
        step=100.0,
        format="%.2f",
        key=f"wl_ob_amt_{selected_id}",
    )

    use_cutoff = st.checkbox(
        "Use Opening Date cut-off (ignore entries before this date) / कट-ऑफ तारीख लगाएं",
        value=cur_date is not None,
        key=f"wl_ob_use_date_{selected_id}",
    )
    new_date: date | None = None
    if use_cutoff:
        new_date = st.date_input(
            "Opening Date / ओपनिंग तारीख",
            value=cur_date or db.get_ist_today(),
            format="DD/MM/YYYY",
            key=f"wl_ob_date_{selected_id}",
        )

    ui.mark_next_button("save")
    if st.button(
        "Save Opening Balance / ओपनिंग बैलेंस सेव करें",
        type="primary",
        width="stretch",
        key=f"wl_ob_save_{selected_id}",
    ):
        try:
            db.set_account_opening_balance(
                account_id=selected_id,
                opening_balance=new_ob,
                opening_date=new_date,
            )
            st.session_state["wl_flash_toast"] = "Opening balance updated! / अपडेट हो गया!"
            st.rerun()
        except Exception as exc:
            ui.show_friendly_error(exc, "Could not update opening balance")


def _render_manage_wallets_tab(all_accounts: list[dict]) -> None:
    """Render Add, Edit, Deactivate, and Delete (only when empty) wallet controls."""
    with st.container(border=True):
        st.subheader("Add New Wallet / नया वॉलेट जोड़ें")
        c1, c2, c3 = st.columns([2, 1.2, 1.3])
        with c1:
            new_name = st.text_input(
                "Wallet Name * / नाम",
                placeholder="e.g. HDFC Bank, GPay, Counter Cash",
                key="wl_new_name",
            )
        with c2:
            new_type = st.selectbox(
                "Type / प्रकार",
                options=list(db.ACCOUNT_TYPES),
                key="wl_new_type",
            )
        with c3:
            new_ob = st.number_input(
                "Opening Balance / शुरुआत",
                step=100.0,
                format="%.2f",
                key="wl_new_ob",
            )

        has_date = st.checkbox(
            "Set Opening Date cut-off / कट-ऑफ तारीख लगाएं",
            key="wl_new_has_date",
        )
        new_ob_date = None
        if has_date:
            new_ob_date = st.date_input(
                "Opening Date / तारीख",
                format="DD/MM/YYYY",
                key="wl_new_ob_date",
            )

        ui.mark_next_button("save")
        if st.button(
            "Add Wallet / वॉलेट जोड़ें",
            type="primary",
            width="stretch",
            key="wl_add_btn",
        ):
            try:
                created = db.create_account(
                    name=new_name,
                    account_type=new_type,
                    opening_balance=new_ob,
                    opening_date=new_ob_date,
                )
                st.session_state["wl_clear_new"] = True
                st.session_state["wl_flash_toast"] = f"Added wallet: {created['name']}"
                st.rerun()
            except Exception as exc:
                ui.show_friendly_error(exc, "Could not add wallet")

    st.divider()
    st.subheader("Edit, Deactivate or Delete Wallet / वॉलेट बदलें या हटाएँ")

    acc_map = {a["id"]: a for a in all_accounts}
    selected_id = st.selectbox(
        "Select Wallet / वॉलेट चुनें",
        options=list(acc_map.keys()),
        format_func=lambda aid: (
            f"{acc_map[aid]['name']} ({acc_map[aid]['account_type']})"
            + ("" if acc_map[aid].get("is_active", True) else " [Inactive]")
        ),
        key="wl_edit_select",
    )
    acc = acc_map[selected_id]

    ec1, ec2 = st.columns([2, 1])
    with ec1:
        edit_name = st.text_input(
            "Wallet Name * / नाम",
            value=acc["name"],
            key=f"wl_edit_{selected_id}_name",
        )
    with ec2:
        cur_type = acc.get("account_type", "Other")
        type_idx = (
            list(db.ACCOUNT_TYPES).index(cur_type)
            if cur_type in db.ACCOUNT_TYPES
            else 3
        )
        edit_type = st.selectbox(
            "Type / प्रकार",
            options=list(db.ACCOUNT_TYPES),
            index=type_idx,
            key=f"wl_edit_{selected_id}_type",
        )

    is_active_now = bool(acc.get("is_active", True))
    edit_active = st.checkbox(
        "Active (uncheck to deactivate) / सक्रिय",
        value=is_active_now,
        key=f"wl_edit_{selected_id}_active",
    )

    b1, b2, b3 = st.columns(3)
    with b1:
        ui.mark_next_button("save")
        if st.button(
            "Save Changes / सेव करें",
            type="primary",
            width="stretch",
            key=f"wl_edit_{selected_id}_save",
        ):
            try:
                db.update_account(
                    account_id=selected_id,
                    name=edit_name,
                    account_type=edit_type,
                    is_active=edit_active,
                )
                st.session_state["wl_flash_toast"] = "Wallet updated! / वॉलेट अपडेट हो गया!"
                st.rerun()
            except Exception as exc:
                ui.show_friendly_error(exc, "Could not update wallet")
    with b2:
        toggle_lbl = "Deactivate / निष्क्रिय करें" if is_active_now else "Activate / सक्रिय करें"
        if st.button(
            toggle_lbl,
            type="secondary",
            width="stretch",
            key=f"wl_edit_{selected_id}_toggle",
        ):
            try:
                db.set_account_active(selected_id, not is_active_now)
                st.session_state["wl_flash_toast"] = (
                    "Wallet deactivated." if is_active_now else "Wallet activated."
                )
                st.rerun()
            except Exception as exc:
                ui.show_friendly_error(exc, "Could not change wallet status")
    with b3:
        has_entries = db.wallet_has_entries(selected_id)
        ui.mark_next_button("delete")
        if st.button(
            "Delete Wallet / हटाएँ",
            type="secondary",
            disabled=has_entries,
            width="stretch",
            key=f"wl_edit_{selected_id}_del",
        ):
            try:
                db.delete_account(selected_id)
                st.session_state["wl_flash_toast"] = "Wallet deleted! / वॉलेट हटा दिया गया!"
                st.rerun()
            except Exception as exc:
                ui.show_friendly_error(exc, "Could not delete wallet")

    if has_entries:
        st.caption(
            "Delete is disabled because this wallet already has transactions or transfers. "
            "Deactivate it instead if you no longer use it."
        )


def main() -> None:
    if not ui.require_auth():
        st.stop()
    _apply_pending_resets()

    ui.render_page_header(
        title="Wallets / वॉलेट",
        subtitle="Cash, Bank, UPI & Other wallet balances, statements, and cash check",
        icon="👛",
        group="wallets_transfer",
    )

    try:
        all_accounts = db.fetch_accounts(active_only=False)
        transactions = db.fetch_transactions()
        transfers = db.fetch_transfers()
    except Exception as exc:
        ui.show_friendly_error(exc, "Could not load Wallets data")
        return

    if not all_accounts:
        st.warning(
            "No wallets found in `ph_accounts`. Please run `step3.sql` in Supabase SQL Editor first."
        )
        return

    active_accounts = [a for a in all_accounts if a.get("is_active", True)]

    as_of_date = st.date_input(
        "Balance as on / किस तारीख तक का बैलेंस",
        value=db.get_ist_today(),
        format="DD/MM/YYYY",
        key="wl_as_of_date",
    )

    _render_wallet_cards(
        active_accounts=active_accounts,
        transactions=transactions,
        transfers=transfers,
        as_of_date=as_of_date,
    )

    st.divider()
    tab_stmt, tab_check, tab_ob, tab_manage = st.tabs(
        [
            "Statement / स्टेटमेंट",
            "Cash Check / नकद मिलान",
            "Set Opening Balance / ओपनिंग बैलेंस",
            "Manage Wallets / वॉलेट संभालें",
        ]
    )

    with tab_stmt:
        _render_statement_tab(all_accounts, transactions, transfers)
    with tab_check:
        _render_cash_check_tab(all_accounts, transactions, transfers, as_of_date)
    with tab_ob:
        _render_opening_balance_tab(all_accounts)
    with tab_manage:
        _render_manage_wallets_tab(all_accounts)


main()
