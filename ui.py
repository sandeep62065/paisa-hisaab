"""Shared UI styling, Indian Rupee formatting, Excel builder, and login gate."""

from __future__ import annotations

import hmac
import html
import io
import math
import threading
import time
from datetime import date, datetime
from decimal import Decimal, InvalidOperation
from typing import Any

import pandas as pd
import streamlit as st

import db

MAX_LOGIN_ATTEMPTS = 5
LOCKOUT_SECONDS = 300
ESCALATING_LOCKOUT_SECONDS: tuple[int, ...] = (300, 600, 1800)  # Cap at 30m (5, 10, 30)
FAILURE_RESET_INACTIVITY_SECONDS = 3600  # Reset failure counter after 60 min with no failure
INACTIVITY_TIMEOUT_SECONDS = 3600  # 60 minutes

# ---------------------------------------------------------------------------
# THEME — Change DEFAULT_THEME / THEMES["Official Navy"] below to customize colors.
# ---------------------------------------------------------------------------
DEFAULT_THEME: str = "Official Navy"

REQUIRED_THEME_KEYS: tuple[str, ...] = (
    "is_dark",
    "bg_start",
    "bg_end",
    "panel_bg",
    "container_bg",
    "tint_panel",
    "text_dark",
    "text_muted",
    "border_light",
    "sidebar_start",
    "sidebar_end",
    "sidebar_text",
    "sidebar_section_text",
    "sidebar_active_border",
    "primary",
    "accent",
    "bright_blue",
    "orange",
    "purple",
    "yellow",
    "in_green",
    "out_red",
    "warning",
    "success",
    "table_header_bg",
    "table_header_text",
    "table_zebra",
    "table_hover",
    "table_total_bg",
    "table_total_text",
    "tab_list_bg",
    "tab_active_bg",
    "tab_active_text",
    "expander_header_bg",
    "expander_header_text",
    "input_bg",
    "input_text",
    "input_border",
    "header_gradients",
    "badges",
)

_LIGHT_BADGES: dict[str, tuple[str, str, str]] = {
    "pending": ("#FFF7ED", "#C2410C", "#F97316"),
    "partly settled": ("#FEF9C3", "#854D0E", "#FACC15"),
    "settled": ("#CCFBF1", "#115E59", "#0D9488"),
    "closed": ("#CCFBF1", "#115E59", "#0D9488"),
    "reopened": ("#FFF7ED", "#C2410C", "#F97316"),
    "error": ("#FEE2E2", "#B91C1C", "#DC2626"),
    "possible duplicate": ("#FEF9C3", "#854D0E", "#FACC15"),
    "ok": ("#DCFCE7", "#166534", "#16A34A"),
    "changed": ("#FEE2E2", "#B91C1C", "#DC2626"),
    "active": ("#DCFCE7", "#166534", "#16A34A"),
    "inactive": ("#F1F5F9", "#475569", "#94A3B8"),
    "imported": ("#DBEAFE", "#1E40AF", "#3B82F6"),
    "undone": ("#F1F5F9", "#475569", "#94A3B8"),
}

THEMES: dict[str, dict[str, Any]] = {
    "Official Navy": {
        "is_dark": False,
        "bg_start": "#F8FAFC",
        "bg_end": "#EEF2F7",
        "panel_bg": "#FFFFFF",
        "container_bg": "#FFFFFF",
        "tint_panel": "#F8FAFC",
        "text_dark": "#0F172A",
        "text_muted": "#475569",
        "border_light": "#CBD5E1",
        "sidebar_start": "#0F294A",
        "sidebar_end": "#1E3A5F",
        "sidebar_text": "#FFFFFF",
        "sidebar_section_text": "#BFDBFE",
        "sidebar_active_border": "#F59E0B",
        "primary": "#0F294A",
        "accent": "#2563EB",
        "bright_blue": "#335C81",
        "orange": "#D97706",
        "purple": "#475569",
        "yellow": "#F59E0B",
        "in_green": "#15803D",
        "out_red": "#B91C1C",
        "warning": "#D97706",
        "success": "#0F766E",
        "table_header_bg": "#0F294A",
        "table_header_text": "#FFFFFF",
        "table_zebra": "#F8FAFC",
        "table_hover": "#EFF6FF",
        "table_total_bg": "#E2E8F0",
        "table_total_text": "#0F294A",
        "tab_list_bg": "#F1F5F9",
        "tab_active_bg": "#0F294A",
        "tab_active_text": "#FFFFFF",
        "expander_header_bg": "#F1F5F9",
        "expander_header_text": "#0F294A",
        "input_bg": "#FFFFFF",
        "input_text": "#0F172A",
        "input_border": "#94A3B8",
        "header_gradients": {
            "entry": ("#0F294A", "#1E3A5F"),
            "khata_nikasi": ("#1E3A5F", "#335C81"),
            "wallets_transfer": ("#0F294A", "#2563EB"),
            "day_close": ("#0B1F3A", "#1E3A5F"),
            "import_backup": ("#1E3A5F", "#0F294A"),
            "master": ("#335C81", "#0F294A"),
        },
        "badges": _LIGHT_BADGES,
    },
}

# ---------------------------------------------------------------------------
# STYLE — Change DEFAULT_STYLE / STYLES["Modern Cards"] below to customize layout.
# ---------------------------------------------------------------------------
DEFAULT_STYLE: str = "Modern Cards"

REQUIRED_STYLE_KEYS: tuple[str, ...] = (
    "font_family",
    "heading_font_family",
    "number_font_family",
    "base_font_size",
    "heading_scale",
    "heading_style",
    "radius_panel",
    "radius_card",
    "radius_button",
    "radius_input",
    "card_mode",
    "header_mode",
    "container_padding",
    "block_gap",
    "table_mode",
    "table_cell_pad",
    "table_font_size",
    "button_height",
    "button_font_size",
    "toggle_height",
    "nav_position",
)

