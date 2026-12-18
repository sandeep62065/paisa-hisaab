"""Shared UI styling, Indian Rupee formatting, Excel builder, and login gate."""

from __future__ import annotations

import hmac
import html
import io
import math
import time
from datetime import date, datetime
from decimal import Decimal, InvalidOperation
from typing import Any

import pandas as pd
import streamlit as st

import db

MAX_LOGIN_ATTEMPTS = 5
LOCKOUT_SECONDS = 60

# ---------------------------------------------------------------------------
# THEMES — Change DEFAULT_THEME below to make another theme the default!
# To remove the Theme Chooser later: delete `ui.render_theme_chooser()` in app.py.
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

_DARK_BADGES: dict[str, tuple[str, str, str]] = {
    "pending": ("#451A03", "#FCD34D", "#F59E0B"),
    "partly settled": ("#422006", "#FDE047", "#EAB308"),
    "settled": ("#042F2E", "#5EEAD4", "#2DD4BF"),
    "closed": ("#042F2E", "#5EEAD4", "#2DD4BF"),
    "reopened": ("#451A03", "#FCD34D", "#F59E0B"),
    "error": ("#450A0A", "#FCA5A5", "#F87171"),
    "possible duplicate": ("#422006", "#FDE047", "#EAB308"),
    "ok": ("#052E16", "#86EFAC", "#4ADE80"),
    "changed": ("#450A0A", "#FCA5A5", "#F87171"),
    "active": ("#052E16", "#86EFAC", "#4ADE80"),
    "inactive": ("#1E293B", "#CBD5E1", "#64748B"),
    "imported": ("#172554", "#93C5FD", "#60A5FA"),
    "undone": ("#1E293B", "#CBD5E1", "#64748B"),
}

