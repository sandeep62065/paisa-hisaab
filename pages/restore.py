"""Restore / बैकअप से वापसी — validate, atomic restore (empty DB only), and verify."""

from __future__ import annotations

import pandas as pd
import streamlit as st

import db
import ui


def _init_restore_state() -> None:
    """Initialize and clear Restore form keys safely before widgets instantiate."""
    if st.session_state.get("rst_flash_toast"):
        st.toast(st.session_state.pop("rst_flash_toast"), icon="✅")

    st.session_state.setdefault("rst_confirm_word", "")
    st.session_state.setdefault("rst_password", "")
    st.session_state.setdefault("rst_clear_form", False)
    st.session_state.setdefault("rst_in_progress", False)
    st.session_state.setdefault("rst_last_verify", None)

    if st.session_state.get("rst_clear_form"):
        st.session_state["rst_confirm_word"] = ""
        st.session_state["rst_password"] = ""
        st.session_state["rst_clear_form"] = False


def _render_verification_report(ver: dict) -> None:
    """Render Step 3 automatic post-restore verification table (never claims success on mismatch)."""
    st.divider()
    st.subheader("Step 3: Automatic Verification / रिस्टोर के बाद जाँच")
    if ver.get("ok"):
        st.success(
            "Verification PASSED: All table counts, wallet balances, Total In/Out, "
            "Counter Nikasi statuses, and closed dates match the backup! / "
            "जाँच सफल: पूरा डेटा और बैलेंस बैकअप से 100% मेल खाते हैं!"
        )
    else:
        st.error(
            "Verification FAILED: One or more restored checks do not match the backup! "
            "Please review the FAIL rows below before entering any new data. / "
            "जाँच विफल: कुछ आंकड़े बैकअप से मेल नहीं खा रहे हैं!"
        )

    rows = [
        [
            {"text": c["check"], "tone": "bold"},
            {"text": c["expected"]},
            {"text": c["actual"]},
            {"text": c["status"], "tone": "badge"},
        ]
        for c in ver.get("checks", [])
    ]
    ui.render_styled_table(
        headers=["Check / जाँच", "Expected / बैकअप", "Restored DB / डेटाबेस", "Result"],
        rows=rows,
    )