STYLES: dict[str, dict[str, Any]] = {
    "Modern Cards": {
        "font_family": '-apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, sans-serif',
        "heading_font_family": '-apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, sans-serif',
        "number_font_family": '-apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, sans-serif',
        "base_font_size": "15px",
        "heading_scale": "1.45rem",
        "heading_style": "modern",
        "radius_panel": "18px",
        "radius_card": "12px",
        "radius_button": "10px",
        "radius_input": "8px",
        "card_mode": "shadow",
        "header_mode": "gradient-banner",
        "container_padding": "1.4rem 1.75rem 2.5rem",
        "block_gap": "0.9rem",
        "table_mode": "zebra",
        "table_cell_pad": "9px 12px",
        "table_font_size": "0.92rem",
        "button_height": "46px",
        "button_font_size": "0.98rem",
        "toggle_height": "56px",
        "nav_position": "sidebar",
    },
}

# Backward-compatible reference to the default palette
_DEF = THEMES[DEFAULT_THEME]
PALETTE: dict[str, str] = {
    "primary_blue": _DEF["primary"],
    "teal": _DEF["accent"],
    "bright_blue": _DEF["bright_blue"],
    "orange": _DEF["orange"],
    "purple": _DEF["purple"],
    "yellow": _DEF["yellow"],
    "in_green": _DEF["in_green"],
    "out_red": _DEF["out_red"],
    "pending_orange": _DEF["warning"],
    "settled_teal": _DEF["success"],
    "bg_start": _DEF["bg_start"],
    "bg_end": _DEF["bg_end"],
    "panel_bg": _DEF["panel_bg"],
    "tint_panel": _DEF["tint_panel"],
    "text_dark": _DEF["text_dark"],
    "text_muted": _DEF["text_muted"],
    "border_light": _DEF["border_light"],
}

PAGE_GROUP_GRADIENTS: dict[str, tuple[str, str]] = _DEF["header_gradients"]
_STATUS_BADGE_MAP: dict[str, tuple[str, str, str]] = _DEF["badges"]

STYLED_TABLE_ROW_LIMIT = 200


def get_active_theme_name() -> str:
    """Return the active default theme name."""
    return DEFAULT_THEME


def get_active_theme() -> dict[str, Any]:
    """Return the active theme dictionary."""
    return THEMES[DEFAULT_THEME]


def get_active_style_name() -> str:
    """Return the active default style name."""
    return DEFAULT_STYLE


def get_active_style() -> dict[str, Any]:
    """Return the active style dictionary."""
    return STYLES[DEFAULT_STYLE]


def format_inr(amount: Any) -> str:
    """Format a number in Indian digit grouping, e.g. Rs 1,25,000."""
    if amount is None or amount == "":
        return "Rs 0"
    try:
        dec = Decimal(str(amount)).quantize(Decimal("0.01"))
    except (InvalidOperation, ValueError, TypeError):
        return "Rs 0"

    sign = "-" if dec < 0 else ""
    dec = abs(dec)

    whole_str, frac_str = f"{dec:.2f}".split(".")
    if len(whole_str) <= 3:
        grouped = whole_str
    else:
        last_three = whole_str[-3:]
        rest = whole_str[:-3]
        pairs: list[str] = []
        while len(rest) > 2:
            pairs.append(rest[-2:])
            rest = rest[:-2]
        if rest:
            pairs.append(rest)
        grouped = ",".join(reversed(pairs)) + "," + last_three

    if frac_str == "00":
        return f"{sign}Rs {grouped}"
    return f"{sign}Rs {grouped}.{frac_str}"


def format_date_indian(value: Any) -> str:
    """Format ISO date string or date object as DD-MM-YYYY."""
    if isinstance(value, datetime):
        return value.strftime("%d-%m-%Y")
    if isinstance(value, date):
        return value.strftime("%d-%m-%Y")
    if isinstance(value, str) and value.strip():
        try:
            return date.fromisoformat(value.strip()[:10]).strftime("%d-%m-%Y")
        except ValueError:
            return value
    return ""


def esc(value: Any) -> str:
    """HTML-escape any DB or user-supplied text before placing into HTML."""
    return html.escape("" if value is None else str(value), quote=True)