THEMES: dict[str, dict[str, Any]] = {
    "Teal Blue": {
        "is_dark": False,
        "bg_start": "#F0FDFA",
        "bg_end": "#EFF6FF",
        "panel_bg": "#FFFFFF",
        "container_bg": "rgba(255, 255, 255, 0.94)",
        "tint_panel": "#F8FAFC",
        "text_dark": "#0F172A",
        "text_muted": "#475569",
        "border_light": "#CBD5E1",
        "sidebar_start": "#1E3A8A",
        "sidebar_end": "#0D9488",
        "sidebar_text": "#FFFFFF",
        "sidebar_section_text": "#E0F2FE",
        "sidebar_active_border": "#FACC15",
        "primary": "#1E3A8A",
        "accent": "#0D9488",
        "bright_blue": "#3B82F6",
        "orange": "#F97316",
        "purple": "#7C3AED",
        "yellow": "#FACC15",
        "in_green": "#16A34A",
        "out_red": "#DC2626",
        "warning": "#F97316",
        "success": "#0D9488",
        "table_header_bg": "#1E3A8A",
        "table_header_text": "#FFFFFF",
        "table_zebra": "#F8FAFC",
        "table_hover": "#EFF6FF",
        "table_total_bg": "#DBEAFE",
        "table_total_text": "#1E3A8A",
        "tab_list_bg": "#EFF6FF",
        "tab_active_bg": "#1E3A8A",
        "tab_active_text": "#FFFFFF",
        "expander_header_bg": "#EFF6FF",
        "expander_header_text": "#1E3A8A",
        "input_bg": "#FFFFFF",
        "input_text": "#0F172A",
        "input_border": "#CBD5E1",
        "header_gradients": {
            "entry": ("#1E3A8A", "#0D9488"),
            "khata_nikasi": ("#7C3AED", "#1E3A8A"),
            "wallets_transfer": ("#0D9488", "#3B82F6"),
            "day_close": ("#1E3A8A", "#7C3AED"),
            "import_backup": ("#0D9488", "#1E3A8A"),
            "master": ("#3B82F6", "#7C3AED"),
        },
        "badges": _LIGHT_BADGES,
    },
    "Saffron Maroon": {
        "is_dark": False,
        "bg_start": "#FFF7ED",
        "bg_end": "#FEF3C7",
        "panel_bg": "#FFFFFF",
        "container_bg": "rgba(255, 255, 255, 0.95)",
        "tint_panel": "#FFFBEB",
        "text_dark": "#291408",
        "text_muted": "#78350F",
        "border_light": "#FCD34D",
        "sidebar_start": "#7F1D1D",
        "sidebar_end": "#B45309",
        "sidebar_text": "#FFFFFF",
        "sidebar_section_text": "#FDE68A",
        "sidebar_active_border": "#F59E0B",
        "primary": "#7F1D1D",
        "accent": "#F59E0B",
        "bright_blue": "#D97706",
        "orange": "#EA580C",
        "purple": "#9333EA",
        "yellow": "#F59E0B",
        "in_green": "#15803D",
        "out_red": "#DC2626",
        "warning": "#EA580C",
        "success": "#0D9488",
        "table_header_bg": "#7F1D1D",
        "table_header_text": "#FFFFFF",
        "table_zebra": "#FFFBEB",
        "table_hover": "#FEF3C7",
        "table_total_bg": "#FDE68A",
        "table_total_text": "#7F1D1D",
        "tab_list_bg": "#FEF3C7",
        "tab_active_bg": "#7F1D1D",
        "tab_active_text": "#FFFFFF",
        "expander_header_bg": "#FEF3C7",
        "expander_header_text": "#7F1D1D",
        "input_bg": "#FFFFFF",
        "input_text": "#291408",
        "input_border": "#F59E0B",
        "header_gradients": {
            "entry": ("#7F1D1D", "#B45309"),
            "khata_nikasi": ("#991B1B", "#D97706"),
            "wallets_transfer": ("#B45309", "#D97706"),
            "day_close": ("#7F1D1D", "#9333EA"),
            "import_backup": ("#9A3412", "#7F1D1D"),
            "master": ("#B45309", "#7F1D1D"),
        },
        "badges": _LIGHT_BADGES,
    },
    "Green Gold": {
        "is_dark": False,
        "bg_start": "#FEFCE8",
        "bg_end": "#ECFDF5",
        "panel_bg": "#FFFFFF",
        "container_bg": "rgba(255, 255, 255, 0.95)",
        "tint_panel": "#F7FEE7",
        "text_dark": "#0F291A",
        "text_muted": "#3F6212",
        "border_light": "#BEF264",
        "sidebar_start": "#14532D",
        "sidebar_end": "#0D9488",
        "sidebar_text": "#FFFFFF",
        "sidebar_section_text": "#FEF08A",
        "sidebar_active_border": "#FACC15",
        "primary": "#14532D",
        "accent": "#CA8A04",
        "bright_blue": "#15803D",
        "orange": "#D97706",
        "purple": "#0D9488",
        "yellow": "#CA8A04",
        "in_green": "#16A34A",
        "out_red": "#DC2626",
        "warning": "#D97706",
        "success": "#0D9488",
        "table_header_bg": "#14532D",
        "table_header_text": "#FFFFFF",
        "table_zebra": "#F7FEE7",
        "table_hover": "#ECFCCB",
        "table_total_bg": "#FEF08A",
        "table_total_text": "#14532D",
        "tab_list_bg": "#ECFCCB",
        "tab_active_bg": "#14532D",
        "tab_active_text": "#FFFFFF",
        "expander_header_bg": "#ECFCCB",
        "expander_header_text": "#14532D",
        "input_bg": "#FFFFFF",
        "input_text": "#0F291A",
        "input_border": "#84CC16",
        "header_gradients": {
            "entry": ("#14532D", "#15803D"),
            "khata_nikasi": ("#14532D", "#CA8A04"),
            "wallets_transfer": ("#0D9488", "#14532D"),
            "day_close": ("#166534", "#0D9488"),
            "import_backup": ("#14532D", "#A16207"),
            "master": ("#15803D", "#0D9488"),
        },
        "badges": _LIGHT_BADGES,
    },
    "Dark": {
        "is_dark": True,
        "bg_start": "#0B1220",
        "bg_end": "#0F172A",
        "panel_bg": "#131C2E",
        "container_bg": "rgba(19, 28, 46, 0.97)",
        "tint_panel": "#1A2438",
        "text_dark": "#F1F5F9",
        "text_muted": "#CBD5E1",
        "border_light": "#334155",
        "sidebar_start": "#090F1C",
        "sidebar_end": "#0F3D3E",
        "sidebar_text": "#F8FAFC",
        "sidebar_section_text": "#5EEAD4",
        "sidebar_active_border": "#F59E0B",
        "primary": "#0D9488",
        "accent": "#F59E0B",
        "bright_blue": "#38BDF8",
        "orange": "#F59E0B",
        "purple": "#A78BFA",
        "yellow": "#FBBF24",
        "in_green": "#4ADE80",
        "out_red": "#F87171",
        "warning": "#FBBF24",
        "success": "#2DD4BF",
        "table_header_bg": "#1E293B",
        "table_header_text": "#F8FAFC",
        "table_zebra": "#182235",
        "table_hover": "#22304A",
        "table_total_bg": "#164E63",
        "table_total_text": "#CCFBF1",
        "tab_list_bg": "#1E293B",
        "tab_active_bg": "#0D9488",
        "tab_active_text": "#FFFFFF",
        "expander_header_bg": "#1E293B",
        "expander_header_text": "#F8FAFC",
        "input_bg": "#0B1220",
        "input_text": "#F8FAFC",
        "input_border": "#475569",
        "header_gradients": {
            "entry": ("#134E4A", "#1E3A8A"),
            "khata_nikasi": ("#4C1D95", "#1E3A8A"),
            "wallets_transfer": ("#0F766E", "#1D4ED8"),
            "day_close": ("#1E3A8A", "#6D28D9"),
            "import_backup": ("#115E59", "#B45309"),
            "master": ("#1E40AF", "#0F766E"),
        },
        "badges": _DARK_BADGES,
    },
    "Clean Slate": {
        "is_dark": False,
        "bg_start": "#F8FAFC",
        "bg_end": "#F1F5F9",
        "panel_bg": "#FFFFFF",
        "container_bg": "#FFFFFF",
        "tint_panel": "#F8FAFC",
        "text_dark": "#0F172A",
        "text_muted": "#475569",
        "border_light": "#CBD5E1",
        "sidebar_start": "#312E81",
        "sidebar_end": "#4338CA",
        "sidebar_text": "#FFFFFF",
        "sidebar_section_text": "#C7D2FE",
        "sidebar_active_border": "#FACC15",
        "primary": "#4338CA",
        "accent": "#4338CA",
        "bright_blue": "#4338CA",
        "orange": "#EA580C",
        "purple": "#4338CA",
        "yellow": "#FACC15",
        "in_green": "#16A34A",
        "out_red": "#DC2626",
        "warning": "#EA580C",
        "success": "#0D9488",
        "table_header_bg": "#334155",
        "table_header_text": "#FFFFFF",
        "table_zebra": "#F8FAFC",
        "table_hover": "#EEF2FF",
        "table_total_bg": "#E0E7FF",
        "table_total_text": "#312E81",
        "tab_list_bg": "#F1F5F9",
        "tab_active_bg": "#4338CA",
        "tab_active_text": "#FFFFFF",
        "expander_header_bg": "#F1F5F9",
        "expander_header_text": "#1E293B",
        "input_bg": "#FFFFFF",
        "input_text": "#0F172A",
        "input_border": "#CBD5E1",
        "header_gradients": {
            "entry": ("#4338CA", "#3730A3"),
            "khata_nikasi": ("#3730A3", "#4338CA"),
            "wallets_transfer": ("#4338CA", "#4F46E5"),
            "day_close": ("#312E81", "#4338CA"),
            "import_backup": ("#334155", "#4338CA"),
            "master": ("#4338CA", "#334155"),
        },
        "badges": _LIGHT_BADGES,
    },
    "Royal Purple": {
        "is_dark": False,
        "bg_start": "#FAF5FF",
        "bg_end": "#FDF2F8",
        "panel_bg": "#FFFFFF",
        "container_bg": "rgba(255, 255, 255, 0.95)",
        "tint_panel": "#FAF5FF",
        "text_dark": "#1E1030",
        "text_muted": "#6B21A8",
        "border_light": "#E9D5FF",
        "sidebar_start": "#4C1D95",
        "sidebar_end": "#9D174D",
        "sidebar_text": "#FFFFFF",
        "sidebar_section_text": "#F5D0FE",
        "sidebar_active_border": "#FACC15",
        "primary": "#5B21B6",
        "accent": "#DB2777",
        "bright_blue": "#7C3AED",
        "orange": "#EA580C",
        "purple": "#7C3AED",
        "yellow": "#FACC15",
        "in_green": "#16A34A",
        "out_red": "#DC2626",
        "warning": "#EA580C",
        "success": "#0D9488",
        "table_header_bg": "#5B21B6",
        "table_header_text": "#FFFFFF",
        "table_zebra": "#FAF5FF",
        "table_hover": "#F3E8FF",
        "table_total_bg": "#F3E8FF",
        "table_total_text": "#5B21B6",
        "tab_list_bg": "#F3E8FF",
        "tab_active_bg": "#5B21B6",
        "tab_active_text": "#FFFFFF",
        "expander_header_bg": "#F3E8FF",
        "expander_header_text": "#5B21B6",
        "input_bg": "#FFFFFF",
        "input_text": "#1E1030",
        "input_border": "#D8B4FE",
        "header_gradients": {
            "entry": ("#5B21B6", "#DB2777"),
            "khata_nikasi": ("#4C1D95", "#7C3AED"),
            "wallets_transfer": ("#6D28D9", "#9D174D"),
            "day_close": ("#3B0764", "#5B21B6"),
            "import_backup": ("#7C3AED", "#BE185D"),
            "master": ("#9D174D", "#5B21B6"),
        },
        "badges": _LIGHT_BADGES,
    },
    "Ocean Sunset": {
        "is_dark": False,
        "bg_start": "#F0F9FF",
        "bg_end": "#FFF7ED",
        "panel_bg": "#FFFFFF",
        "container_bg": "rgba(255, 255, 255, 0.95)",
        "tint_panel": "#F0F9FF",
        "text_dark": "#0C2338",
        "text_muted": "#0369A1",
        "border_light": "#BAE6FD",
        "sidebar_start": "#0C4A6E",
        "sidebar_end": "#C2410C",
        "sidebar_text": "#FFFFFF",
        "sidebar_section_text": "#FED7AA",
        "sidebar_active_border": "#FACC15",
        "primary": "#0369A1",
        "accent": "#EA580C",
        "bright_blue": "#0284C7",
        "orange": "#EA580C",
        "purple": "#7C3AED",
        "yellow": "#FACC15",
        "in_green": "#16A34A",
        "out_red": "#DC2626",
        "warning": "#EA580C",
        "success": "#0D9488",
        "table_header_bg": "#0369A1",
        "table_header_text": "#FFFFFF",
        "table_zebra": "#F0F9FF",
        "table_hover": "#E0F2FE",
        "table_total_bg": "#BAE6FD",
        "table_total_text": "#0C4A6E",
        "tab_list_bg": "#E0F2FE",
        "tab_active_bg": "#0369A1",
        "tab_active_text": "#FFFFFF",
        "expander_header_bg": "#E0F2FE",
        "expander_header_text": "#0C4A6E",
        "input_bg": "#FFFFFF",
        "input_text": "#0C2338",
        "input_border": "#7DD3FC",
        "header_gradients": {
            "entry": ("#0369A1", "#EA580C"),
            "khata_nikasi": ("#0C4A6E", "#0284C7"),
            "wallets_transfer": ("#0284C7", "#D97706"),
            "day_close": ("#0C4A6E", "#C2410C"),
            "import_backup": ("#0369A1", "#0D9488"),
            "master": ("#C2410C", "#0369A1"),
        },
        "badges": _LIGHT_BADGES,
    },
    "Mint Breeze": {
        "is_dark": False,
        "bg_start": "#ECFDF5",
        "bg_end": "#ECFEFF",
        "panel_bg": "#FFFFFF",
        "container_bg": "rgba(255, 255, 255, 0.95)",
        "tint_panel": "#F0FDF4",
        "text_dark": "#062E24",
        "text_muted": "#047857",
        "border_light": "#A7F3D0",
        "sidebar_start": "#065F46",
        "sidebar_end": "#0E7490",
        "sidebar_text": "#FFFFFF",
        "sidebar_section_text": "#A7F3D0",
        "sidebar_active_border": "#FACC15",
        "primary": "#047857",
        "accent": "#0891B2",
        "bright_blue": "#06B6D4",
        "orange": "#F97316",
        "purple": "#7C3AED",
        "yellow": "#FACC15",
        "in_green": "#15803D",
        "out_red": "#DC2626",
        "warning": "#EA580C",
        "success": "#0D9488",
        "table_header_bg": "#047857",
        "table_header_text": "#FFFFFF",
        "table_zebra": "#F0FDF4",
        "table_hover": "#CCFBF1",
        "table_total_bg": "#A7F3D0",
        "table_total_text": "#064E3B",
        "tab_list_bg": "#D1FAE5",
        "tab_active_bg": "#047857",
        "tab_active_text": "#FFFFFF",
        "expander_header_bg": "#D1FAE5",
        "expander_header_text": "#065F46",
        "input_bg": "#FFFFFF",
        "input_text": "#062E24",
        "input_border": "#6EE7B7",
        "header_gradients": {
            "entry": ("#047857", "#0891B2"),
            "khata_nikasi": ("#065F46", "#0D9488"),
            "wallets_transfer": ("#0891B2", "#059669"),
            "day_close": ("#064E3B", "#0E7490"),
            "import_backup": ("#0D9488", "#047857"),
            "master": ("#0E7490", "#059669"),
        },
        "badges": _LIGHT_BADGES,
    },
    "Copper Espresso": {
        "is_dark": False,
        "bg_start": "#FEFCE8",
        "bg_end": "#FFEDD5",
        "panel_bg": "#FFFFFF",
        "container_bg": "rgba(255, 255, 255, 0.95)",
        "tint_panel": "#FFFBEB",
        "text_dark": "#271408",
        "text_muted": "#78350F",
        "border_light": "#FED7AA",
        "sidebar_start": "#451A03",
        "sidebar_end": "#9A3412",
        "sidebar_text": "#FFFFFF",
        "sidebar_section_text": "#FDE68A",
        "sidebar_active_border": "#F59E0B",
        "primary": "#78350F",
        "accent": "#B45309",
        "bright_blue": "#D97706",
        "orange": "#EA580C",
        "purple": "#7C3AED",
        "yellow": "#F59E0B",
        "in_green": "#15803D",
        "out_red": "#DC2626",
        "warning": "#EA580C",
        "success": "#0D9488",
        "table_header_bg": "#78350F",
        "table_header_text": "#FFFFFF",
        "table_zebra": "#FFFBEB",
        "table_hover": "#FFEDD5",
        "table_total_bg": "#FED7AA",
        "table_total_text": "#451A03",
        "tab_list_bg": "#FEF3C7",
        "tab_active_bg": "#78350F",
        "tab_active_text": "#FFFFFF",
        "expander_header_bg": "#FEF3C7",
        "expander_header_text": "#451A03",
        "input_bg": "#FFFFFF",
        "input_text": "#271408",
        "input_border": "#FDBA74",
        "header_gradients": {
            "entry": ("#78350F", "#B45309"),
            "khata_nikasi": ("#451A03", "#9A3412"),
            "wallets_transfer": ("#9A3412", "#D97706"),
            "day_close": ("#451A03", "#78350F"),
            "import_backup": ("#B45309", "#78350F"),
            "master": ("#78350F", "#C2410C"),
        },
        "badges": _LIGHT_BADGES,
    },
    "Midnight Neon": {
        "is_dark": True,
        "bg_start": "#090B1A",
        "bg_end": "#111827",
        "panel_bg": "#161B33",
        "container_bg": "rgba(22, 27, 51, 0.97)",
        "tint_panel": "#1D2442",
        "text_dark": "#F8FAFC",
        "text_muted": "#CBD5E1",
        "border_light": "#3730A3",
        "sidebar_start": "#1E1B4B",
        "sidebar_end": "#0E7490",
        "sidebar_text": "#F8FAFC",
        "sidebar_section_text": "#67E8F9",
        "sidebar_active_border": "#FACC15",
        "primary": "#06B6D4",
        "accent": "#FACC15",
        "bright_blue": "#38BDF8",
        "orange": "#F59E0B",
        "purple": "#C084FC",
        "yellow": "#FACC15",
        "in_green": "#4ADE80",
        "out_red": "#FB7185",
        "warning": "#FBBF24",
        "success": "#2DD4BF",
        "table_header_bg": "#1E1B4B",
        "table_header_text": "#F8FAFC",
        "table_zebra": "#1A203D",
        "table_hover": "#252D54",
        "table_total_bg": "#155E75",
        "table_total_text": "#CFFAFE",
        "tab_list_bg": "#1E1B4B",
        "tab_active_bg": "#06B6D4",
        "tab_active_text": "#082F49",
        "expander_header_bg": "#1E1B4B",
        "expander_header_text": "#F8FAFC",
        "input_bg": "#090B1A",
        "input_text": "#F8FAFC",
        "input_border": "#4F46E5",
        "header_gradients": {
            "entry": ("#1E1B4B", "#0E7490"),
            "khata_nikasi": ("#4C1D95", "#0E7490"),
            "wallets_transfer": ("#0E7490", "#4338CA"),
            "day_close": ("#312E81", "#7C3AED"),
            "import_backup": ("#155E75", "#B45309"),
            "master": ("#4338CA", "#0891B2"),
        },
        "badges": _DARK_BADGES,
    },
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
    "Corporate Charcoal": {
        "is_dark": False,
        "bg_start": "#F9FAFB",
        "bg_end": "#F3F4F6",
        "panel_bg": "#FFFFFF",
        "container_bg": "#FFFFFF",
        "tint_panel": "#F9FAFB",
        "text_dark": "#111827",
        "text_muted": "#4B5563",
        "border_light": "#D1D5DB",
        "sidebar_start": "#1F2937",
        "sidebar_end": "#374151",
        "sidebar_text": "#FFFFFF",
        "sidebar_section_text": "#9CA3AF",
        "sidebar_active_border": "#10B981",
        "primary": "#1F2937",
        "accent": "#0F766E",
        "bright_blue": "#374151",
        "orange": "#D97706",
        "purple": "#4B5563",
        "yellow": "#F59E0B",
        "in_green": "#15803D",
        "out_red": "#B91C1C",
        "warning": "#D97706",
        "success": "#0F766E",
        "table_header_bg": "#1F2937",
        "table_header_text": "#FFFFFF",
        "table_zebra": "#F9FAFB",
        "table_hover": "#F3F4F6",
        "table_total_bg": "#E5E7EB",
        "table_total_text": "#111827",
        "tab_list_bg": "#F3F4F6",
        "tab_active_bg": "#1F2937",
        "tab_active_text": "#FFFFFF",
        "expander_header_bg": "#F3F4F6",
        "expander_header_text": "#1F2937",
        "input_bg": "#FFFFFF",
        "input_text": "#111827",
        "input_border": "#9CA3AF",
        "header_gradients": {
            "entry": ("#1F2937", "#374151"),
            "khata_nikasi": ("#374151", "#0F766E"),
            "wallets_transfer": ("#1F2937", "#0F766E"),
            "day_close": ("#111827", "#374151"),
            "import_backup": ("#374151", "#1F2937"),
            "master": ("#0F766E", "#1F2937"),
        },
        "badges": _LIGHT_BADGES,
    },
    "Audit Graphite": {
        "is_dark": False,
        "bg_start": "#FFFFFF",
        "bg_end": "#F4F4F5",
        "panel_bg": "#FFFFFF",
        "container_bg": "#FFFFFF",
        "tint_panel": "#FAFAFA",
        "text_dark": "#18181B",
        "text_muted": "#52525B",
        "border_light": "#D4D4D8",
        "sidebar_start": "#27272A",
        "sidebar_end": "#3F3F46",
        "sidebar_text": "#FFFFFF",
        "sidebar_section_text": "#D4D4D8",
        "sidebar_active_border": "#FACC15",
        "primary": "#27272A",
        "accent": "#52525B",
        "bright_blue": "#3F3F46",
        "orange": "#C2410C",
        "purple": "#52525B",
        "yellow": "#EAB308",
        "in_green": "#15803D",
        "out_red": "#B91C1C",
        "warning": "#C2410C",
        "success": "#0F766E",
        "table_header_bg": "#27272A",
        "table_header_text": "#FFFFFF",
        "table_zebra": "#FAFAFA",
        "table_hover": "#F4F4F5",
        "table_total_bg": "#E4E4E7",
        "table_total_text": "#18181B",
        "tab_list_bg": "#F4F4F5",
        "tab_active_bg": "#27272A",
        "tab_active_text": "#FFFFFF",
        "expander_header_bg": "#F4F4F5",
        "expander_header_text": "#18181B",
        "input_bg": "#FFFFFF",
        "input_text": "#18181B",
        "input_border": "#A1A1AA",
        "header_gradients": {
            "entry": ("#27272A", "#3F3F46"),
            "khata_nikasi": ("#3F3F46", "#52525B"),
            "wallets_transfer": ("#27272A", "#52525B"),
            "day_close": ("#18181B", "#3F3F46"),
            "import_backup": ("#3F3F46", "#27272A"),
            "master": ("#52525B", "#27272A"),
        },
        "badges": _LIGHT_BADGES,
    },
    "Banking Sapphire": {
        "is_dark": False,
        "bg_start": "#F8FAFC",
        "bg_end": "#EFF6FF",
        "panel_bg": "#FFFFFF",
        "container_bg": "#FFFFFF",
        "tint_panel": "#F8FAFC",
        "text_dark": "#0F172A",
        "text_muted": "#334155",
        "border_light": "#CBD5E1",
        "sidebar_start": "#1E3A8A",
        "sidebar_end": "#1D4ED8",
        "sidebar_text": "#FFFFFF",
        "sidebar_section_text": "#DBEAFE",
        "sidebar_active_border": "#F59E0B",
        "primary": "#1D4ED8",
        "accent": "#B45309",
        "bright_blue": "#1E40AF",
        "orange": "#B45309",
        "purple": "#1E3A8A",
        "yellow": "#F59E0B",
        "in_green": "#15803D",
        "out_red": "#B91C1C",
        "warning": "#B45309",
        "success": "#0F766E",
        "table_header_bg": "#1E3A8A",
        "table_header_text": "#FFFFFF",
        "table_zebra": "#F8FAFC",
        "table_hover": "#EFF6FF",
        "table_total_bg": "#DBEAFE",
        "table_total_text": "#1E3A8A",
        "tab_list_bg": "#EFF6FF",
        "tab_active_bg": "#1D4ED8",
        "tab_active_text": "#FFFFFF",
        "expander_header_bg": "#EFF6FF",
        "expander_header_text": "#1E3A8A",
        "input_bg": "#FFFFFF",
        "input_text": "#0F172A",
        "input_border": "#94A3B8",
        "header_gradients": {
            "entry": ("#1E3A8A", "#1D4ED8"),
            "khata_nikasi": ("#1E3A8A", "#B45309"),
            "wallets_transfer": ("#1D4ED8", "#0F294A"),
            "day_close": ("#172554", "#1D4ED8"),
            "import_backup": ("#1E40AF", "#B45309"),
            "master": ("#0F294A", "#1D4ED8"),
        },
        "badges": _LIGHT_BADGES,
    },
}

