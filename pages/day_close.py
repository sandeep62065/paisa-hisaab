"""Day Close / दिन का हिसाब — end-of-day cash count, date locking, reopen & audit log."""

from __future__ import annotations

from datetime import date
from decimal import Decimal

import pandas as pd
import streamlit as st

import db
import ui


def _reset_history_filters_callback() -> None:
    """Reset Day Close history filters via callback before widgets render."""
    st.session_state["dc_f_month"] = "All"
    st.session_state["dc_f_only_diff"] = False


def _apply_pending_resets() -> None:
    """Initialize and apply Day Close session_state resets before widgets instantiate."""
    if st.session_state.get("dc_flash_toast"):
        st.toast(st.session_state.pop("dc_flash_toast"), icon="✅")

    today_ist = db.get_ist_today()
    st.session_state.setdefault("dc_date", today_ist)
    st.session_state.setdefault("dc_wallet_id", "")
    st.session_state.setdefault("dc_actual_cash", 0.0)
    st.session_state.setdefault("dc_remarks", "")
    st.session_state.setdefault("dc_close_confirm", False)
    st.session_state.setdefault("dc_reopen_reason", "")
    st.session_state.setdefault("dc_reopen_confirm", False)
    st.session_state.setdefault("dc_clear_close_form", False)
    st.session_state.setdefault("dc_clear_reopen_form", False)

    st.session_state.setdefault("dc_f_month", "All")
    st.session_state.setdefault("dc_f_only_diff", False)

    if st.session_state.get("dc_clear_close_form"):
        st.session_state["dc_actual_cash"] = 0.0
        st.session_state["dc_remarks"] = ""
        st.session_state["dc_close_confirm"] = False
        st.session_state["dc_clear_close_form"] = False

    if st.session_state.get("dc_clear_reopen_form"):
        st.session_state["dc_reopen_reason"] = ""
        st.session_state["dc_reopen_confirm"] = False
        st.session_state["dc_clear_reopen_form"] = False


def _pick_default_cash_wallet_id(cash_wallets: list[dict]) -> str:
    """Prefer 'Cash / नकद', then first active Cash wallet."""
    for w in cash_wallets:
        if w.get("name") == db.DEFAULT_WALLET_NAMES_BY_TYPE.get("Cash"):
            return w["id"]
    return cash_wallets[0]["id"] if cash_wallets else ""