def apply_base_styles() -> None:
    """Apply Official Navy + Modern Cards CSS styling across the application."""
    t = get_active_theme()
    s = get_active_style()

    css = f"""
        <style>
        :root {{
            --ph-primary: {t['primary']};
            --ph-teal: {t['accent']};
            --ph-bright-blue: {t['bright_blue']};
            --ph-orange: {t['orange']};
            --ph-purple: {t['purple']};
            --ph-yellow: {t['yellow']};
            --ph-in: {t['in_green']};
            --ph-out: {t['out_red']};
            --ph-warning: {t['warning']};
            --ph-success: {t['success']};
            --ph-bg-start: {t['bg_start']};
            --ph-bg-end: {t['bg_end']};
            --ph-panel: {t['panel_bg']};
            --ph-tint: {t['tint_panel']};
            --ph-text: {t['text_dark']};
            --ph-muted: {t['text_muted']};
            --ph-border: {t['border_light']};
        }}

        @keyframes phFadeIn {{
            from {{ opacity: 0; transform: translateY(4px); }}
            to {{ opacity: 1; transform: translateY(0); }}
        }}

        header[data-testid="stHeader"] {{
            background: transparent !important;
        }}

        .stApp {{
            background: linear-gradient(135deg, var(--ph-bg-start) 0%, var(--ph-bg-end) 100%);
            color: var(--ph-text);
            font-family: {s['font_family']};
            font-size: {s['base_font_size']};
        }}
        .stApp h1, .stApp h2, .stApp h3, .stApp h4 {{
            font-family: {s['heading_font_family']};
        }}

        .block-container {{
            background: {t['container_bg']};
            border-radius: {s['radius_panel']};
            padding: {s['container_padding']};
            margin-top: 0.75rem;
            margin-bottom: 1.5rem;
            max-width: 1020px;
            box-shadow: 0 6px 26px rgba(15, 23, 42, 0.08);
            border: 1px solid var(--ph-border);
            animation: phFadeIn 0.2s ease-out;
        }}
        div[data-testid="stVerticalBlock"] {{
            gap: {s['block_gap']};
        }}

        /* Sidebar gradient & crisp white navigation */
        section[data-testid="stSidebar"] {{
            background: linear-gradient(180deg, {t['sidebar_start']} 0%, {t['sidebar_end']} 100%) !important;
            color: {t['sidebar_text']} !important;
            font-family: {s['font_family']} !important;
        }}
        section[data-testid="stSidebar"] * {{
            color: {t['sidebar_text']} !important;
        }}
        section[data-testid="stSidebar"] [data-testid="stSidebarNav"] a {{
            border-radius: 10px;
            margin: 2px 6px;
            padding: 6px 10px;
            transition: background 0.15s ease;
        }}
        section[data-testid="stSidebar"] [data-testid="stSidebarNav"] a:hover {{
            background: rgba(255, 255, 255, 0.16) !important;
        }}
        section[data-testid="stSidebar"] [data-testid="stSidebarNav"] a[aria-current="page"] {{
            background: rgba(255, 255, 255, 0.26) !important;
            border-left: 4px solid {t['sidebar_active_border']};
            font-weight: 700 !important;
        }}
        section[data-testid="stSidebar"] [data-testid="stNavSectionHeader"] {{
            color: {t['sidebar_section_text']} !important;
            font-weight: 700 !important;
            font-size: 0.78rem !important;
            text-transform: uppercase;
            letter-spacing: 0.05em;
            margin-top: 8px;
        }}
        section[data-testid="stSidebar"] div.stButton > button {{
            background: rgba(255, 255, 255, 0.15) !important;
            color: #FFFFFF !important;
            border: 1px solid rgba(255, 255, 255, 0.45) !important;
        }}
        section[data-testid="stSidebar"] div.stButton > button:hover {{
            background: rgba(220, 38, 38, 0.85) !important;
            border-color: #FFFFFF !important;
        }}

        /* Page Header banner */
        .ph-page-header {{
            border-radius: {s['radius_panel']};
            padding: 1rem 1.25rem;
            margin-bottom: {s['block_gap']};
            color: #FFFFFF;
            box-shadow: 0 4px 16px rgba(15, 23, 42, 0.18);
            display: flex;
            align-items: center;
            gap: 14px;
        }}
        .ph-page-header-icon {{
            font-size: 2rem;
            line-height: 1;
            background: rgba(255, 255, 255, 0.18);
            width: 52px;
            height: 52px;
            border-radius: {s['radius_card']};
            display: flex;
            align-items: center;
            justify-content: center;
            flex-shrink: 0;
        }}
        .ph-page-header-title {{
            font-size: {s['heading_scale']};
            font-family: {s['heading_font_family']} !important;
            font-weight: 700;
            margin: 0;
            color: #FFFFFF !important;
            line-height: 1.2;
        }}
        .ph-page-header-sub {{
            font-size: 0.9rem;
            margin: 3px 0 0 0;
            color: rgba(255, 255, 255, 0.92) !important;
        }}

        /* Rounded tinted panels for forms & containers */
        div[data-testid="stForm"],
        div[data-testid="stVerticalBlockBorderWrapper"] {{
            background-color: var(--ph-tint);
            border: 1px solid var(--ph-border);
            border-top: 4px solid var(--ph-primary);
            border-radius: {s['radius_card']};
            padding: 0.9rem 1rem;
        }}

        /* Inputs */
        div[data-baseweb="input"] > div,
        div[data-baseweb="select"] > div,
        div[data-baseweb="base-input"] > div {{
            border-radius: {s['radius_input']} !important;
        }}

        /* KPI & Wallet Cards */
        .ph-kpi-grid {{
            display: grid;
            grid-template-columns: repeat(auto-fit, minmax(175px, 1fr));
            gap: 12px;
            margin: 6px 0 12px 0;
        }}
        .ph-kpi-card {{
            background: {t['panel_bg']};
            border: 1px solid var(--ph-border);
            border-left: 5px solid var(--ph-primary);
            border-radius: {s['radius_card']};
            padding: 12px 14px;
            box-shadow: 0 2px 10px rgba(15, 23, 42, 0.06);
        }}
        .ph-kpi-label {{
            font-size: 0.82rem;
            font-weight: 600;
            color: var(--ph-muted);
            margin-bottom: 4px;
        }}
        .ph-kpi-value {{
            font-size: 1.32rem;
            font-family: {s['number_font_family']};
            font-variant-numeric: tabular-nums;
            font-weight: 700;
            color: var(--ph-text);
            line-height: 1.25;
        }}
        .ph-kpi-sub {{
            font-size: 0.78rem;
            color: var(--ph-muted);
            margin-top: 4px;
        }}

        /* Default Streamlit metric fallback styling */
        div[data-testid="stMetric"] {{
            background-color: {t['panel_bg']};
            border: 1px solid var(--ph-border);
            border-left: 5px solid var(--ph-primary);
            border-radius: {s['radius_card']};
            padding: 12px 14px;
            box-shadow: 0 2px 10px rgba(15, 23, 42, 0.06);
        }}

        /* Tabs & Expanders */
        div[data-baseweb="tab-list"] {{
            background: {t['tab_list_bg']};
            border-radius: {s['radius_card']};
            padding: 4px;
            gap: 4px;
        }}
        button[data-baseweb="tab"] {{
            border-radius: {s['radius_button']} !important;
            font-weight: 600 !important;
            color: var(--ph-text) !important;
            padding: 8px 14px !important;
        }}
        button[data-baseweb="tab"][aria-selected="true"] {{
            background: {t['tab_active_bg']} !important;
            color: {t['tab_active_text']} !important;
        }}
        details[data-testid="stExpander"] {{
            border-radius: {s['radius_card']} !important;
            border: 1px solid var(--ph-border) !important;
            background: var(--ph-panel) !important;
            overflow: hidden;
        }}
        details[data-testid="stExpander"] > summary {{
            background: {t['expander_header_bg']} !important;
            color: {t['expander_header_text']} !important;
            font-weight: 600 !important;
            padding: 10px 14px !important;
        }}

        /* Base Buttons */
        div.stButton > button,
        div.stDownloadButton > button,
        div[data-testid="stFormSubmitButton"] > button {{
            min-height: {s['button_height']};
            font-size: {s['button_font_size']};
            font-weight: 600;
            border-radius: {s['radius_button']};
            transition: transform 0.12s ease, box-shadow 0.15s ease, filter 0.15s ease;
        }}
        div.stButton > button:hover:not(:disabled),
        div.stDownloadButton > button:hover:not(:disabled),
        div[data-testid="stFormSubmitButton"] > button:hover:not(:disabled) {{
            transform: translateY(-1px);
            box-shadow: 0 4px 12px rgba(15, 23, 42, 0.14);
        }}

        /* Semantic Buttons via hidden marker siblings */
        div.element-container:has(.ph-btn-marker),
        div[data-testid="stElementContainer"]:has(.ph-btn-marker) {{
            margin: 0 !important;
            padding: 0 !important;
            height: 0 !important;
            min-height: 0 !important;
            overflow: hidden;
        }}
        div[data-testid="stElementContainer"]:has(.ph-btn-save) + div[data-testid="stElementContainer"] button,
        div.element-container:has(.ph-btn-save) + div.element-container button {{
            background-color: var(--ph-in) !important;
            border-color: var(--ph-in) !important;
            color: #FFFFFF !important;
        }}
        div[data-testid="stElementContainer"]:has(.ph-btn-delete) + div[data-testid="stElementContainer"] button,
        div.element-container:has(.ph-btn-delete) + div.element-container button {{
            background-color: var(--ph-out) !important;
            border-color: var(--ph-out) !important;
            color: #FFFFFF !important;
        }}
        div[data-testid="stElementContainer"]:has(.ph-btn-export) + div[data-testid="stElementContainer"] button,
        div.element-container:has(.ph-btn-export) + div.element-container button,
        div.stDownloadButton > button {{
            background-color: var(--ph-orange) !important;
            border-color: var(--ph-orange) !important;
            color: #FFFFFF !important;
        }}
        div[data-testid="stElementContainer"]:has(.ph-btn-clear) + div[data-testid="stElementContainer"] button,
        div.element-container:has(.ph-btn-clear) + div.element-container button {{
            background-color: #FFFFFF !important;
            border: 2px solid #94A3B8 !important;
            color: #334155 !important;
        }}
        div[data-testid="stElementContainer"]:has(.ph-btn-in-active) + div[data-testid="stElementContainer"] button,
        div.element-container:has(.ph-btn-in-active) + div.element-container button {{
            background-color: var(--ph-in) !important;
            border: 2px solid var(--ph-in) !important;
            color: #FFFFFF !important;
            min-height: {s['toggle_height']} !important;
            font-size: 1.05rem !important;
        }}
        div[data-testid="stElementContainer"]:has(.ph-btn-in-idle) + div[data-testid="stElementContainer"] button,
        div.element-container:has(.ph-btn-in-idle) + div.element-container button {{
            background-color: #ECFDF5 !important;
            border: 2px solid var(--ph-in) !important;
            color: #15803D !important;
            min-height: {s['toggle_height']} !important;
            font-size: 1.05rem !important;
        }}
        div[data-testid="stElementContainer"]:has(.ph-btn-out-active) + div[data-testid="stElementContainer"] button,
        div.element-container:has(.ph-btn-out-active) + div.element-container button {{
            background-color: var(--ph-out) !important;
            border: 2px solid var(--ph-out) !important;
            color: #FFFFFF !important;
            min-height: {s['toggle_height']} !important;
            font-size: 1.05rem !important;
        }}
        div[data-testid="stElementContainer"]:has(.ph-btn-out-idle) + div[data-testid="stElementContainer"] button,
        div.element-container:has(.ph-btn-out-idle) + div.element-container button {{
            background-color: #FEF2F2 !important;
            border: 2px solid var(--ph-out) !important;
            color: #B91C1C !important;
            min-height: {s['toggle_height']} !important;
            font-size: 1.05rem !important;
        }}

        /* Read-only Styled Summary Table (<200 rows) */
        .ph-table-scroll {{
            width: 100%;
            overflow-x: auto;
            border-radius: {s['radius_card']};
            border: 1px solid var(--ph-border);
            box-shadow: 0 2px 10px rgba(15, 23, 42, 0.06);
            margin: 6px 0 14px 0;
            background: {t['panel_bg']};
        }}
        table.ph-table {{
            width: 100%;
            border-collapse: collapse;
            font-size: {s['table_font_size']};
            color: var(--ph-text);
        }}
        table.ph-table thead th {{
            background: {t['table_header_bg']};
            color: {t['table_header_text']};
            text-align: left;
            padding: {s['table_cell_pad']};
            font-weight: 700;
            white-space: nowrap;
        }}
        table.ph-table tbody tr:nth-child(even) {{
            background: {t['table_zebra']};
        }}
        table.ph-table tbody tr:hover {{
            background: {t['table_hover']};
        }}
        table.ph-table td {{
            padding: {s['table_cell_pad']};
            border-top: 1px solid var(--ph-border);
            vertical-align: middle;
        }}
        table.ph-table tr.ph-total-row td {{
            background: {t['table_total_bg']} !important;
            font-weight: 700;
            border-top: 2px solid var(--ph-primary);
            color: {t['table_total_text']} !important;
        }}
        .ph-amt-in {{
            color: var(--ph-in) !important;
            font-weight: 700;
            white-space: nowrap;
        }}
        .ph-amt-out {{
            color: var(--ph-out) !important;
            font-weight: 700;
            white-space: nowrap;
        }}
        .ph-badge {{
            display: inline-block;
            padding: 3px 10px;
            border-radius: 999px;
            font-size: 0.78rem;
            font-weight: 700;
            white-space: nowrap;
        }}

        /* Login Hero Card */
        .ph-login-hero {{
            background: linear-gradient(135deg, {t['sidebar_start']} 0%, {t['sidebar_end']} 100%);
            color: #FFFFFF;
            border-radius: 16px;
            padding: 1.5rem 1.4rem;
            text-align: center;
            margin: 0.5rem auto 1rem auto;
            max-width: 520px;
            box-shadow: 0 8px 24px rgba(15, 23, 42, 0.22);
        }}
        .ph-login-hero h1 {{
            margin: 0;
            font-size: 1.75rem;
            color: #FFFFFF !important;
        }}
        .ph-login-hero p {{
            margin: 6px 0 0 0;
            color: rgba(255, 255, 255, 0.9) !important;
            font-size: 0.92rem;
        }}

        /* Mobile responsiveness */
        @media (max-width: 640px) {{
            .block-container {{
                padding: 0.95rem 0.85rem 2rem;
                border-radius: 12px;
                margin-top: 0.25rem;
            }}
            div[data-testid="stHorizontalBlock"] {{
                flex-direction: column !important;
                gap: 0.55rem !important;
            }}
            div[data-testid="stHorizontalBlock"] > div[data-testid="stColumn"] {{
                width: 100% !important;
                flex: 1 1 100% !important;
            }}
            .ph-page-header {{
                padding: 0.85rem 1rem;
            }}
            .ph-page-header-title {{
                font-size: 1.2rem;
            }}
            div.stButton > button,
            div.stDownloadButton > button {{
                min-height: 50px;
            }}
        }}
        </style>
    """
    st.markdown(css, unsafe_allow_html=True)


