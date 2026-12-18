"""Main entry point for Paisa Hisaab / पैसा हिसाब Streamlit application."""

from __future__ import annotations

import streamlit as st

import db
import ui

st.set_page_config(
    page_title="Paisa Hisaab / पैसा हिसाब",
    page_icon="📒",
    layout="wide",
    initial_sidebar_state="auto",
)

ui.enforce_inactivity_timeout()

if not st.session_state.get("auth_logged_in"):
    ui.apply_base_styles()

    def _login_page() -> None:
        ui.require_auth()

    login_pg = st.navigation(
        [st.Page(_login_page, title="Login / लॉगिन")],
        position="hidden",
    )
    login_pg.run()
    st.stop()

with st.sidebar:
    st.markdown(
        '<div style="padding:4px 2px 6px 2px;">'
        '<div style="font-size:1.35rem;font-weight:800;letter-spacing:-0.01em;">📒 Paisa Hisaab</div>'
        '<div style="font-size:0.84rem;opacity:0.9;">पैसा हिसाब — Personal &amp; Business</div>'
        "</div>",
        unsafe_allow_html=True,
    )
    st.divider()

pages = {
    "Entry": [
        st.Page(
            "pages/quick_entry.py",
            title="Quick Entry / तेज़ एंट्री",
            icon="⚡",
            default=True,
        ),
        st.Page(
            "pages/transactions.py",
            title="Transactions / सभी एंट्री",
            icon="📒",
        ),
    ],
    "Khata & Nikasi": [
        st.Page(
            "pages/khata.py",
            title="Khata / उधार खाता",
            icon="📖",
        ),
        st.Page(
            "pages/counter_nikasi.py",
            title="Counter Nikasi / काउंटर निकासी",
            icon="🏧",
        ),
    ],
    "Wallets & Transfer": [
        st.Page(
            "pages/wallets.py",
            title="Wallets / वॉलेट",
            icon="👛",
        ),
        st.Page(
            "pages/transfer.py",
            title="Transfer / ट्रांसफर",
            icon="🔁",
        ),
    ],
    "Day Close": [
        st.Page(
            "pages/day_close.py",
            title="Day Close / दिन का हिसाब",
            icon="🔒",
        ),
    ],
    "Import & Backup": [
        st.Page(
            "pages/import_data.py",
            title="Import / इम्पोर्ट",
            icon="📥",
        ),
        st.Page(
            "pages/backup.py",
            title="Backup / बैकअप",
            icon="💾",
        ),
    ]
    + (
        [
            st.Page(
                "pages/restore.py",
                title="Restore / बैकअप से वापसी",
                icon="♻️",
            )
        ]
        if db.is_restore_enabled()
        else []
    ),
    "Master Data": [
        st.Page(
            "pages/people.py",
            title="People / लोग",
            icon="👥",
        ),
        st.Page(
            "pages/categories.py",
            title="Categories / श्रेणियाँ",
            icon="🏷️",
        ),
    ],
}

with st.sidebar:
    st.divider()
    st.button(
        "Logout / लॉगआउट",
        on_click=ui.logout_callback,
        width="stretch",
    )

pg = st.navigation(pages)
ui.apply_base_styles()
pg.run()