def _render_closed_day_panel(
    existing_close: dict,
    chosen_date: date,
    day_closes: list[dict],
) -> None:
    """Render read-only closed figures and the Reopen form with stale warning."""
    badge = ui.render_status_badge("Closed")
    st.markdown(
        f'<div style="margin-bottom:8px;">{badge} '
        f'<span style="font-weight:700;color:var(--ph-text);">{ui.esc(ui.format_date_indian(chosen_date))}</span></div>',
        unsafe_allow_html=True,
    )
    st.success(
        f"**{ui.format_date_indian(chosen_date)} is CLOSED / यह दिन बंद (लॉक) है।**\n\n"
        "Entries, edits, deletions, transfers, and Nikasi settlements on this date are locked. / "
        "इस तारीख में नई एंट्री, बदलाव, डिलीट या ट्रांसफर लॉक हैं।"
    )

    diff_dec = Decimal(str(existing_close.get("difference") or 0)).quantize(Decimal("0.01"))
    ui.render_kpi_cards(
        [
            {"label": "Opening Cash / ओपनिंग", "value": ui.format_inr(existing_close.get("opening_cash")), "tone": "blue"},
            {"label": "Expected Cash / संभावित नकद", "value": ui.format_inr(existing_close.get("expected_cash")), "tone": "teal"},
            {"label": "Actual Counted / गिना नकद", "value": ui.format_inr(existing_close.get("actual_cash")), "tone": "in"},
            {"label": "Difference / अंतर", "value": ui.format_inr(diff_dec), "tone": "in" if diff_dec == 0 else "out"},
        ]
    )
    ui.render_kpi_cards(
        [
            {"label": "Day In / आया", "value": ui.format_inr(existing_close.get("total_in")), "tone": "in"},
            {"label": "Day Out / गया", "value": ui.format_inr(existing_close.get("total_out")), "tone": "out"},
            {"label": "Transfer In / आया ट्रांसफर", "value": ui.format_inr(existing_close.get("transfers_in")), "tone": "teal"},
            {"label": "Transfer Out / गया ट्रांसफर", "value": ui.format_inr(existing_close.get("transfers_out")), "tone": "warning"},
        ]
    )

    st.caption(
        f"Wallet: **{existing_close.get('wallet_name', 'Cash')}** | "
        f"Remarks / टिप्पणी: **{existing_close.get('remarks') or '-'}**"
    )

    st.divider()
    with st.container(border=True):
        st.subheader("Reopen This Day / इस दिन को फिर से खोलें")

        later_closed = db.find_later_closed_dates(chosen_date, day_closes)
        if later_closed:
            later_str = ", ".join(d.strftime("%d-%m-%Y") for d in later_closed)
            st.warning(
                "Changing this day can make the saved opening cash of later closed days wrong. "
                "Re-check them after you close this day again.\n\n"
                f"**Later still-Closed dates / बाद की बंद तारीखें ({len(later_closed)}):** {later_str}\n\n"
                "इस तारीख में बदलाव करने से बाद के बंद दिनों का ओपनिंग कैश बदल सकता है — "
                "दोबारा बंद करने के बाद नीचे History में Re-check ज़रूर देखें।"
            )

        reason = st.text_input(
            "Reason for reopening (min 5 characters) * / फिर से खोलने का कारण *",
            placeholder="e.g. Missed a cash bill from notebook...",
            key="dc_reopen_reason",
        )
        confirm = st.checkbox(
            "I confirm I want to reopen this closed date / मैं इस बंद तारीख को फिर से खोलने की पुष्टि करता हूँ",
            key="dc_reopen_confirm",
        )
        if st.button(
            "Reopen Day / दिन फिर से खोलें",
            type="secondary",
            width="stretch",
            key="dc_reopen_btn",
        ):
            if not confirm:
                st.error(
                    "Please tick the confirmation checkbox first. / कृपया पुष्टि वाला बॉक्स टिक करें।"
                )
            elif len((reason or "").strip()) < 5:
                st.error(
                    "Please enter a reason of at least 5 characters. / कम से कम 5 अक्षरों का कारण लिखें।"
                )
            else:
                try:
                    db.reopen_day(
                        close_date=chosen_date,
                        reason=reason,
                        existing_closes=day_closes,
                    )
                    st.session_state["dc_clear_reopen_form"] = True
                    st.session_state["dc_flash_toast"] = (
                        f"Reopened {ui.format_date_indian(chosen_date)} / तारीख फिर से खोल दी गई।"
                    )
                    st.rerun()
                except Exception as exc:
                    ui.show_friendly_error(exc, "Could not reopen day")