def mark_next_button(kind: str) -> None:
    """Attach a zero-height hidden marker so the next button gets its semantic color."""
    allowed = {
        "save",
        "delete",
        "export",
        "clear",
        "in-active",
        "in-idle",
        "out-active",
        "out-idle",
    }
    cls = f"ph-btn-{kind}" if kind in allowed else "ph-btn-clear"
    st.markdown(f'<span class="ph-btn-marker {cls}"></span>', unsafe_allow_html=True)


def render_page_header(
    title: str,
    subtitle: str = "",
    icon: str = "📒",
    group: str = "entry",
) -> None:
    """Render colored gradient page header banner."""
    t = get_active_theme()
    grads = t["header_gradients"]
    c1, c2 = grads.get(group, grads["entry"])

    sub_html = f'<p class="ph-page-header-sub">{esc(subtitle)}</p>' if subtitle else ""
    st.markdown(
        f"""
        <div class="ph-page-header" style="background: linear-gradient(135deg, {c1} 0%, {c2} 100%);">
            <div class="ph-page-header-icon">{esc(icon)}</div>
            <div>
                <h1 class="ph-page-header-title">{esc(title)}</h1>
                {sub_html}
            </div>
        </div>
        """,
        unsafe_allow_html=True,
    )


def render_status_badge(label: str) -> str:
    """Return an HTML-escaped colored status pill styled for the active theme."""
    t = get_active_theme()
    key = (label or "").strip().lower()
    badges = t["badges"]
    bg, fg, border = badges.get(key, ("#F1F5F9", "#334155", "#CBD5E1"))
    return (
        f'<span class="ph-badge" style="background:{bg};color:{fg};border:1px solid {border};">'
        f"{esc(label)}</span>"
    )