def main() -> None:
    if not ui.require_auth():
        st.stop()

    if not db.is_restore_enabled():
        st.error(
            "Restore is disabled by default. Set `ENABLE_RESTORE = \"true\"` in `st.secrets` "
            "(or environment variable) only when you need to restore, then turn it off again. / "
            "रिस्टोर डिफ़ॉल्ट रूप से बंद है।"
        )
        st.stop()

    _init_restore_state()

    ui.render_page_header(
        title="Restore / बैकअप से वापसी",
        subtitle="Validate a JSON backup, restore on an empty database, and verify every figure",
        icon="♻️",
        group="import_backup",
    )

    st.info(
        "**How Restore works / रिस्टोर कैसे काम करता है:**\n"
        f"- Safe single-operation limit: **{db.RESTORE_MAX_BYTES / (1024 * 1024):.1f} MB** and **{db.RESTORE_MAX_TOTAL_ROWS:,} total rows**.\n"
        "- Runs **all-or-nothing** inside one database transaction: if anything fails or times out, PostgreSQL rolls back everything cleanly and **nothing is saved or deleted**.\n"
        "- Only works on an **empty database** (or untouched default categories/wallets from `schema.sql`)."
    )

    last_ver = st.session_state.get("rst_last_verify")
    if last_ver:
        _render_verification_report(last_ver)

    uploaded = st.file_uploader(
        "Upload Full JSON Backup (.json) / JSON बैकअप फ़ाइल अपलोड करें",
        type=["json"],
        key="rst_upload",
    )

    if uploaded is None:
        return

    raw_bytes = uploaded.getvalue()
    val = db.validate_backup_payload(raw_bytes)

    st.divider()
    st.subheader("Step 1: Validate Backup File / बैकअप फ़ाइल की जाँच")

    size_kb = val["file_size_bytes"] / 1024
    size_label = (
        f"{val['file_size_bytes'] / (1024 * 1024):.2f} MB"
        if val["file_size_bytes"] >= 1024 * 1024
        else f"{size_kb:.1f} KB"
    )
    ui.render_kpi_cards(
        [
            {
                "label": "File Size / फ़ाइल साइज़",
                "value": size_label,
                "tone": "teal" if val["file_size_bytes"] <= db.RESTORE_MAX_BYTES else "out",
                "subtext": f"Limit: {db.RESTORE_MAX_BYTES / (1024 * 1024):.1f} MB",
            },
            {
                "label": "Total Rows / कुल एंट्री",
                "value": f"{val['total_rows']:,}",
                "tone": "teal" if val["total_rows"] <= db.RESTORE_MAX_TOTAL_ROWS else "out",
                "subtext": f"Limit: {db.RESTORE_MAX_TOTAL_ROWS:,} rows",
            },
            {
                "label": "Manifest / मैनिफ़ेस्ट",
                "value": "Present" if val["has_manifest"] else "Legacy (None)",
                "tone": "blue" if val["has_manifest"] else "warning",
            },
            {
                "label": "Validation / जाँच",
                "value": "PASS" if val["ok"] else "FAIL",
                "tone": "in" if val["ok"] else "out",
            },
        ]
    )

    for w in val["warnings"]:
        st.warning(w)

    if val.get("manifest"):
        m = val["manifest"]
        st.caption(
            f"Manifest Created (IST): **{m.get('created_at_ist', '-')}** | "
            f"Version: **{m.get('format_version', '-')}** | "
            f"Total In: **{ui.format_inr(m.get('total_in'))}** | "
            f"Total Out: **{ui.format_inr(m.get('total_out'))}**"
        )

    if val["row_counts"]:
        count_rows = [
            [{"text": tname, "tone": "bold"}, {"text": str(val["row_counts"].get(tname, 0))}]
            for tname in db.BACKUP_TABLE_ORDER
        ]
        ui.render_styled_table(
            headers=["Table / टेबल", "Backup Row Count / पंक्तियाँ"],
            rows=count_rows,
            totals_row=[{"text": "Total Rows"}, {"text": str(val["total_rows"])}],
        )

    check_rows = [
        [
            {"text": c["check"], "tone": "bold"},
            {"text": c["status"], "tone": "badge"},
            {"text": c["detail"]},
        ]
        for c in val["checks"]
    ]
    ui.render_styled_table(
        headers=["Validation Rule / नियम", "Status", "Details / विवरण"],
        rows=check_rows,
    )

    if not val["ok"]:
        st.error(
            "Validation FAILED. Fix the issues above before restoring (nothing was written to the database). / "
            "बैकअप फ़ाइल में त्रुटि है — डेटाबेस में कुछ भी सेव नहीं किया गया।"
        )
        return

    st.success("Step 1 Validation PASSED! / बैकअप फ़ाइल पूरी तरह सही है।")

    st.divider()
    st.subheader("Step 2: Restore into Empty Database / खाली डेटाबेस में रिस्टोर करें")

    try:
        empty_ok, empty_msg, live_counts = db.check_restore_target_empty()
    except Exception as exc:
        ui.show_friendly_error(exc, "Could not inspect target database")
        return

    if not empty_ok:
        st.error(empty_msg)
        non_zero = [f"{k}: {v}" for k, v in live_counts.items() if v > 0]
        if non_zero:
            st.caption("Current database rows: " + ", ".join(non_zero))
        return

    st.success(empty_msg)

    is_locked, lock_msg = ui.get_login_lock_message()
    if is_locked and lock_msg:
        st.error(lock_msg)
        return

    with st.container(border=True):
        st.warning(
            "To restore all 10 tables with their original IDs, type **RESTORE** and re-enter your App Password. / "
            "रिस्टोर शुरू करने के लिए नीचे **RESTORE** लिखें और ऐप पासवर्ड दोबारा डालें।"
        )
        confirm_word = st.text_input(
            "Type RESTORE to confirm * / पुष्टि के लिए RESTORE लिखें *",
            key="rst_confirm_word",
            placeholder="RESTORE",
        )
        entered_pw = st.text_input(
            "Re-enter App Password * / ऐप पासवर्ड दोबारा डालें *",
            type="password",
            key="rst_password",
            placeholder="Enter password / पासवर्ड डालें",
        )

        ui.mark_next_button("save")
        clicked = st.button(
            "Restore All Data Now / पूरा डेटा वापस लाएँ",
            type="primary",
            width="stretch",
            disabled=bool(st.session_state.get("rst_in_progress", False)),
            key="rst_submit_btn",
        )

    if clicked:
        if st.session_state.get("rst_in_progress"):
            st.warning("Restore already running. Please wait. / रिस्टोर पहले से चल रहा है।")
            return

        if confirm_word.strip() != "RESTORE":
            st.error("Please type RESTORE in all capital letters to confirm. / पुष्टि के लिए बड़े अक्षरों में RESTORE लिखें।")
            return

        ok_pw, pw_err = ui.verify_app_password(entered_pw)
        if not ok_pw:
            if pw_err:
                st.error(pw_err)
            return

        st.session_state["rst_in_progress"] = True
        try:
            db.restore_backup_json(val["payload"], raw_bytes_len=len(raw_bytes))
            ver = db.verify_restored_database(val)
            st.session_state["rst_last_verify"] = ver
            st.session_state["rst_clear_form"] = True
            if ver.get("ok"):
                st.session_state["rst_flash_toast"] = (
                    "Restore & verification completed! / रिस्टोर और जाँच सफल रही!"
                )
            st.rerun()
        except Exception as exc:
            ui.show_friendly_error(exc, "Restore failed (rolled back cleanly)")
        finally:
            st.session_state["rst_in_progress"] = False


main()