def _render_open_day_panel(
    chosen_date: date,
    today_ist: date,
    wallet: dict,
    existing_close: dict | None,
    day_closes: list[dict],
    all_txs: list[dict],
    all_transfers: list[dict],
) -> None:
    """Render live Day Close preview, difference indicator, warnings, and Close button."""
    opening_date = db._parse_optional_date(wallet.get("opening_date"))
    is_future = chosen_date > today_ist
    is_before_opening = opening_date is not None and chosen_date < opening_date

    if is_future:
        st.error(
            f"Close date ({ui.format_date_indian(chosen_date)}) cannot be in the future. / "
            "भविष्य की तारीख बंद नहीं की जा सकती।"
        )
    if is_before_opening:
        st.error(
            "This date is before the wallet's opening date, nothing to close. / "
            f"यह तारीख वॉलेट की ओपनिंग तारीख ({ui.format_date_indian(opening_date)}) से पहले की है, बंद करने के लिए कुछ नहीं है।"
        )

    if existing_close and existing_close.get("status") == "Reopened":
        st.info(
            f"This date was previously **Reopened**. You can make edits and close it again. / "
            "यह तारीख पहले फिर से खोली गई थी — सुधार के बाद इसे दोबारा बंद कर सकते हैं।"
        )

    if not is_before_opening and not is_future:
        unclosed_earlier = db.get_unclosed_earlier_dates(
            close_date=chosen_date,
            wallet=wallet,
            day_closes=day_closes,
            transactions=all_txs,
            transfers=all_transfers,
        )
        if unclosed_earlier:
            preview_dates = ", ".join(d.strftime("%d-%m-%Y") for d in unclosed_earlier[:15])
            more_note = (
                f" (+{len(unclosed_earlier) - 15} more)" if len(unclosed_earlier) > 15 else ""
            )
            st.warning(
                f"Earlier unclosed date(s) found ({len(unclosed_earlier)}): **{preview_dates}{more_note}**. "
                "You can still close this day if needed. / "
                "पहले की कुछ तारीखें अभी बंद नहीं हैं, फिर भी आप यह दिन बंद कर सकते हैं।"
            )

    preview = db.compute_day_close_preview(
        close_date=chosen_date,
        wallet=wallet,
        transactions=all_txs,
        transfers=all_transfers,
    )

    with st.container(border=True):
        st.subheader(
            f"Cash Calculation Preview / हिसाब — {ui.format_date_indian(chosen_date)}"
        )
        st.caption(
            f"Wallet: **{wallet['name']}** | Old dues (ph_opening_balances) never affect cash close."
        )
        ui.render_kpi_cards(
            [
                {"label": "Opening Cash (Prev Day) / ओपनिंग", "value": ui.format_inr(preview["opening_cash"]), "tone": "blue"},
                {"label": "Today In / आज आया (+)", "value": ui.format_inr(preview["total_in"]), "tone": "in"},
                {"label": "Today Out / आज गया (-)", "value": ui.format_inr(preview["total_out"]), "tone": "out"},
                {"label": "Transfers In (+)", "value": ui.format_inr(preview["transfers_in"]), "tone": "teal"},
                {"label": "Transfers Out (-)", "value": ui.format_inr(preview["transfers_out"]), "tone": "warning"},
                {"label": "Expected Cash / संभावित नकद", "value": ui.format_inr(preview["expected_cash"]), "tone": "purple"},
            ]
        )

    st.write("")
    with st.container(border=True):
        st.subheader("Close This Day / दिन बंद करें")
        actual_val = st.number_input(
            "Actual Counted Cash (Rs) * / गल्ले में गिना गया नकद (₹) *",
            min_value=0.0,
            step=100.0,
            format="%.2f",
            key="dc_actual_cash",
        )
        actual_dec = Decimal(str(actual_val or 0)).quantize(Decimal("0.01"))
        diff_dec = (actual_dec - preview["expected_cash"]).quantize(Decimal("0.01"))

        if diff_dec == Decimal("0.00"):
            st.success(
                "Difference / अंतर: **Rs 0** — Counted cash matches expected cash! / मिलान बिल्कुल सही है।"
            )
        elif diff_dec > Decimal("0.00"):
            st.warning(
                f"Difference / अंतर: **+{ui.format_inr(diff_dec)}** (Extra cash in till / गल्ले में ज़्यादा नकद) — "
                "Remarks required below. / नीचे कारण लिखना जरूरी है।"
            )
        else:
            st.error(
                f"Difference / अंतर: **-{ui.format_inr(abs(diff_dec))}** (Short cash in till / गल्ले में कम नकद) — "
                "Remarks required below. / नीचे कारण लिखना जरूरी है।"
            )

        remarks = st.text_input(
            "Remarks / Reason / टिप्पणी"
            + (" *" if diff_dec != Decimal("0.00") else " (Optional)"),
            placeholder=(
                "Required when there is a difference..."
                if diff_dec != Decimal("0.00")
                else "Optional note..."
            ),
            key="dc_remarks",
        )
        confirm_close = st.checkbox(
            "I confirm the counted cash is correct and want to close this day / "
            "मैं पुष्टि करता हूँ कि गिना गया नकद सही है और दिन बंद करना चाहता हूँ",
            key="dc_close_confirm",
        )

        ui.mark_next_button("save")
        if st.button(
            "Close this day / आज का दिन बंद करें",
            type="primary",
            width="stretch",
            disabled=is_before_opening or is_future,
            key="dc_close_btn",
        ):
            if not confirm_close:
                st.error(
                    "Please tick the confirmation checkbox before closing. / "
                    "बंद करने से पहले पुष्टि वाला बॉक्स टिक करें।"
                )
            elif diff_dec != Decimal("0.00") and not (remarks or "").strip():
                st.error(
                    "Remarks are required when actual cash differs from expected cash. / "
                    "अंतर होने पर कारण / टिप्पणी लिखना ज़रूरी है।"
                )
            else:
                try:
                    db.close_day(
                        close_date=chosen_date,
                        wallet_id=wallet["id"],
                        actual_cash=actual_dec,
                        remarks=remarks,
                        wallets=[wallet],
                        existing_closes=day_closes,
                        transactions=all_txs,
                        transfers=all_transfers,
                        today_ist=today_ist,
                    )
                    st.session_state["dc_clear_close_form"] = True
                    st.session_state["dc_flash_toast"] = (
                        f"Day closed: {ui.format_date_indian(chosen_date)} / दिन बंद हो गया।"
                    )
                    st.rerun()
                except Exception as exc:
                    ui.show_friendly_error(exc, "Could not close day")