def render_kpi_cards(cards: list[dict[str, Any]]) -> None:
    """Render rounded KPI cards with soft shadow and active-theme colored left border."""
    if not cards:
        return
    t = get_active_theme()
    tone_borders = {
        "in": t["in_green"],
        "out": t["out_red"],
        "teal": t["success"],
        "warning": t["warning"],
        "blue": t["primary"],
        "bright_blue": t["bright_blue"],
        "purple": t["purple"],
        "yellow": t["yellow"],
    }
    parts: list[str] = ['<div class="ph-kpi-grid">']
    for card in cards:
        tone = card.get("tone", "blue")
        border_col = tone_borders.get(tone, t["primary"])
        val_color = t["text_dark"]
        if tone == "in":
            val_color = t["in_green"]
        elif tone == "out":
            val_color = t["out_red"]
        elif tone == "teal":
            val_color = t["success"]
        elif tone == "warning":
            val_color = t["warning"]
        sub = card.get("subtext")
        sub_html = f'<div class="ph-kpi-sub">{esc(sub)}</div>' if sub else ""
        parts.append(
            f'<div class="ph-kpi-card" style="background:{t["panel_bg"]};border-color:{t["border_light"]};border-left-color:{border_col};">'
            f'<div class="ph-kpi-label" style="color:{t["text_muted"]};">{esc(card.get("label", ""))}</div>'
            f'<div class="ph-kpi-value" style="color:{val_color};">{esc(card.get("value", ""))}</div>'
            f"{sub_html}"
            "</div>"
        )
    parts.append("</div>")
    st.markdown("".join(parts), unsafe_allow_html=True)