# ---------------------------------------------------------------------------
# STYLES — Change DEFAULT_STYLE below to make another style the default!
# To remove BOTH Theme & Style choosers later: remove `ui.render_look_choosers()`
# from app.py and set `show_look_control=False` in `render_page_header` in ui.py.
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
    "Bahi-Khata": {
        "font_family": 'Georgia, Cambria, "Times New Roman", serif',
        "heading_font_family": 'Georgia, Cambria, "Times New Roman", serif',
        "number_font_family": 'Georgia, Cambria, "Times New Roman", serif',
        "base_font_size": "15.5px",
        "heading_scale": "1.42rem",
        "heading_style": "serif-ledger",
        "radius_panel": "3px",
        "radius_card": "2px",
        "radius_button": "3px",
        "radius_input": "2px",
        "card_mode": "double-border",
        "header_mode": "title-strip",
        "container_padding": "1.25rem 1.5rem 2.2rem",
        "block_gap": "0.85rem",
        "table_mode": "ruled",
        "table_cell_pad": "8px 10px",
        "table_font_size": "0.94rem",
        "button_height": "44px",
        "button_font_size": "0.96rem",
        "toggle_height": "52px",
        "nav_position": "sidebar",
    },
    "Compact Pro": {
        "font_family": '-apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, sans-serif',
        "heading_font_family": '-apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, sans-serif',
        "number_font_family": 'ui-monospace, SFMono-Regular, Menlo, Consolas, monospace',
        "base_font_size": "13.5px",
        "heading_scale": "1.18rem",
        "heading_style": "compact",
        "radius_panel": "6px",
        "radius_card": "5px",
        "radius_button": "5px",
        "radius_input": "4px",
        "card_mode": "flat-border",
        "header_mode": "thin-bar",
        "container_padding": "0.85rem 1.1rem 1.5rem",
        "block_gap": "0.45rem",
        "table_mode": "compact",
        "table_cell_pad": "5px 8px",
        "table_font_size": "0.83rem",
        "button_height": "38px",
        "button_font_size": "0.88rem",
        "toggle_height": "44px",
        "nav_position": "sidebar",
    },
    "Soft Glass": {
        "font_family": '-apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, sans-serif',
        "heading_font_family": '-apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, sans-serif',
        "number_font_family": '-apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, sans-serif',
        "base_font_size": "15px",
        "heading_scale": "1.45rem",
        "heading_style": "glass",
        "radius_panel": "24px",
        "radius_card": "20px",
        "radius_button": "16px",
        "radius_input": "12px",
        "card_mode": "glass",
        "header_mode": "glass-banner",
        "container_padding": "1.5rem 1.85rem 2.5rem",
        "block_gap": "1.0rem",
        "table_mode": "glass",
        "table_cell_pad": "10px 12px",
        "table_font_size": "0.92rem",
        "button_height": "48px",
        "button_font_size": "0.98rem",
        "toggle_height": "58px",
        "nav_position": "sidebar",
    },
    "Big Touch": {
        "font_family": '-apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, sans-serif',
        "heading_font_family": '-apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, sans-serif',
        "number_font_family": '-apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, sans-serif',
        "base_font_size": "17.5px",
        "heading_scale": "1.6rem",
        "heading_style": "big-touch",
        "radius_panel": "18px",
        "radius_card": "16px",
        "radius_button": "14px",
        "radius_input": "12px",
        "card_mode": "bold-touch",
        "header_mode": "big-banner",
        "container_padding": "1.5rem 1.6rem 2.8rem",
        "block_gap": "1.2rem",
        "table_mode": "spacious",
        "table_cell_pad": "12px 14px",
        "table_font_size": "1.02rem",
        "button_height": "58px",
        "button_font_size": "1.12rem",
        "toggle_height": "68px",
        "nav_position": "top",
    },
    "Minimal Paper": {
        "font_family": '-apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, sans-serif',
        "heading_font_family": '-apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, sans-serif',
        "number_font_family": '-apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, sans-serif',
        "base_font_size": "15px",
        "heading_scale": "1.38rem",
        "heading_style": "minimal",
        "radius_panel": "8px",
        "radius_card": "4px",
        "radius_button": "6px",
        "radius_input": "6px",
        "card_mode": "minimal-line",
        "header_mode": "title-strip",
        "container_padding": "1.5rem 1.8rem 2.5rem",
        "block_gap": "1.05rem",
        "table_mode": "ruled",
        "table_cell_pad": "9px 12px",
        "table_font_size": "0.91rem",
        "button_height": "44px",
        "button_font_size": "0.95rem",
        "toggle_height": "52px",
        "nav_position": "sidebar",
    },
    "Bold Sharp": {
        "font_family": '"Segoe UI", Arial, Helvetica, sans-serif',
        "heading_font_family": '"Arial Black", "Segoe UI", Arial, sans-serif',
        "number_font_family": 'ui-monospace, SFMono-Regular, Menlo, Consolas, monospace',
        "base_font_size": "15px",
        "heading_scale": "1.45rem",
        "heading_style": "bold-sharp",
        "radius_panel": "0px",
        "radius_card": "0px",
        "radius_button": "0px",
        "radius_input": "0px",
        "card_mode": "bold-sharp",
        "header_mode": "gradient-banner",
        "container_padding": "1.35rem 1.65rem 2.3rem",
        "block_gap": "0.9rem",
        "table_mode": "zebra",
        "table_cell_pad": "9px 12px",
        "table_font_size": "0.92rem",
        "button_height": "46px",
        "button_font_size": "0.98rem",
        "toggle_height": "56px",
        "nav_position": "sidebar",
    },
    "Pill Rounded": {
        "font_family": '"Trebuchet MS", "Segoe UI", Roboto, sans-serif',
        "heading_font_family": '"Trebuchet MS", "Segoe UI", Roboto, sans-serif',
        "number_font_family": '"Trebuchet MS", "Segoe UI", Roboto, sans-serif',
        "base_font_size": "15.5px",
        "heading_scale": "1.45rem",
        "heading_style": "pill-soft",
        "radius_panel": "26px",
        "radius_card": "20px",
        "radius_button": "999px",
        "radius_input": "16px",
        "card_mode": "pill-soft",
        "header_mode": "gradient-banner",
        "container_padding": "1.45rem 1.8rem 2.5rem",
        "block_gap": "0.95rem",
        "table_mode": "zebra",
        "table_cell_pad": "10px 13px",
        "table_font_size": "0.93rem",
        "button_height": "48px",
        "button_font_size": "0.98rem",
        "toggle_height": "56px",
        "nav_position": "sidebar",
    },
    "Wide Desk": {
        "font_family": '-apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, sans-serif',
        "heading_font_family": '-apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, sans-serif',
        "number_font_family": 'ui-monospace, SFMono-Regular, Menlo, Consolas, monospace',
        "base_font_size": "14.5px",
        "heading_scale": "1.28rem",
        "heading_style": "wide-desk",
        "radius_panel": "10px",
        "radius_card": "8px",
        "radius_button": "7px",
        "radius_input": "6px",
        "card_mode": "wide-desk",
        "header_mode": "thin-bar",
        "container_padding": "1.05rem 1.4rem 1.8rem",
        "block_gap": "0.65rem",
        "table_mode": "compact",
        "table_cell_pad": "6px 10px",
        "table_font_size": "0.87rem",
        "button_height": "42px",
        "button_font_size": "0.92rem",
        "toggle_height": "48px",
        "nav_position": "sidebar",
    },
    "Newspaper Classic": {
        "font_family": 'Georgia, Cambria, "Times New Roman", serif',
        "heading_font_family": 'Georgia, "Times New Roman", serif',
        "number_font_family": 'ui-monospace, SFMono-Regular, Menlo, Consolas, monospace',
        "base_font_size": "15.5px",
        "heading_scale": "1.48rem",
        "heading_style": "classic-statement",
        "radius_panel": "2px",
        "radius_card": "0px",
        "radius_button": "2px",
        "radius_input": "2px",
        "card_mode": "classic-statement",
        "header_mode": "title-strip",
        "container_padding": "1.35rem 1.65rem 2.2rem",
        "block_gap": "0.85rem",
        "table_mode": "ruled",
        "table_cell_pad": "8px 10px",
        "table_font_size": "0.91rem",
        "button_height": "44px",
        "button_font_size": "0.94rem",
        "toggle_height": "52px",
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
    """Return currently chosen session theme name, falling back to DEFAULT_THEME."""
    chosen = st.session_state.get("ui_theme", DEFAULT_THEME)
    return chosen if chosen in THEMES else DEFAULT_THEME


def get_active_theme() -> dict[str, Any]:
    """Return the active theme dictionary for the current session."""
    return THEMES[get_active_theme_name()]


def get_active_style_name() -> str:
    """Return currently chosen session style name, falling back to DEFAULT_STYLE."""
    chosen = st.session_state.get("ui_style", DEFAULT_STYLE)
    return chosen if chosen in STYLES else DEFAULT_STYLE


def get_active_style() -> dict[str, Any]:
    """Return the active style dictionary for the current session."""
    return STYLES[get_active_style_name()]


def apply_query_param_resets() -> None:
    """Support ?theme=default and ?style=default safe resets before widgets instantiate."""
    qp = st.query_params
    if str(qp.get("theme", "")).strip().lower() == "default":
        st.session_state["ui_theme"] = DEFAULT_THEME
        try:
            del qp["theme"]
        except Exception:
            pass
    if str(qp.get("style", "")).strip().lower() == "default":
        st.session_state["ui_style"] = DEFAULT_STYLE
        try:
            del qp["style"]
        except Exception:
            pass


def _sync_theme_from_page() -> None:
    chosen = st.session_state.get("_page_look_theme")
    if chosen in THEMES:
        st.session_state["ui_theme"] = chosen


def _sync_style_from_page() -> None:
    chosen = st.session_state.get("_page_look_style")
    if chosen in STYLES:
        st.session_state["ui_style"] = chosen


def _reset_look_defaults() -> None:
    st.session_state["ui_theme"] = DEFAULT_THEME
    st.session_state["ui_style"] = DEFAULT_STYLE


def render_look_choosers() -> tuple[str, str]:
    """Render collapsed Theme / थीम & Style / रूप selectors in sidebar (session-only)."""
    if st.session_state.get("ui_theme") not in THEMES:
        st.session_state["ui_theme"] = DEFAULT_THEME
    if st.session_state.get("ui_style") not in STYLES:
        st.session_state["ui_style"] = DEFAULT_STYLE
    with st.expander("Theme / थीम & Style / रूप", expanded=False):
        chosen_theme = st.selectbox(
            "Theme / थीम",
            options=list(THEMES.keys()),
            key="ui_theme",
        )
        chosen_style = st.selectbox(
            "Style / रूप",
            options=list(STYLES.keys()),
            key="ui_style",
        )
        st.caption("Session preview only. Reset anytime with ?style=default&theme=default")
    return chosen_theme, chosen_style


def render_theme_chooser() -> str:
    """Backward-compatible helper returning chosen theme."""
    chosen_theme, _ = render_look_choosers()
    return chosen_theme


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
    """Apply combined Theme (colors) + Style (shape, density, layout) CSS."""
    t = get_active_theme()
    s = get_active_style()
    style_name = get_active_style_name()
    is_dark = bool(t["is_dark"])
    save_btn_text = "#052E16" if is_dark else "#FFFFFF"
    in_idle_bg = "#052E16" if is_dark else "#ECFDF5"
    in_idle_text = "#86EFAC" if is_dark else "#15803D"
    out_idle_bg = "#450A0A" if is_dark else "#FEF2F2"
    out_idle_text = "#FCA5A5" if is_dark else "#B91C1C"
    clear_bg = "#1E293B" if is_dark else "#FFFFFF"
    clear_text = "#F8FAFC" if is_dark else "#334155"
    clear_border = "#64748B" if is_dark else "#94A3B8"

    # Style-specific surface & card variations (always respecting active Theme contrast)
    container_bg = t["container_bg"]
    container_backdrop = ""
    card_extra_css = "box-shadow: 0 2px 10px rgba(15, 23, 42, 0.06);"
    table_extra_css = ""
    bahi_paper_css = ""
    big_touch_css = ""
    glass_header_css = ""

    container_max_width = "1320px" if s["card_mode"] == "wide-desk" else "1020px"
    extra_style_css = ""

    if s["card_mode"] == "double-border":  # Bahi-Khata
        if not is_dark:
            container_bg = "#FFFDF7"
            bahi_paper_css = """
            .stApp {
                background: linear-gradient(135deg, #FEF9EC 0%, #FDF4DC 100%) !important;
            }
            """
        card_extra_css = (
            f"border: 3px double {t['border_light']}; "
            f"border-left: 5px solid {t['primary']}; "
            "box-shadow: none;"
        )
    elif s["card_mode"] == "flat-border":  # Compact Pro
        card_extra_css = "box-shadow: none;"
    elif s["card_mode"] == "minimal-line":  # Minimal Paper
        card_extra_css = (
            f"border: none; border-top: 2px solid {t['primary']}; "
            f"border-bottom: 1px solid {t['border_light']}; box-shadow: none;"
        )
    elif s["card_mode"] == "bold-sharp":  # Bold Sharp
        card_extra_css = (
            f"border: 2px solid {t['primary']}; "
            f"box-shadow: 4px 4px 0px {t['primary']};"
        )
        extra_style_css = f"""
        .block-container h1, .block-container h2, .block-container h3 {{
            text-transform: uppercase;
            letter-spacing: 0.03em;
        }}
        div.stButton > button, div.stDownloadButton > button {{
            box-shadow: 3px 3px 0px {t['text_dark']} !important;
        }}
        """
    elif s["card_mode"] == "pill-soft":  # Pill Rounded
        card_extra_css = "box-shadow: 0 6px 20px rgba(15, 23, 42, 0.07);"
    elif s["card_mode"] == "wide-desk":  # Wide Desk
        card_extra_css = "box-shadow: 0 1px 4px rgba(15, 23, 42, 0.05);"
    elif s["card_mode"] == "classic-statement":  # Newspaper Classic
        card_extra_css = (
            f"border: 1px solid {t['border_light']}; "
            f"border-top: 3px solid {t['primary']}; "
            f"border-bottom: 2px solid {t['primary']}; box-shadow: none;"
        )
    elif s["card_mode"] == "glass":  # Soft Glass
        container_bg = "rgba(19, 28, 46, 0.78)" if is_dark else "rgba(255, 255, 255, 0.72)"
        container_backdrop = (
            "backdrop-filter: blur(12px); -webkit-backdrop-filter: blur(12px);"
        )
        card_extra_css = (
            "backdrop-filter: blur(10px); -webkit-backdrop-filter: blur(10px); "
            "box-shadow: 0 8px 24px rgba(15, 23, 42, 0.09);"
        )
        glass_header_css = (
            "backdrop-filter: blur(8px); -webkit-backdrop-filter: blur(8px);"
        )
    elif s["card_mode"] == "bold-touch":  # Big Touch
        card_extra_css = "box-shadow: 0 4px 16px rgba(15, 23, 42, 0.1); border-width: 2px;"
        big_touch_css = f"""
        .stApp input, .stApp textarea {{
            font-size: 1.08rem !important;
        }}
        div[data-baseweb="input"] > div,
        div[data-baseweb="select"] > div {{
            min-height: 50px !important;
        }}
        @media (max-width: 820px) {{
            div[data-testid="stHorizontalBlock"] {{
                flex-direction: column !important;
                gap: 0.75rem !important;
            }}
            div[data-testid="stHorizontalBlock"] > div[data-testid="stColumn"] {{
                width: 100% !important;
                flex: 1 1 100% !important;
            }}
        }}
        """

    if s["table_mode"] == "ruled":  # Bahi-Khata ruled ledger lines
        table_header_bg = t["tint_panel"] if not is_dark else t["table_header_bg"]
        table_header_fg = t["primary"] if not is_dark else t["table_header_text"]
        table_extra_css = f"""
        table.ph-table thead th {{
            background: {table_header_bg} !important;
            color: {table_header_fg} !important;
            border-bottom: 2px solid {t['primary']} !important;
        }}
        table.ph-table tbody tr:nth-child(even) {{
            background: transparent !important;
        }}
        table.ph-table td {{
            border-top: 1px solid {t['border_light']} !important;
            font-family: {s['number_font_family']} !important;
            font-variant-numeric: tabular-nums;
        }}
        """
    elif s["table_mode"] == "compact":
        table_extra_css = """
        table.ph-table thead th {
            padding: 6px 8px !important;
            font-size: 0.8rem !important;
        }
        """

    kpi_card_bg = (
        ("rgba(19, 28, 46, 0.72)" if is_dark else "rgba(255, 255, 255, 0.72)")
        if s["card_mode"] == "glass"
        else t["panel_bg"]
    )
    kpi_grid_min = "230px" if style_name == "Big Touch" else ("145px" if style_name == "Compact Pro" else "175px")

    dark_widget_css = ""
    if is_dark:
        dark_widget_css = f"""
        /* Dark theme readability overrides for native Streamlit widgets */
        .block-container h1,
        .block-container h2,
        .block-container h3,
        .block-container h4,
        .block-container p,
        .block-container label,
        .block-container [data-testid="stCaptionContainer"],
        .block-container [data-testid="stMarkdownContainer"] {{
            color: {t['text_dark']} !important;
        }}
        .ph-page-header,
        .ph-page-header * {{
            color: #FFFFFF !important;
        }}
        div[data-testid="stMetricLabel"],
        div[data-testid="stMetricLabel"] * {{
            color: {t['text_muted']} !important;
        }}
        div[data-testid="stMetricValue"],
        div[data-testid="stMetricValue"] * {{
            color: {t['text_dark']} !important;
        }}
        /* Inputs, Date Input, Selectbox & Multiselect */
        div[data-baseweb="input"] > div,
        div[data-baseweb="base-input"] > div,
        div[data-baseweb="select"] > div {{
            background-color: {t['input_bg']} !important;
            color: {t['input_text']} !important;
            border-color: {t['input_border']} !important;
        }}
        div[data-baseweb="input"] input,
        div[data-baseweb="base-input"] input,
        div[data-baseweb="select"] input,
        div[data-baseweb="select"] span,
        textarea {{
            color: {t['input_text']} !important;
            -webkit-text-fill-color: {t['input_text']} !important;
        }}
        div[data-baseweb="input"] svg,
        div[data-baseweb="select"] svg {{
            fill: {t['text_muted']} !important;
        }}
        div[data-testid="stNumberInput"] button {{
            background-color: #1E293B !important;
            color: #F8FAFC !important;
            border-color: #475569 !important;
        }}
        /* BaseWeb Popover / Selectbox Dropdown / Calendar Popup */
        div[data-baseweb="popover"],
        div[data-baseweb="popover"] > div,
        div[data-baseweb="menu"],
        ul[role="listbox"],
        div[data-baseweb="calendar"] {{
            background-color: #1E293B !important;
            color: #F8FAFC !important;
            border: 1px solid #475569 !important;
        }}
        ul[role="listbox"] li,
        li[role="option"],
        div[data-baseweb="calendar"] * {{
            color: #F8FAFC !important;
        }}
        li[role="option"]:hover,
        li[aria-selected="true"] {{
            background-color: #0F766E !important;
            color: #FFFFFF !important;
        }}
        /* Checkboxes, Radios, Expander Body, File Uploader */
        div[data-testid="stCheckbox"] label span,
        div[data-testid="stRadio"] label span {{
            color: {t['text_dark']} !important;
        }}
        details[data-testid="stExpander"] {{
            background-color: {t['panel_bg']} !important;
            border-color: {t['border_light']} !important;
        }}
        section[data-testid="stFileUploadDropzone"] {{
            background-color: {t['input_bg']} !important;
            border: 1px dashed {t['input_border']} !important;
            color: {t['text_dark']} !important;
        }}
        section[data-testid="stFileUploadDropzone"] * {{
            color: {t['text_dark']} !important;
        }}
        section[data-testid="stFileUploadDropzone"] button {{
            background-color: #1E293B !important;
            color: #F8FAFC !important;
            border: 1px solid #64748B !important;
        }}
        /* Alerts & Toasts */
        div[data-testid="stAlert"] {{
            background-color: #1E293B !important;
            color: #F8FAFC !important;
            border: 1px solid #475569 !important;
        }}
        div[data-testid="stAlert"] * {{
            color: #F8FAFC !important;
        }}
        div[data-testid="stToast"] {{
            background-color: #1E293B !important;
            color: #F8FAFC !important;
            border: 1px solid #475569 !important;
        }}
        div[data-testid="stToast"] * {{
            color: #F8FAFC !important;
        }}
        /* Secondary / default buttons in main container */
        .block-container div.stButton > button[kind="secondary"] {{
            background-color: #1E293B !important;
            color: #F8FAFC !important;
            border: 1px solid #475569 !important;
        }}
        /* Sidebar expander for Theme Chooser inside Dark sidebar */
        section[data-testid="stSidebar"] details[data-testid="stExpander"] {{
            background-color: rgba(15, 23, 42, 0.75) !important;
            border-color: rgba(255, 255, 255, 0.25) !important;
        }}
        section[data-testid="stSidebar"] details[data-testid="stExpander"] > summary {{
            background-color: rgba(255, 255, 255, 0.1) !important;
            color: #FFFFFF !important;
        }}
        """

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

        /* Top Navigation bar support (Big Touch) */
        header[data-testid="stHeader"] {{
            background: transparent !important;
        }}
        [data-testid="stTopNav"] {{
            background: linear-gradient(90deg, {t['sidebar_start']} 0%, {t['sidebar_end']} 100%) !important;
            border-radius: 0 0 {s['radius_panel']} {s['radius_panel']};
            padding: 4px 10px;
        }}
        [data-testid="stTopNav"] * {{
            color: {t['sidebar_text']} !important;
            font-size: {'1.02rem' if style_name == 'Big Touch' else '0.92rem'} !important;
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
        {bahi_paper_css}

        .block-container {{
            background: {container_bg};
            {container_backdrop}
            border-radius: {s['radius_panel']};
            padding: {s['container_padding']};
            margin-top: 0.75rem;
            margin-bottom: 1.5rem;
            max-width: {container_max_width};
            box-shadow: {'0 8px 30px rgba(15, 23, 42, 0.1)' if s['card_mode'] == 'glass' else ('6px 6px 0px ' + t['primary'] if s['card_mode'] == 'bold-sharp' else '0 6px 26px rgba(15, 23, 42, 0.08)')};
            border: {'3px double ' + t['border_light'] if s['card_mode'] == 'double-border' else ('2px solid ' + t['primary'] if s['card_mode'] == 'bold-sharp' else '1px solid var(--ph-border)')};
            animation: phFadeIn 0.2s ease-out;
        }}
        {extra_style_css}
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
        section[data-testid="stSidebar"] details[data-testid="stExpander"] {{
            background: rgba(0, 0, 0, 0.18) !important;
            border: 1px solid rgba(255, 255, 255, 0.25) !important;
        }}
        section[data-testid="stSidebar"] details[data-testid="stExpander"] > summary {{
            background: rgba(255, 255, 255, 0.12) !important;
            color: #FFFFFF !important;
        }}
        section[data-testid="stSidebar"] div[data-baseweb="select"] > div {{
            background: rgba(15, 23, 42, 0.55) !important;
            border-color: rgba(255, 255, 255, 0.35) !important;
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

        /* Page Header variants (banner / title-strip / thin-bar / glass / big) */
        .ph-page-header {{
            border-radius: {s['radius_panel']};
            padding: {'0.55rem 0.9rem' if s['header_mode'] == 'thin-bar' else ('1.2rem 1.4rem' if s['header_mode'] == 'big-banner' else '1rem 1.25rem')};
            margin-bottom: {s['block_gap']};
            color: #FFFFFF;
            box-shadow: {'none' if s['header_mode'] in ('thin-bar', 'title-strip') else '0 4px 16px rgba(15, 23, 42, 0.18)'};
            display: flex;
            align-items: center;
            gap: 14px;
            {glass_header_css}
        }}
        .ph-page-header-strip {{
            background: {t['tint_panel']} !important;
            color: {t['text_dark']} !important;
            border: 1px solid {t['border_light']};
            border-bottom: 3px double {t['primary']};
            box-shadow: none !important;
        }}
        .ph-page-header-strip .ph-page-header-icon {{
            background: {t['primary']};
            color: #FFFFFF !important;
        }}
        .ph-page-header-strip .ph-page-header-title {{
            color: {t['primary'] if not is_dark else t['text_dark']} !important;
            font-family: {s['heading_font_family']} !important;
        }}
        .ph-page-header-strip .ph-page-header-sub {{
            color: {t['text_muted']} !important;
        }}
        .ph-page-header-icon {{
            font-size: {'1.35rem' if s['header_mode'] == 'thin-bar' else '2rem'};
            line-height: 1;
            background: rgba(255, 255, 255, 0.18);
            width: {'38px' if s['header_mode'] == 'thin-bar' else '52px'};
            height: {'38px' if s['header_mode'] == 'thin-bar' else '52px'};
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
            font-size: {'0.8rem' if s['header_mode'] == 'thin-bar' else '0.9rem'};
            margin: 3px 0 0 0;
            color: rgba(255, 255, 255, 0.92) !important;
        }}

        /* Rounded tinted panels for forms & containers */
        div[data-testid="stForm"],
        div[data-testid="stVerticalBlockBorderWrapper"] {{
            background-color: var(--ph-tint);
            border: {'3px double ' + t['border_light'] if s['card_mode'] == 'double-border' else '1px solid var(--ph-border)'};
            border-top: 4px solid var(--ph-primary);
            border-radius: {s['radius_card']};
            padding: {'0.6rem 0.75rem' if style_name == 'Compact Pro' else '0.9rem 1rem'};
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
            grid-template-columns: repeat(auto-fit, minmax({kpi_grid_min}, 1fr));
            gap: {'8px' if style_name == 'Compact Pro' else '12px'};
            margin: 6px 0 12px 0;
        }}
        .ph-kpi-card {{
            background: {kpi_card_bg};
            border: 1px solid var(--ph-border);
            border-left: 5px solid var(--ph-primary);
            border-radius: {s['radius_card']};
            padding: {'9px 11px' if style_name == 'Compact Pro' else '12px 14px'};
            {card_extra_css}
        }}
        .ph-kpi-label {{
            font-size: {'0.76rem' if style_name == 'Compact Pro' else '0.82rem'};
            font-weight: 600;
            color: var(--ph-muted);
            margin-bottom: 4px;
        }}
        .ph-kpi-value {{
            font-size: {'1.5rem' if style_name == 'Big Touch' else ('1.15rem' if style_name == 'Compact Pro' else '1.32rem')};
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
            background-color: {kpi_card_bg};
            border: 1px solid var(--ph-border);
            border-left: 5px solid var(--ph-primary);
            border-radius: {s['radius_card']};
            padding: 12px 14px;
            {card_extra_css}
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
            padding: {'6px 10px' if style_name == 'Compact Pro' else '8px 14px'} !important;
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
            padding: {'8px 12px' if style_name == 'Compact Pro' else '10px 14px'} !important;
        }}

        /* Base Buttons */
        div.stButton > button,
        div.stDownloadButton > button,
        div[data-testid="stFormSubmitButton"] > button,
        div[data-testid="stPopover"] > button {{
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
            color: {save_btn_text} !important;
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
            background-color: {clear_bg} !important;
            border: 2px solid {clear_border} !important;
            color: {clear_text} !important;
        }}
        div[data-testid="stElementContainer"]:has(.ph-btn-in-active) + div[data-testid="stElementContainer"] button,
        div.element-container:has(.ph-btn-in-active) + div.element-container button {{
            background-color: var(--ph-in) !important;
            border: 2px solid var(--ph-in) !important;
            color: {save_btn_text} !important;
            min-height: {s['toggle_height']} !important;
            font-size: 1.05rem !important;
        }}
        div[data-testid="stElementContainer"]:has(.ph-btn-in-idle) + div[data-testid="stElementContainer"] button,
        div.element-container:has(.ph-btn-in-idle) + div.element-container button {{
            background-color: {in_idle_bg} !important;
            border: 2px solid var(--ph-in) !important;
            color: {in_idle_text} !important;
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
            background-color: {out_idle_bg} !important;
            border: 2px solid var(--ph-out) !important;
            color: {out_idle_text} !important;
            min-height: {s['toggle_height']} !important;
            font-size: 1.05rem !important;
        }}

        /* Read-only Styled Summary Table (<200 rows) */
        .ph-table-scroll {{
            width: 100%;
            overflow-x: auto;
            border-radius: {s['radius_card']};
            border: {'2px solid ' + t['primary'] if s['table_mode'] == 'ruled' else '1px solid var(--ph-border)'};
            box-shadow: {'none' if s['card_mode'] in ('double-border', 'flat-border') else '0 2px 10px rgba(15, 23, 42, 0.06)'};
            margin: 6px 0 14px 0;
            background: {kpi_card_bg};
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
        {table_extra_css}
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

        {dark_widget_css}
        {big_touch_css}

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
    show_look_control: bool = False,
) -> None:
    """Render page header (banner or title-strip per active Style) + on-page Look / रूप popover."""
    t = get_active_theme()
    s = get_active_style()
    grads = t["header_gradients"]
    c1, c2 = grads.get(group, grads["entry"])

    if show_look_control:
        try:
            from streamlit.runtime.scriptrunner import get_script_run_ctx

            has_ctx = get_script_run_ctx() is not None
        except Exception:
            has_ctx = False

        if has_ctx:
            cur_theme = get_active_theme_name()
            cur_style = get_active_style_name()
            st.session_state["_page_look_theme"] = cur_theme
            st.session_state["_page_look_style"] = cur_style

            top_left, top_right = st.columns([4.6, 1.4], vertical_alignment="center")
            with top_left:
                st.caption(
                    f"Paisa Hisaab / पैसा हिसाब  |  {cur_style} · {cur_theme}"
                )
            with top_right:
                with st.popover("🎨 Look / रूप", width="stretch"):
                    st.selectbox(
                        "Theme / थीम",
                        options=list(THEMES.keys()),
                        key="_page_look_theme",
                        on_change=_sync_theme_from_page,
                    )
                    st.selectbox(
                        "Style / रूप",
                        options=list(STYLES.keys()),
                        key="_page_look_style",
                        on_change=_sync_style_from_page,
                    )
                    st.button(
                        "Reset Defaults / डिफ़ॉल्ट",
                        key="_page_look_reset",
                        on_click=_reset_look_defaults,
                        width="stretch",
                    )

    sub_html = f'<p class="ph-page-header-sub">{esc(subtitle)}</p>' if subtitle else ""
    if s["header_mode"] == "title-strip":
        st.markdown(
            f"""
            <div class="ph-page-header ph-page-header-strip">
                <div class="ph-page-header-icon">{esc(icon)}</div>
                <div>
                    <h1 class="ph-page-header-title">{esc(title)}</h1>
                    {sub_html}
                </div>
            </div>
            """,
            unsafe_allow_html=True,
        )
    else:
        banner_bg = (
            f"linear-gradient(135deg, {c1}E6 0%, {c2}CC 100%)"
            if s["header_mode"] == "glass-banner"
            else f"linear-gradient(135deg, {c1} 0%, {c2} 100%)"
        )
        st.markdown(
            f"""
            <div class="ph-page-header" style="background: {banner_bg};">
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

    # Note: st.dataframe uses light-base canvas grid when base="light" in config.toml,
    # so keep crisp high-contrast light-canvas colors here regardless of Dark outer chrome.
    light_theme = THEMES["Teal Blue"]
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


def logout_callback() -> None:
    """Reset login state on logout button click."""
    st.session_state["auth_logged_in"] = False


def require_auth() -> bool:
    """Render password login screen with 5-attempt lockout until authenticated."""
    st.session_state.setdefault("auth_logged_in", False)
    st.session_state.setdefault("auth_failed_attempts", 0)
    st.session_state.setdefault("auth_lockout_until", 0.0)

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

    try:
        expected_password = db.get_app_password()
    except db.ConfigError as exc:
        st.error(str(exc))
        st.info(
            "Step-by-step fix / समाधान:\n"
            "1. Open `.streamlit/secrets.toml` in your project folder.\n"
            "2. Fill in `SUPABASE_URL`, `SUPABASE_SECRET_KEY`, and `APP_PASSWORD`.\n"
            "3. Save the file and refresh this page."
        )
        return False

    now = time.time()
    lockout_until = float(st.session_state.get("auth_lockout_until", 0.0))

    if lockout_until > 0 and now >= lockout_until:
        st.session_state["auth_lockout_until"] = 0.0
        st.session_state["auth_failed_attempts"] = 0
        lockout_until = 0.0

    if lockout_until > now:
        remaining = math.ceil(lockout_until - now)
        st.error(
            f"Too many wrong password attempts. Please wait {remaining} seconds before trying again. / "
            f"5 बार गलत पासवर्ड डाला गया। कृपया {remaining} सेकंड बाद फिर कोशिश करें।"
        )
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
        if hmac.compare_digest(entered, expected_password):
            st.session_state["auth_logged_in"] = True
            st.session_state["auth_failed_attempts"] = 0
            st.session_state["auth_lockout_until"] = 0.0
            st.rerun()
        else:
            attempts = int(st.session_state.get("auth_failed_attempts", 0)) + 1
            st.session_state["auth_failed_attempts"] = attempts
            if attempts >= MAX_LOGIN_ATTEMPTS:
                st.session_state["auth_lockout_until"] = time.time() + LOCKOUT_SECONDS
                st.error(
                    f"5 wrong attempts. Locked for {LOCKOUT_SECONDS} seconds. / "
                    f"5 बार गलत पासवर्ड। {LOCKOUT_SECONDS} सेकंड के लिए लॉक।"
                )
            else:
                left = MAX_LOGIN_ATTEMPTS - attempts
                st.error(
                    f"Wrong password. {left} attempt(s) left. / "
                    f"गलत पासवर्ड। {left} मौका बाकी।"
                )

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