def _render_history_and_logs(
    day_closes: list[dict],
    logs: list[dict],
    all_accounts: list[dict],
    all_txs: list[dict],
    all_transfers: list[dict],
    today_ist: date,
) -> None:
    """Render Day Close History with Re-check column, filters, exports & audit log."""
    st.subheader("Day Close History / बंद दिनों का इतिहास")

    if not day_closes:
        st.info("No day closes recorded yet. / अभी तक कोई दिन बंद नहीं किया गया है।")
    else:
        months = sorted(
            {str(r.get("close_date", ""))[:7] for r in day_closes if r.get("close_date")},
            reverse=True,
        )
        month_opts = ["All"] + months

        f1, f2, f3 = st.columns([1.4, 1.4, 0.8])
        with f1:
            if st.session_state.get("dc_f_month") not in month_opts:
                st.session_state["dc_f_month"] = "All"
            sel_month = st.selectbox(
                "Month / महीना",
                options=month_opts,
                format_func=lambda m: "All Months / सभी महीने" if m == "All" else m,
                key="dc_f_month",
            )
        with f2:
            st.write("")
            only_diff = st.checkbox(
                "Only with difference / केवल अंतर वाले",
                key="dc_f_only_diff",
            )
        with f3:
            st.write("")
            ui.mark_next_button("clear")
            st.button(
                "Reset / रीसेट",
                on_click=_reset_history_filters_callback,
                width="stretch",
                key="dc_f_reset",
            )

        filtered: list[dict] = []
        for r in day_closes:
            cdate_str = str(r.get("close_date", ""))[:10]
            if sel_month != "All" and not cdate_str.startswith(sel_month):
                continue
            diff_val = Decimal(str(r.get("difference") or 0)).quantize(Decimal("0.01"))
            if only_diff and diff_val == Decimal("0.00"):
                continue
            filtered.append(r)

        recheck_map = db.recheck_closed_days(
            day_closes=filtered,
            accounts=all_accounts,
            transactions=all_txs,
            transfers=all_transfers,
        )

        total_diff = sum(
            (Decimal(str(r.get("difference") or 0)).quantize(Decimal("0.01")) for r in filtered),
            Decimal("0.00"),
        )
        diff_prefix = "+" if total_diff > 0 else ("-" if total_diff < 0 else "")
        ui.render_kpi_cards(
            [
                {"label": "Rows Shown / कुल दिन", "value": str(len(filtered)), "tone": "blue"},
                {
                    "label": "Total Difference (Filtered) / कुल अंतर",
                    "value": f"{diff_prefix}{ui.format_inr(abs(total_diff))}",
                    "tone": "in" if total_diff == 0 else "out",
                },
            ]
        )

        if not filtered:
            st.info("No rows match the selected filters. / चुने गए फ़िल्टर में कोई रिकॉर्ड नहीं मिला।")
        else:
            display_rows = []
            export_rows = []
            changed_count = 0

            for r in filtered:
                cdate_str = str(r.get("close_date", ""))[:10]
                rc = recheck_map.get(cdate_str, {"recheck_status": "-"})
                rc_status = rc.get("recheck_status", "-")
                if rc_status == "CHANGED":
                    changed_count += 1
                    new_exp = rc.get("recomputed_expected_cash")
                    rc_display = f"CHANGED (Now {ui.format_inr(new_exp)})"
                else:
                    rc_display = rc_status

                diff_val = Decimal(str(r.get("difference") or 0)).quantize(Decimal("0.01"))
                diff_disp = (
                    f"+{ui.format_inr(diff_val)}"
                    if diff_val > 0
                    else (f"-{ui.format_inr(abs(diff_val))}" if diff_val < 0 else "Rs 0")
                )

                display_rows.append(
                    {
                        "Date / तारीख": ui.format_date_indian(cdate_str),
                        "Wallet": r.get("wallet_name", ""),
                        "Opening": ui.format_inr(r.get("opening_cash")),
                        "Expected": ui.format_inr(r.get("expected_cash")),
                        "Actual": ui.format_inr(r.get("actual_cash")),
                        "Difference": diff_disp,
                        "Status": r.get("status", ""),
                        "Re-check / दोबारा जाँच": rc_display,
                        "Remarks": r.get("remarks") or "-",
                    }
                )
                export_rows.append(
                    {
                        "Close_Date": cdate_str,
                        "Wallet": r.get("wallet_name", ""),
                        "Opening_Cash": float(r.get("opening_cash") or 0),
                        "Total_In": float(r.get("total_in") or 0),
                        "Total_Out": float(r.get("total_out") or 0),
                        "Transfers_In": float(r.get("transfers_in") or 0),
                        "Transfers_Out": float(r.get("transfers_out") or 0),
                        "Expected_Cash": float(r.get("expected_cash") or 0),
                        "Actual_Cash": float(r.get("actual_cash") or 0),
                        "Difference": float(diff_val),
                        "Status": r.get("status", ""),
                        "Recheck": rc_display,
                        "Remarks": r.get("remarks") or "",
                    }
                )

            if changed_count > 0:
                st.warning(
                    f"**{changed_count} Closed day(s)** show **CHANGED** on Re-check — "
                    "an earlier day's change shifted their expected cash. Reopen and re-close those dates to update saved figures."
                )

            st.dataframe(
                ui.style_dataframe(pd.DataFrame(display_rows), status_col="Status"),
                width="stretch",
                hide_index=True,
            )

            exp_df = pd.DataFrame(export_rows)
            today_str = today_ist.isoformat()
            ex1, ex2 = st.columns(2)
            with ex1:
                st.download_button(
                    label="Export History to Excel / एक्सेल",
                    data=ui.build_excel_bytes({"Day_Close_History": exp_df}),
                    file_name=f"paisa_hisaab_day_close_{today_str}.xlsx",
                    mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                    width="stretch",
                    key="dc_export_xlsx",
                )
            with ex2:
                st.download_button(
                    label="Export History to CSV / CSV डाउनलोड",
                    data=exp_df.to_csv(index=False).encode("utf-8-sig"),
                    file_name=f"paisa_hisaab_day_close_{today_str}.csv",
                    mime="text/csv",
                    width="stretch",
                    key="dc_export_csv",
                )

    st.divider()
    with st.expander(f"Audit Log / बंद व खोलने का लॉग ({len(logs)})", expanded=False):
        st.caption(
            "Append-only history of every Close and Reopen action (cannot be edited or deleted). / "
            "हर दिन बंद और दोबारा खोलने का स्थायी रिकॉर्ड।"
        )
        if not logs:
            st.info("No log entries yet.")
        else:
            log_df = pd.DataFrame(
                [
                    {
                        "Date / तारीख": ui.format_date_indian(lg.get("close_date")),
                        "Action": lg.get("action", ""),
                        "Expected": ui.format_inr(lg.get("expected_cash")),
                        "Actual": ui.format_inr(lg.get("actual_cash")),
                        "Difference": ui.format_inr(lg.get("difference")),
                        "Reason / Remarks": lg.get("reason") or "-",
                        "Recorded At": str(lg.get("created_at", ""))[:19].replace("T", " "),
                    }
                    for lg in logs
                ]
            )
            st.dataframe(log_df, width="stretch", hide_index=True)