def render_styled_table(
    headers: list[str],
    rows: list[list[dict[str, Any]]],
    totals_row: list[dict[str, Any]] | None = None,
) -> None:
    """Render a read-only HTML summary table (< 200 rows) with strict html.escape on every cell.

    Automatically falls back to st.dataframe if rows >= 200 so big tables remain fast.
    Each cell dict has {'text': ..., 'tone': optional ('in'|'out'|'badge'|'bold')}.
    """
    if not rows:
        return

    if len(rows) >= STYLED_TABLE_ROW_LIMIT:
        flat_records = [
            {headers[i]: (cell.get("text", "") if i < len(row) else "") for i, cell in enumerate(row)}
            for row in rows
        ]
        st.dataframe(pd.DataFrame(flat_records), width="stretch", hide_index=True)
        return

    def _cell_html(cell: dict[str, Any]) -> str:
        raw_txt = cell.get("text", "")
        tone = cell.get("tone", "")
        if tone == "badge":
            return f"<td>{render_status_badge(str(raw_txt))}</td>"
        if tone == "in":
            return f'<td class="ph-amt-in">{esc(raw_txt)}</td>'
        if tone == "out":
            return f'<td class="ph-amt-out">{esc(raw_txt)}</td>'
        if tone == "bold":
            return f"<td><strong>{esc(raw_txt)}</strong></td>"
        return f"<td>{esc(raw_txt)}</td>"

    html_parts: list[str] = ['<div class="ph-table-scroll"><table class="ph-table"><thead><tr>']
    for h in headers:
        html_parts.append(f"<th>{esc(h)}</th>")
    html_parts.append("</tr></thead><tbody>")

    for row in rows:
        html_parts.append("<tr>")
        for cell in row:
            html_parts.append(_cell_html(cell))
        html_parts.append("</tr>")

    if totals_row:
        html_parts.append('<tr class="ph-total-row">')
        for cell in totals_row:
            html_parts.append(f"<td>{esc(cell.get('text', ''))}</td>")
        html_parts.append("</tr>")

    html_parts.append("</tbody></table></div>")
    st.markdown("".join(html_parts), unsafe_allow_html=True)


def style_dataframe(
    df: pd.DataFrame,
    direction_col: str | None = None,
    status_col: str | None = None,
) -> pd.DataFrame | Any:
    """Apply lightweight Styler colors to st.dataframe when rows < 200; keep big tables fast."""
    if df.empty or len(df) >= STYLED_TABLE_ROW_LIMIT:
        return df

    light_theme = get_active_theme()
    styler = df.style

    if direction_col and direction_col in df.columns:
        def _dir_style(val: Any) -> str:
            s = str(val).strip()
            if s.startswith("In") or s == "आया":
                return f"color: {light_theme['in_green']}; font-weight: 700;"
            if s.startswith("Out") or s == "गया":
                return f"color: {light_theme['out_red']}; font-weight: 700;"
            return ""
        styler = styler.map(_dir_style, subset=[direction_col])

    if status_col and status_col in df.columns:
        badges = _LIGHT_BADGES
        def _status_style(val: Any) -> str:
            key = str(val).strip().lower()
            if key in badges:
                bg, fg, _ = badges[key]
                return f"background-color: {bg}; color: {fg}; font-weight: 700;"
            if "changed" in key:
                bg, fg, _ = badges["changed"]
                return f"background-color: {bg}; color: {fg}; font-weight: 700;"
            return ""
        styler = styler.map(_status_style, subset=[status_col])

    return styler


@st.cache_resource
def _get_global_auth_state() -> dict[str, Any]:
    """Return process-wide login failure & lockout tracker shared across browser sessions."""
    return {
        "lock": threading.Lock(),
        "failed_attempts": 0,
        "lockout_stage": 0,
        "lockout_until": 0.0,
        "last_failed_at": 0.0,
    }


def reset_global_auth_state() -> None:
    """Reset process-wide failed attempts and escalating lockout state."""
    state = _get_global_auth_state()
    with state["lock"]:
        state["failed_attempts"] = 0
        state["lockout_stage"] = 0
        state["lockout_until"] = 0.0
        state["last_failed_at"] = 0.0


def _maybe_expire_and_reset_failures_locked(global_state: dict[str, Any], now: float) -> float:
    """Expire elapsed locks and reset failure counters after 60 minutes without failed attempts."""
    lockout_until = float(global_state["lockout_until"])
    if lockout_until > 0 and now >= lockout_until:
        global_state["lockout_until"] = 0.0
        lockout_until = 0.0

    last_failed = float(global_state.get("last_failed_at") or 0.0)
    if (
        lockout_until <= now
        and last_failed > 0
        and (now - last_failed) > FAILURE_RESET_INACTIVITY_SECONDS
    ):
        global_state["failed_attempts"] = 0
        global_state["lockout_stage"] = 0
        global_state["last_failed_at"] = 0.0

    st.session_state["auth_lockout_until"] = lockout_until
    st.session_state["auth_failed_attempts"] = int(global_state["failed_attempts"])
    return lockout_until


def get_login_lock_message() -> tuple[bool, str | None]:
    """Return (is_locked, bilingual_message) from the shared server-wide auth state."""
    global_state = _get_global_auth_state()
    now = time.time()
    with global_state["lock"]:
        lockout_until = _maybe_expire_and_reset_failures_locked(global_state, now)

    if lockout_until > now:
        remaining = math.ceil(lockout_until - now)
        en_rem, hi_rem = _format_duration_bilingual(remaining)
        return (
            True,
            f"Too many wrong password attempts. All logins are locked for {en_rem}. Please wait before trying again. / "
            f"बहुत ज़्यादा बार गलत पासवर्ड डाला गया। सभी लॉगिन {hi_rem} के लिए लॉक हैं।",
        )
    return False, None


def verify_app_password(entered: str) -> tuple[bool, str | None]:
    """Single shared constant-time password verifier used by Login and Restore.

    Uses hmac.compare_digest, never logs the entered password, enforces global
    escalating lockouts (5, 10, 30 min cap), and resets failures after 60 min quiet
    or upon a successful match.
    """
    try:
        expected_password = db.get_app_password()
    except db.ConfigError as exc:
        return False, str(exc)

    global_state = _get_global_auth_state()
    now = time.time()

    with global_state["lock"]:
        lockout_until = _maybe_expire_and_reset_failures_locked(global_state, now)
        if lockout_until > now:
            remaining = math.ceil(lockout_until - now)
            en_rem, hi_rem = _format_duration_bilingual(remaining)
            return (
                False,
                f"Too many wrong password attempts. All logins are locked for {en_rem}. / "
                f"बहुत ज़्यादा बार गलत पासवर्ड डाला गया। सभी लॉगिन {hi_rem} के लिए लॉक हैं।",
            )

        if hmac.compare_digest(entered or "", expected_password):
            global_state["failed_attempts"] = 0
            global_state["lockout_stage"] = 0
            global_state["lockout_until"] = 0.0
            global_state["last_failed_at"] = 0.0
            st.session_state["auth_failed_attempts"] = 0
            st.session_state["auth_lockout_until"] = 0.0
            return True, None

        global_state["last_failed_at"] = now
        stage = int(global_state["lockout_stage"])
        if stage > 0:
            dur = ESCALATING_LOCKOUT_SECONDS[min(stage, len(ESCALATING_LOCKOUT_SECONDS) - 1)]
            global_state["lockout_until"] = now + dur
            global_state["lockout_stage"] = min(stage + 1, len(ESCALATING_LOCKOUT_SECONDS) - 1)
            global_state["failed_attempts"] = MAX_LOGIN_ATTEMPTS
            st.session_state["auth_failed_attempts"] = MAX_LOGIN_ATTEMPTS
            st.session_state["auth_lockout_until"] = global_state["lockout_until"]
            en_dur, hi_dur = _format_duration_bilingual(dur)
            return (
                False,
                f"Wrong password again. All logins locked for {en_dur}. / "
                f"फिर से गलत पासवर्ड। सभी लॉगिन {hi_dur} के लिए लॉक हैं।",
            )

        attempts = int(global_state["failed_attempts"]) + 1
        global_state["failed_attempts"] = attempts
        st.session_state["auth_failed_attempts"] = attempts
        if attempts >= MAX_LOGIN_ATTEMPTS:
            dur = ESCALATING_LOCKOUT_SECONDS[0]
            global_state["lockout_until"] = now + dur
            global_state["lockout_stage"] = 1
            st.session_state["auth_lockout_until"] = global_state["lockout_until"]
            en_dur, hi_dur = _format_duration_bilingual(dur)
            return (
                False,
                f"5 wrong attempts. All logins locked for {en_dur}. / "
                f"5 बार गलत पासवर्ड। सभी लॉगिन {hi_dur} के लिए लॉक हैं।",
            )

        left = MAX_LOGIN_ATTEMPTS - attempts
        return (
            False,
            f"Wrong password. {left} attempt(s) left before lockout. / "
            f"गलत पासवर्ड। लॉक होने से पहले {left} मौका बाकी।",
        )


def _format_duration_bilingual(seconds: int) -> tuple[str, str]:
    """Format a second count cleanly in English and Hindi (minutes/seconds)."""
    secs = max(int(seconds), 1)
    if secs >= 60:
        mins, rem = divmod(secs, 60)
        if rem == 0:
            en_unit = "minute" if mins == 1 else "minutes"
            return f"{mins} {en_unit}", f"{mins} मिनट"
        return f"{mins} min {rem} sec", f"{mins} मिनट {rem} सेकंड"
    en_unit = "second" if secs == 1 else "seconds"
    return f"{secs} {en_unit}", f"{secs} सेकंड"


def enforce_inactivity_timeout() -> None:
    """Auto-logout the current session if inactive for more than 60 minutes."""
    if not st.session_state.get("auth_logged_in"):
        return
    now = time.time()
    last_activity = st.session_state.get("auth_last_activity")
    if last_activity is not None and (now - float(last_activity)) > INACTIVITY_TIMEOUT_SECONDS:
        st.session_state["auth_logged_in"] = False
        st.session_state.pop("auth_last_activity", None)
        st.session_state["auth_timed_out"] = True
    else:
        st.session_state["auth_last_activity"] = now
        st.session_state["auth_timed_out"] = False


def logout_callback() -> None:
    """Reset login state on logout button click."""
    st.session_state["auth_logged_in"] = False
    st.session_state.pop("auth_last_activity", None)
    st.session_state["auth_timed_out"] = False


def require_auth() -> bool:
    """Render password login screen with server-wide escalating lockout and 60-min timeout."""
    st.session_state.setdefault("auth_logged_in", False)
    st.session_state.setdefault("auth_failed_attempts", 0)
    st.session_state.setdefault("auth_lockout_until", 0.0)
    st.session_state.setdefault("auth_timed_out", False)

    enforce_inactivity_timeout()

    if st.session_state["auth_logged_in"]:
        return True

    st.markdown(
        """
        <div class="ph-login-hero">
            <h1>📒 Paisa Hisaab / पैसा हिसाब</h1>
            <p>Personal &amp; Business Money Record Book | निजी और व्यापार हिसाब किताब</p>
        </div>
        """,
        unsafe_allow_html=True,
    )

    if st.session_state.get("auth_timed_out"):
        st.warning(
            "Session logged out automatically after 60 minutes of inactivity. Please unlock again. / "
            "60 मिनट तक कोई गतिविधि न होने के कारण सुरक्षा के लिए लॉगआउट कर दिया गया। कृपया फिर से लॉगिन करें।"
        )

    try:
        db.get_app_password()
    except db.ConfigError as exc:
        st.error(str(exc))
        st.info(
            "Step-by-step fix / समाधान:\n"
            "1. Open `.streamlit/secrets.toml` in your project folder.\n"
            "2. Fill in `SUPABASE_URL`, `SUPABASE_SECRET_KEY`, and `APP_PASSWORD`.\n"
            "3. Save the file and refresh this page."
        )
        return False

    is_locked, lock_msg = get_login_lock_message()
    if is_locked and lock_msg:
        st.error(lock_msg)
        if st.button("Check Again / फिर से जांचें", width="stretch"):
            st.rerun()
        return False

    with st.form("ph_login_form", clear_on_submit=True):
        st.subheader("Login / लॉगिन")
        entered = st.text_input(
            "App Password / पासवर्ड",
            type="password",
            placeholder="Enter password / पासवर्ड डालें",
        )
        submitted = st.form_submit_button(
            "Unlock App / खोलें",
            type="primary",
            width="stretch",
        )

    if submitted:
        ok, err_msg = verify_app_password(entered)
        if ok:
            st.session_state["auth_logged_in"] = True
            st.session_state["auth_timed_out"] = False
            st.session_state["auth_last_activity"] = time.time()
            st.rerun()
        elif err_msg:
            st.error(err_msg)

    return False