def main() -> None:
    if not ui.require_auth():
        st.stop()
    _apply_pending_resets()

    ui.render_page_header(
        title="Day Close / दिन का हिसाब",
        subtitle="Count cash at day-end, lock that date against accidental edits, or reopen with a reason",
        icon="🔒",
        group="day_close",
    )

    today_ist = db.get_ist_today()

    try:
        all_accounts = db.fetch_accounts(active_only=False)
        day_closes = db.fetch_day_closes()
        all_txs = db.fetch_transactions()
        all_transfers = db.fetch_transfers()
        logs = db.fetch_day_close_logs()
    except Exception as exc:
        ui.show_friendly_error(exc, "Could not load Day Close data")
        return

    cash_wallets = [
        a for a in all_accounts
        if a.get("account_type") == "Cash" and a.get("is_active", True)
    ]
    if not cash_wallets:
        st.warning(
            "No active Cash wallet found. Please add or activate a Cash wallet on Wallets first."
        )
        return

    cash_ids = [w["id"] for w in cash_wallets]
    if st.session_state.get("dc_wallet_id") not in cash_ids:
        st.session_state["dc_wallet_id"] = _pick_default_cash_wallet_id(cash_wallets)

    top1, top2 = st.columns(2)
    with top1:
        chosen_date = st.date_input(
            "Select Date / तारीख चुनें",
            format="DD/MM/YYYY",
            key="dc_date",
        )
    with top2:
        cash_labels = {w["id"]: w["name"] for w in cash_wallets}
        chosen_wallet_id = st.selectbox(
            "Cash Wallet / नकद वॉलेट",
            options=cash_ids,
            format_func=lambda wid: cash_labels.get(wid, ""),
            key="dc_wallet_id",
        )

    wallet_map = {w["id"]: w for w in cash_wallets}
    wallet = wallet_map[chosen_wallet_id]

    existing_close = next(
        (
            r for r in day_closes
            if db._parse_optional_date(r.get("close_date")) == chosen_date
        ),
        None,
    )

    if existing_close and existing_close.get("status") == "Closed":
        _render_closed_day_panel(existing_close, chosen_date, day_closes)
    else:
        _render_open_day_panel(
            chosen_date=chosen_date,
            today_ist=today_ist,
            wallet=wallet,
            existing_close=existing_close,
            day_closes=day_closes,
            all_txs=all_txs,
            all_transfers=all_transfers,
        )

    st.divider()
    _render_history_and_logs(
        day_closes=day_closes,
        logs=logs,
        all_accounts=all_accounts,
        all_txs=all_txs,
        all_transfers=all_transfers,
        today_ist=today_ist,
    )


if __name__ == "__main__":
    main()
else:
    main()