def show_closed_day_error(
    exc_or_dates: Exception | list[date] | set[date] | date | str | None,
    extra_note: str | None = None,
) -> None:
    """Display a clear closed-day block message naming the date(s) and linking to Day Close."""
    dates_list: list[date] = []
    if isinstance(exc_or_dates, db.DayClosedError):
        dates_list = list(exc_or_dates.closed_dates)
    elif isinstance(exc_or_dates, (list, set, tuple)):
        for item in exc_or_dates:
            parsed = item if isinstance(item, date) else db._parse_optional_date(item)
            if parsed is not None:
                dates_list.append(parsed)
    elif isinstance(exc_or_dates, (date, str)):
        parsed = exc_or_dates if isinstance(exc_or_dates, date) else db._parse_optional_date(exc_or_dates)
        if parsed is not None:
            dates_list.append(parsed)

    dates_list = sorted(set(dates_list))
    if dates_list:
        date_str = ", ".join(d.strftime("%d-%m-%Y") for d in dates_list)
        msg = (
            f"Date {date_str}: Day is closed, reopen it on the Day Close page. / "
            f"तारीख {date_str} का हिसाब बंद (Closed) है — पहले Day Close पेज पर जाकर इसे फिर से खोलें।"
        )
    elif isinstance(exc_or_dates, Exception):
        msg = f"{exc_or_dates} — Day is closed, reopen it on the Day Close page."
    else:
        msg = (
            "Day is closed, reopen it on the Day Close page. / "
            "यह दिन बंद (Closed) है — पहले Day Close पेज पर जाकर इसे फिर से खोलें।"
        )

    if extra_note:
        msg = f"{msg}\n\n{extra_note}"

    st.error(msg)
    try:
        st.page_link(
            "pages/day_close.py",
            label="Go to Day Close / दिन का हिसाब खोलें",
            icon="🔒",
        )
    except Exception:
        st.info("Open **Day Close / दिन का हिसाब** from the left menu to reopen this date.")


def show_friendly_error(exc: Exception, context: str = "Action failed") -> None:
    """Display a clear, beginner-friendly error message."""
    if isinstance(exc, db.DayClosedError):
        show_closed_day_error(exc)
    elif "closed" in str(exc).lower() and "reopen" in str(exc).lower():
        show_closed_day_error(exc)
    elif isinstance(exc, db.ConfigError):
        st.error(str(exc))
    elif isinstance(exc, ValueError):
        st.error(str(exc))
    else:
        st.error(f"{context}: {exc}")


def _sanitize_df_for_excel(df: pd.DataFrame) -> pd.DataFrame:
    """Ensure DataFrame has no timezone-aware datetimes before Excel export."""
    clean = df.copy()
    for col in clean.columns:
        if pd.api.types.is_datetime64_any_dtype(clean[col]):
            try:
                clean[col] = clean[col].dt.tz_localize(None)
            except TypeError:
                pass
    return clean


def build_excel_bytes(sheets: dict[str, pd.DataFrame]) -> bytes:
    """Create an in-memory .xlsx workbook with one sheet per item in `sheets`."""
    output = io.BytesIO()
    with pd.ExcelWriter(output, engine="openpyxl") as writer:
        for sheet_name, df in sheets.items():
            safe_name = sheet_name[:31]
            clean_df = _sanitize_df_for_excel(df)
            clean_df.to_excel(writer, sheet_name=safe_name, index=False)
            worksheet = writer.sheets[safe_name]
            for idx, col_name in enumerate(clean_df.columns, start=1):
                max_cell_len = (
                    max(
                        (
                            len(str(v))
                            for v in clean_df[col_name].tolist()
                            if pd.notna(v)
                        ),
                        default=0,
                    )
                    if not clean_df.empty
                    else 0
                )
                width = min(max(len(str(col_name)), max_cell_len) + 4, 42)
                col_letter = worksheet.cell(row=1, column=idx).column_letter
                worksheet.column_dimensions[col_letter].width = width
    output.seek(0)
    return output.getvalue()


def render_missing_person_warning(
    category_names: frozenset[str] | None = None,
    heading: str = "Entries Missing Person / बिना व्यक्ति वाली एंट्री",
) -> None:
    """Show a clear warning table for Advance/Udhaar/Counter Nikasi entries lacking a person."""
    missing = db.fetch_entries_missing_person(category_names=category_names)
    if not missing:
        return

    st.warning(
        f"**{heading} ({len(missing)}):** "
        "Advance, Udhaar, and Counter Nikasi entries need a person for accurate reports. "
        "Please edit them on the **Transactions / सभी एंट्री** page.\n\n"
        "एडवांस, उधार और काउंटर निकासी की इन एंट्री में व्यक्ति का नाम नहीं है — "
        "कृपया **Transactions / सभी एंट्री** पेज पर जाकर इन्हें अपडेट करें।"
    )
    with st.expander(f"View {len(missing)} entry/entries missing person / सूची देखें", expanded=False):
        df = pd.DataFrame(
            [
                {
                    "Date": format_date_indian(r.get("txn_date")),
                    "Category": r.get("category_name", ""),
                    "In / Out": r.get("direction", ""),
                    "Amount": format_inr(r.get("amount")),
                    "Purpose": r.get("purpose") or "-",
                }
                for r in missing
            ]
        )
        st.dataframe(df, width="stretch", hide_index=True)
