"""Pytest suite for Paisa Hisaab (Steps 1, 2, Safety & Cleanup, and Step 3 Wallets)."""

from __future__ import annotations

import io
import json
import os
import sys
from contextlib import ExitStack
from datetime import date, datetime, timedelta
from decimal import Decimal
from pathlib import Path
from unittest.mock import patch

import openpyxl
import pandas as pd
import pytest
import streamlit as st
from streamlit.testing.v1 import AppTest

PROJECT_DIR = Path(__file__).resolve().parent.parent
if str(PROJECT_DIR) not in sys.path:
    sys.path.insert(0, str(PROJECT_DIR))

import db  # noqa: E402
import importer  # noqa: E402
import ui  # noqa: E402


@pytest.fixture(autouse=True)
def _reset_auth_before_each_test():
    ui.reset_global_auth_state()
    yield
    ui.reset_global_auth_state()


def _sample_accounts() -> list[dict]:
    return [
        {
            "id": "a_cash",
            "name": "Cash / नकद",
            "account_type": "Cash",
            "opening_balance": 10000.0,
            "opening_date": "2026-12-01",
            "is_active": True,
        },
        {
            "id": "a_bank",
            "name": "Bank / बैंक",
            "account_type": "Bank",
            "opening_balance": 50000.0,
            "opening_date": None,
            "is_active": True,
        },
        {
            "id": "a_upi",
            "name": "UPI",
            "account_type": "UPI",
            "opening_balance": 0.0,
            "opening_date": None,
            "is_active": True,
        },
        {
            "id": "a_other",
            "name": "Other / अन्य",
            "account_type": "Other",
            "opening_balance": 0.0,
            "opening_date": None,
            "is_active": True,
        },
    ]


def test_format_inr() -> None:
    assert ui.format_inr(0) == "Rs 0"
    assert ui.format_inr(500) == "Rs 500"
    assert ui.format_inr(1250) == "Rs 1,250"
    assert ui.format_inr(125000) == "Rs 1,25,000"
    assert ui.format_inr("125000.00") == "Rs 1,25,000"
    assert ui.format_inr(125000.5) == "Rs 1,25,000.50"
    assert ui.format_inr(-125000) == "-Rs 1,25,000"
    assert ui.format_inr(12345678.9) == "Rs 1,23,45,678.90"
    assert ui.format_inr(None) == "Rs 0"


def test_ist_today() -> None:
    expected = datetime.now(db.IST_TZ).date()
    assert db.get_ist_today() == expected
    assert str(db.IST_TZ) == "Asia/Kolkata"


def test_excel_builder_and_null_columns() -> None:
    df_tx = pd.DataFrame(
        [
            {
                "id": "1",
                "amount": 125000.0,
                "person_id": None,
                "remarks": float("nan"),
                "created_at": pd.Timestamp("2026-12-16T10:00:00Z"),
            }
        ]
    )
    df_empty = pd.DataFrame(columns=["id", "name"])
    raw = ui.build_excel_bytes(
        {
            "ph_transactions": df_tx,
            "ph_categories": df_empty,
            "ph_people": df_empty,
            "ph_opening_balances": df_empty,
            "ph_accounts": df_empty,
            "ph_transfers": df_empty,
            "ph_import_batches": df_empty,
            "ph_nikasi_settlements": df_empty,
        }
    )
    wb = openpyxl.load_workbook(io.BytesIO(raw))
    assert wb.sheetnames == [
        "ph_transactions",
        "ph_categories",
        "ph_people",
        "ph_opening_balances",
        "ph_accounts",
        "ph_transfers",
        "ph_import_batches",
        "ph_nikasi_settlements",
    ]
    assert wb["ph_transactions"]["B2"].value == 125000.0


def test_config_fallback_and_url_normalization() -> None:
    assert db.is_placeholder_value("https://your-project-id.supabase.co")
    assert db.is_placeholder_value("sb_secret_your_secret_key_here")
    assert not db.is_placeholder_value("sb_secret_real_123")
    assert (
        db._normalize_supabase_url("https://abc.supabase.co/rest/v1/")
        == "https://abc.supabase.co"
    )
    with patch.dict(os.environ, {"TEST_KEY_PH": "env_val"}):
        assert db.get_setting("TEST_KEY_PH") == "env_val"


def test_khata_math_and_protections() -> None:
    assert db.is_protected_category(db.CAT_PURANA_HISAAB)
    assert db.is_protected_category(db.CAT_COUNTER_NIKASI)
    assert db.is_protected_category(db.CAT_UDHAAR_DIYA)
    assert not db.is_protected_category("Business / व्यापार")

    assert db.category_requires_person(db.CAT_ADVANCE_DIYA)
    assert db.category_requires_person(db.CAT_UDHAAR_LIYA)
    assert db.category_requires_person(db.CAT_COUNTER_NIKASI)
    assert not db.category_requires_person(db.CAT_PURANA_HISAAB)

    people = [
        {"id": "p1", "name": "Ramesh", "person_type": "Staff", "is_active": True},
        {"id": "p2", "name": "Suresh", "person_type": "Party", "is_active": True},
    ]
    opening = [
        {
            "id": "ob1",
            "person_id": "p1",
            "kind": "Lena",
            "amount": 1000,
            "as_of": "2026-12-01",
            "remarks": "Old",
        },
        {
            "id": "ob2",
            "person_id": "p1",
            "kind": "Dena",
            "amount": 400,
            "as_of": "2026-12-01",
            "remarks": "Old Dena",
        },
    ]
    txns = [
        {
            "id": "t1",
            "txn_date": "2026-12-05",
            "direction": "Out",
            "amount": 500,
            "category_name": db.CAT_ADVANCE_DIYA,
            "person_id": "p1",
            "created_at": "2026-12-05T10:00:00Z",
        },
        {
            "id": "t2",
            "txn_date": "2026-12-06",
            "direction": "In",
            "amount": 200,
            "category_name": db.CAT_ADVANCE_WAPAS,
            "person_id": "p1",
            "created_at": "2026-12-06T10:00:00Z",
        },
        {
            "id": "t3",
            "txn_date": "2026-12-07",
            "direction": "Out",
            "amount": 1500,
            "category_name": db.CAT_UDHAAR_DIYA,
            "person_id": "p1",
            "created_at": "2026-12-07T10:00:00Z",
        },
        {
            "id": "t4",
            "txn_date": "2026-12-08",
            "direction": "In",
            "amount": 300,
            "category_name": db.CAT_UDHAAR_WAPAS,
            "person_id": "p1",
            "created_at": "2026-12-08T10:00:00Z",
        },
        {
            "id": "t5",
            "txn_date": "2026-12-09",
            "direction": "In",
            "amount": 2000,
            "category_name": db.CAT_UDHAAR_LIYA,
            "person_id": "p1",
            "created_at": "2026-12-09T10:00:00Z",
        },
        {
            "id": "t6",
            "txn_date": "2026-12-10",
            "direction": "Out",
            "amount": 500,
            "category_name": db.CAT_UDHAAR_CHUKAYA,
            "person_id": "p1",
            "created_at": "2026-12-10T10:00:00Z",
        },
        {
            "id": "t7",
            "txn_date": "2026-12-11",
            "direction": "In",
            "amount": 9999,
            "category_name": db.CAT_PURANA_HISAAB,
            "person_id": "p1",
            "created_at": "2026-12-11T10:00:00Z",
        },
        {
            "id": "t8",
            "txn_date": "2026-12-11",
            "direction": "In",
            "amount": 500,
            "category_name": db.CAT_UDHAAR_WAPAS,
            "person_id": "p2",
            "created_at": "2026-12-11T10:00:00Z",
        },
    ]

    summary = db.compute_khata_summary(people, opening, txns)
    by_pid = {r["person_id"]: r for r in summary}

    assert by_pid["p1"]["lena_hai"] == Decimal("2500.00")
    assert by_pid["p1"]["dena_hai"] == Decimal("1900.00")
    assert by_pid["p2"]["lena_hai"] == Decimal("-500.00")
    assert by_pid["p2"]["dena_hai"] == Decimal("0.00")

    ledger, purana = db.build_person_khata_ledger("p1", opening, txns)
    assert len(ledger) == 8
    assert ledger[-1]["running_lena"] == Decimal("2500.00")
    assert ledger[-1]["running_dena"] == Decimal("1900.00")
    assert len(purana) == 1
    assert purana[0]["id"] == "t7"

    protected_cats = [
        {"id": "c_ph", "name": db.CAT_PURANA_HISAAB, "direction_type": "Both", "is_active": True}
    ]
    with patch("db.fetch_categories", return_value=protected_cats):
        with pytest.raises(ValueError):
            db.update_category("c_ph", "Renamed", "Both", True)
        with pytest.raises(ValueError):
            db.set_category_active("c_ph", False)

    req_cats = [
        {"id": "c_cn", "name": db.CAT_COUNTER_NIKASI, "direction_type": "Out", "is_active": True}
    ]
    with (
        patch("db.fetch_categories", return_value=req_cats),
        patch("db.fetch_accounts", return_value=_sample_accounts()),
    ):
        with pytest.raises(ValueError):
            db._validate_txn_fields(
                date(2026, 12, 16), "Out", 100, "c_cn", account_id="a_cash", person_id=None
            )

    with (
        patch("db.fetch_categories", return_value=req_cats),
        patch("db.fetch_transactions", return_value=[]) as mock_fetch_tx,
    ):
        db.fetch_counter_nikasi_entries()
        assert mock_fetch_tx.call_args.kwargs["direction"] == "Out"


def test_wallet_balance_rule_and_statement() -> None:
    accounts = _sample_accounts()
    cash_acc = accounts[0]  # opening_balance = 10000, opening_date = 2026-12-01
    bank_acc = accounts[1]  # opening_balance = 50000, opening_date = None

    txns = [
        # Dated BEFORE Cash opening_date (2026-12-01) -> must be IGNORED for Cash
        {
            "id": "t_old",
            "txn_date": "2026-11-30",
            "direction": "In",
            "amount": 9999,
            "account_id": "a_cash",
            "category_name": "Business / व्यापार",
            "created_at": "2026-11-30T10:00:00Z",
        },
        # Dated ON Cash opening_date -> INCLUDED
        {
            "id": "t_on",
            "txn_date": "2026-12-01",
            "direction": "In",
            "amount": 2000,
            "account_id": "a_cash",
            "category_name": "Business / व्यापार",
            "created_at": "2026-12-01T10:00:00Z",
        },
        # Advance Diya (Out) -> affects Cash wallet
        {
            "id": "t_adv",
            "txn_date": "2026-12-05",
            "direction": "Out",
            "amount": 500,
            "account_id": "a_cash",
            "category_name": db.CAT_ADVANCE_DIYA,
            "created_at": "2026-12-05T10:00:00Z",
        },
        # Udhaar Wapas (In) -> affects Bank wallet (empty opening_date)
        {
            "id": "t_udhaar",
            "txn_date": "2026-11-15",
            "direction": "In",
            "amount": 1500,
            "account_id": "a_bank",
            "category_name": db.CAT_UDHAAR_WAPAS,
            "created_at": "2026-11-15T10:00:00Z",
        },
        # Dated AFTER cutoff 2026-12-10 -> excluded when as_of_date = 2026-12-10
        {
            "id": "t_future",
            "txn_date": "2026-12-15",
            "direction": "Out",
            "amount": 400,
            "account_id": "a_cash",
            "category_name": "Ghar Kharch / घर खर्च",
            "created_at": "2026-12-15T10:00:00Z",
        },
    ]

    transfers = [
        # Before Cash opening_date -> ignored for Cash, included for Bank (opening_date=None)
        {
            "id": "tr_old",
            "transfer_date": "2026-11-25",
            "from_account_id": "a_bank",
            "to_account_id": "a_cash",
            "from_account_name": "Bank / बैंक",
            "to_account_name": "Cash / नकद",
            "amount": 1000,
            "remarks": "Old transfer",
            "created_at": "2026-11-25T10:00:00Z",
        },
        # Bank -> Cash on 2026-12-06: +3000 to Cash, -3000 from Bank
        {
            "id": "tr_in",
            "transfer_date": "2026-12-06",
            "from_account_id": "a_bank",
            "to_account_id": "a_cash",
            "from_account_name": "Bank / बैंक",
            "to_account_name": "Cash / नकद",
            "amount": 3000,
            "remarks": "ATM withdraw",
            "created_at": "2026-12-06T10:00:00Z",
        },
        # Cash -> UPI on 2026-12-08: -1000 from Cash
        {
            "id": "tr_out",
            "transfer_date": "2026-12-08",
            "from_account_id": "a_cash",
            "to_account_id": "a_upi",
            "from_account_name": "Cash / नकद",
            "to_account_name": "UPI",
            "amount": 1000,
            "remarks": "Cash deposit",
            "created_at": "2026-12-08T10:00:00Z",
        },
    ]

    # On 2026-12-10: Cash = 10000 + 2000 - 500 + 3000 - 1000 = 13500
    cash_res = db.compute_wallet_balance(
        cash_acc, txns, transfers, as_of_date=date(2026, 12, 10)
    )
    assert cash_res["balance"] == Decimal("13500.00")

    # On 2026-12-15: includes t_future (-400) -> 13100
    cash_later = db.compute_wallet_balance(
        cash_acc, txns, transfers, as_of_date=date(2026, 12, 15)
    )
    assert cash_later["balance"] == Decimal("13100.00")

    # Bank (opening_date=None): 50000 + 1500 - 1000 - 3000 = 47500
    bank_res = db.compute_wallet_balance(
        bank_acc, txns, transfers, as_of_date=date(2026, 12, 10)
    )
    assert bank_res["balance"] == Decimal("47500.00")

    # Wallet statement excludes 2 pre-opening entries for Cash and keeps running balance accurate
    stmt_rows, ignored = db.build_wallet_statement(cash_acc, txns, transfers)
    assert ignored == 2
    assert stmt_rows[0]["entry_type"] == "Opening Balance / ओपनिंग बैलेंस"
    assert stmt_rows[-1]["running_balance"] == Decimal("13100.00")

    # Daily In/Out summary uses ph_transactions only (never transfers or ph_opening_balances)
    class _FakeExec:
        def __init__(self, data):
            self.data = data

    class _FakeQuery:
        def __init__(self, data):
            self._data = data

        def select(self, *args, **kwargs):
            return self

        def eq(self, *args, **kwargs):
            return self

        def range(self, *args, **kwargs):
            return self

        def execute(self):
            return _FakeExec(self._data)

    class _FakeClient:
        def table(self, name):
            assert name == "ph_transactions"
            return _FakeQuery([{"direction": "In", "amount": 2000}])

    with patch("db.get_supabase", return_value=_FakeClient()):
        daily = db.fetch_today_summary(date(2026, 12, 6))
        assert daily["total_in"] == Decimal("2000.00")
        assert daily["total_out"] == Decimal("0.00")


def test_backfill_payment_mode_mapping() -> None:
    accounts = _sample_accounts()
    assert db.map_payment_mode_to_account_id("Cash", accounts) == "a_cash"
    assert db.map_payment_mode_to_account_id("Bank", accounts) == "a_bank"
    assert db.map_payment_mode_to_account_id("UPI", accounts) == "a_upi"
    assert db.map_payment_mode_to_account_id("Other", accounts) == "a_other"
    assert db.map_payment_mode_to_account_id(None, accounts) == "a_other"
    assert db.map_payment_mode_to_account_id("Cheque", accounts) == "a_other"
    assert db.get_default_cash_account_id(accounts) == "a_cash"


def test_transfer_and_wallet_validation() -> None:
    # Same wallet transfer must fail
    with pytest.raises(ValueError):
        db._validate_transfer_fields(date(2026, 12, 16), "a_cash", "a_cash", 500)

    # Amount <= 0 must fail
    with pytest.raises(ValueError):
        db._validate_transfer_fields(date(2026, 12, 16), "a_cash", "a_bank", 0)
    with pytest.raises(ValueError):
        db._validate_transfer_fields(date(2026, 12, 16), "a_cash", "a_bank", -100)

    # Valid transfer passes
    iso_d, f_id, t_id, amt = db._validate_transfer_fields(
        date(2026, 12, 16), "a_bank", "a_cash", 2500
    )
    assert (iso_d, f_id, t_id, amt) == ("2026-12-16", "a_bank", "a_cash", Decimal("2500.00"))

    # Missing wallet on transaction must fail; valid wallet syncs payment_mode
    cats = [{"id": "c1", "name": "Business / व्यापार", "direction_type": "Both", "is_active": True}]
    with (
        patch("db.fetch_categories", return_value=cats),
        patch("db.fetch_accounts", return_value=_sample_accounts()),
    ):
        with pytest.raises(ValueError):
            db._validate_txn_fields(
                date(2026, 12, 16), "In", 500, "c1", account_id=None
            )
        _, _, acc_id, synced_mode = db._validate_txn_fields(
            date(2026, 12, 16), "In", 500, "c1", account_id="a_upi"
        )
        assert acc_id == "a_upi"
        assert synced_mode == "UPI"

    # Deleting a wallet that has entries must fail
    with patch("db.wallet_has_entries", return_value=True):
        with pytest.raises(ValueError):
            db.delete_account("a_cash")


def test_auth_lockout_and_login() -> None:
    fake_cats = [
        {"id": "c1", "name": "Business / व्यापार", "direction_type": "Both", "is_active": True}
    ]
    fake_summary = {
        "total_in": Decimal("0.00"),
        "total_out": Decimal("0.00"),
        "net": Decimal("0.00"),
    }
    at = AppTest.from_file(str(PROJECT_DIR / "app.py"), default_timeout=10)
    with (
        patch("db.get_app_password", return_value="secret123"),
        patch("db.fetch_today_summary", return_value=fake_summary),
        patch("db.fetch_categories", return_value=fake_cats),
        patch("db.fetch_people", return_value=[]),
        patch("db.fetch_accounts", return_value=_sample_accounts()),
        patch("db.fetch_recent_transactions", return_value=[]),
    ):
        at.run()
        assert not at.exception
        assert len(at.text_input) == 1

        for _ in range(5):
            at.text_input[0].set_value("wrong")
            at.button[0].click().run()
            assert not at.exception
        assert any("locked for 5 minutes" in e.value.lower() for e in at.error)

        ui.reset_global_auth_state()
        at.session_state["auth_lockout_until"] = 0.0
        at.session_state["auth_failed_attempts"] = 0
        at.run()
        at.text_input[0].set_value("secret123")
        at.button[0].click().run()
        assert not at.exception
        assert at.session_state["auth_logged_in"] is True


def test_login_global_lockout_escalating_and_auto_logout() -> None:
    import time as _real_time

    fake_cats = [
        {"id": "c1", "name": "Business / व्यापार", "direction_type": "Both", "is_active": True}
    ]
    fake_summary = {
        "total_in": Decimal("0.00"),
        "total_out": Decimal("0.00"),
        "net": Decimal("0.00"),
    }

    with (
        patch("db.get_app_password", return_value="very_strong_secret_14"),
        patch("db.fetch_today_summary", return_value=fake_summary),
        patch("db.fetch_categories", return_value=fake_cats),
        patch("db.fetch_people", return_value=[]),
        patch("db.fetch_accounts", return_value=_sample_accounts()),
        patch("db.fetch_recent_transactions", return_value=[]),
    ):
        # 1. Process-wide counter & 5-minute lock survive a browser refresh (new AppTest session)
        at1 = AppTest.from_file(str(PROJECT_DIR / "app.py"), default_timeout=10)
        at1.run()
        for _ in range(3):
            at1.text_input[0].set_value("badpass")
            at1.button[0].click().run()
        assert any("2 attempt(s) left" in e.value for e in at1.error)

        at2 = AppTest.from_file(str(PROJECT_DIR / "app.py"), default_timeout=10)
        at2.run()
        at2.text_input[0].set_value("badpass")
        at2.button[0].click().run()
        assert any("1 attempt(s) left" in e.value for e in at2.error)
        at2.text_input[0].set_value("badpass")
        at2.button[0].click().run()
        assert any("locked for 5 minutes" in e.value.lower() for e in at2.error)

        # Even a 3rd fresh browser session is immediately blocked without login form
        at3 = AppTest.from_file(str(PROJECT_DIR / "app.py"), default_timeout=10)
        at3.run()
        assert len(at3.text_input) == 0
        assert any("locked for" in e.value.lower() for e in at3.error)

        # 2. Escalating lock durations capped at 30 minutes (5m -> 10m -> 30m -> 30m)
        state = ui._get_global_auth_state()
        for expected_phrase in ("10 minutes", "30 minutes", "30 minutes"):
            state["lockout_until"] = _real_time.time() - 1.0
            at_esc = AppTest.from_file(str(PROJECT_DIR / "app.py"), default_timeout=10)
            at_esc.run()
            assert len(at_esc.text_input) == 1
            at_esc.text_input[0].set_value("still_wrong")
            at_esc.button[0].click().run()
            assert any(expected_phrase in e.value for e in at_esc.error)

        # 2b. 60 minutes without any failed attempt resets counter & lockout stage to 0
        state["lockout_until"] = _real_time.time() - 1.0
        state["last_failed_at"] = _real_time.time() - (ui.FAILURE_RESET_INACTIVITY_SECONDS + 10)
        at_quiet = AppTest.from_file(str(PROJECT_DIR / "app.py"), default_timeout=10)
        at_quiet.run()
        assert state["failed_attempts"] == 0
        assert state["lockout_stage"] == 0
        at_quiet.text_input[0].set_value("single_wrong_after_quiet")
        at_quiet.button[0].click().run()
        assert any("4 attempt(s) left" in e.value for e in at_quiet.error)

        # 3. Correct login resets global failed attempts & escalation stage back to 0
        state["lockout_until"] = _real_time.time() - 1.0
        at_ok = AppTest.from_file(str(PROJECT_DIR / "app.py"), default_timeout=10)
        at_ok.run()
        at_ok.text_input[0].set_value("very_strong_secret_14")
        at_ok.button[0].click().run()
        assert at_ok.session_state["auth_logged_in"] is True
        assert state["failed_attempts"] == 0
        assert state["lockout_stage"] == 0
        assert state["lockout_until"] == 0.0

        # Logging out & failing once now gives 4 attempts left (escalation was reset)
        at_ok.sidebar.button[0].click().run()
        assert at_ok.session_state["auth_logged_in"] is False
        at_ok.text_input[0].set_value("typo")
        at_ok.button[0].click().run()
        assert any("4 attempt(s) left" in e.value for e in at_ok.error)

        # 4. 60-minute inactivity auto-logout logs user out cleanly
        at_idle = AppTest.from_file(str(PROJECT_DIR / "app.py"), default_timeout=10)
        at_idle.session_state["auth_logged_in"] = True
        at_idle.session_state["auth_last_activity"] = _real_time.time() - (ui.INACTIVITY_TIMEOUT_SECONDS + 10)
        at_idle.run()
        assert not at_idle.exception
        assert at_idle.session_state["auth_logged_in"] is False
        assert any("60 minutes of inactivity" in w.value for w in at_idle.warning)


def test_quick_entry_and_person_required() -> None:
    fake_cats = [
        {"id": "c1", "name": "Business / व्यापार", "direction_type": "Both", "is_active": True},
        {"id": "c2", "name": db.CAT_COUNTER_NIKASI, "direction_type": "Out", "is_active": True},
        {"id": "c3", "name": db.CAT_UDHAAR_WAPAS, "direction_type": "In", "is_active": True},
    ]
    fake_people = [
        {"id": "p1", "name": "Ramesh", "person_type": "Staff", "is_active": True}
    ]
    inserted = []

    def fake_insert(**kwargs):
        inserted.append(kwargs)
        return {"id": f"tx{len(inserted)}", **kwargs}

    def fake_fetch_cats(active_only=True, direction=None):
        if direction == "In":
            return [c for c in fake_cats if c["direction_type"] in ("In", "Both")]
        if direction == "Out":
            return [c for c in fake_cats if c["direction_type"] in ("Out", "Both")]
        return fake_cats

    at = AppTest.from_file(str(PROJECT_DIR / "pages/quick_entry.py"), default_timeout=10)
    at.session_state["auth_logged_in"] = True
    with (
        patch(
            "db.fetch_today_summary",
            return_value={"total_in": 5000, "total_out": 1200, "net": 3800},
        ),
        patch("db.fetch_categories", side_effect=fake_fetch_cats),
        patch("db.fetch_people", return_value=fake_people),
        patch("db.fetch_accounts", return_value=_sample_accounts()),
        patch("db.fetch_recent_transactions", return_value=[]),
        patch("db.get_closed_dates", return_value=set()),
        patch("db.insert_transaction", side_effect=fake_insert),
    ):
        at.run()
        assert not at.exception
        # Defaults to Cash wallet
        assert at.session_state["qe_account_id"] == "a_cash"

        at.selectbox(key="qe_category_id").set_value("c2")
        at.number_input(key="qe_amount").set_value(500.0)
        save_btn = [b for b in at.button if b.label == "Save / सेव करें"][0]
        save_btn.click().run()
        assert not at.exception
        assert len(inserted) == 0
        assert any("Person is required" in e.value for e in at.error)

        at.selectbox(key="qe_person_id").set_value("p1")
        at.selectbox(key="qe_account_id").set_value("a_bank")
        at.text_input(key="qe_purpose").set_value("Shop cash taken")
        save_next_btn = [b for b in at.button if "Save & Add Next" in b.label][0]
        save_next_btn.click().run()
        assert not at.exception
        assert len(inserted) == 1
        assert inserted[0]["person_id"] == "p1"
        assert inserted[0]["account_id"] == "a_bank"
        assert at.session_state["qe_amount"] is None
        assert at.session_state["qe_purpose"] == ""


def test_transactions_csv_and_excel_export() -> None:
    fake_cats = [
        {"id": "c1", "name": "Business / व्यापार", "direction_type": "Both", "is_active": True}
    ]
    fake_people = [
        {"id": "p1", "name": "Ramesh", "person_type": "Staff", "is_active": True}
    ]
    fake_txns = [
        {
            "id": "tx1",
            "txn_date": date.today().isoformat(),
            "direction": "Out",
            "amount": 1250.0,
            "category_id": "c1",
            "category_name": "Business / व्यापार",
            "person_id": "p1",
            "person_name": "Ramesh",
            "account_id": "a_cash",
            "account_name": "Cash / नकद",
            "payment_mode": "Cash",
            "purpose": "Tea & snacks",
            "remarks": "",
            "created_at": "2026-12-16T00:00:00Z",
        }
    ]
    at = AppTest.from_file(str(PROJECT_DIR / "pages/transactions.py"), default_timeout=10)
    at.session_state["auth_logged_in"] = True
    with (
        patch("db.fetch_entries_missing_person", return_value=[]),
        patch("db.fetch_categories", return_value=fake_cats),
        patch("db.fetch_people", return_value=fake_people),
        patch("db.fetch_accounts", return_value=_sample_accounts()),
        patch("db.fetch_transactions", return_value=fake_txns),
        patch("db.get_transaction_nikasi_lock_reason", return_value=None),
        patch("db.get_closed_dates", return_value=set()),
    ):
        at.run()
        assert not at.exception
        download_btns = at.get("download_button")
        assert len(download_btns) == 2
        labels = [b.label for b in download_btns]
        assert any("Excel" in lbl for lbl in labels)
        assert any("CSV" in lbl for lbl in labels)
        assert download_btns[0].proto.url
        assert download_btns[1].proto.url
        assert len(at.dataframe) == 1


def test_backup_excel_and_json_export() -> None:
    fake_tables = {
        "ph_transactions": [
            {
                "id": "tx1",
                "txn_date": "2026-12-16",
                "direction": "In",
                "amount": 500.0,
                "category_id": "c1",
                "person_id": None,
                "account_id": "a_cash",
                "payment_mode": "Cash",
                "purpose": "Sale",
                "remarks": None,
                "created_at": "2026-12-16T00:00:00Z",
            }
        ],
        "ph_categories": [
            {
                "id": "c1",
                "name": "Business / व्यापार",
                "direction_type": "Both",
                "is_active": True,
                "created_at": "2026-12-16T00:00:00Z",
            }
        ],
        "ph_people": [],
        "ph_opening_balances": [],
        "ph_accounts": _sample_accounts(),
        "ph_transfers": [
            {
                "id": "tr1",
                "transfer_date": "2026-12-16",
                "from_account_id": "a_bank",
                "to_account_id": "a_cash",
                "amount": 1000.0,
                "remarks": "ATM",
                "created_at": "2026-12-16T00:00:00Z",
            }
        ],
        "ph_import_batches": [],
        "ph_nikasi_settlements": [],
        "ph_day_closes": [],
        "ph_day_close_log": [],
    }
    at = AppTest.from_file(str(PROJECT_DIR / "pages/backup.py"), default_timeout=10)
    at.session_state["auth_logged_in"] = True
    with patch("db.fetch_all_tables_for_backup", return_value=fake_tables):
        at.run()
        assert not at.exception
        download_btns = at.get("download_button")
        assert len(download_btns) == 2
        labels = [b.label for b in download_btns]
        assert any("Excel" in lbl for lbl in labels)
        assert any("JSON" in lbl for lbl in labels)
        assert len(at.metric) == 10

        payload_obj = db.build_json_backup_payload(fake_tables)
        serialized = json.dumps(payload_obj, ensure_ascii=False, default=str)
        parsed = json.loads(serialized)
        assert "manifest" in parsed
        assert parsed["manifest"]["format_version"] == 1
        assert "created_at_ist" in parsed["manifest"]
        assert parsed["manifest"]["total_in"] == "500.00"
        assert parsed["manifest"]["total_out"] == "0.00"
        assert parsed["manifest"]["row_counts"]["ph_transactions"] == 1
        assert len(parsed["manifest"]["wallet_balances"]) == len(_sample_accounts())
        assert set(parsed["tables"].keys()) == {
            "ph_transactions",
            "ph_categories",
            "ph_people",
            "ph_opening_balances",
            "ph_accounts",
            "ph_transfers",
            "ph_import_batches",
            "ph_nikasi_settlements",
            "ph_day_closes",
            "ph_day_close_log",
        }


def test_all_pages_render() -> None:
    fake_cats = [
        {"id": "c1", "name": "Business / व्यापार", "direction_type": "Both", "is_active": True},
        {"id": "c2", "name": db.CAT_PURANA_HISAAB, "direction_type": "Both", "is_active": True},
        {"id": "c3", "name": db.CAT_COUNTER_NIKASI, "direction_type": "Out", "is_active": True},
    ]
    fake_people = [
        {"id": "p1", "name": "Ramesh", "mobile": "9999999999", "person_type": "Staff", "is_active": True}
    ]
    fake_accounts = _sample_accounts()
    fake_txns = [
        {
            "id": "tx1",
            "txn_date": date.today().isoformat(),
            "direction": "Out",
            "amount": 2500.0,
            "category_id": "c3",
            "category_name": db.CAT_COUNTER_NIKASI,
            "person_id": "p1",
            "person_name": "Ramesh",
            "account_id": "a_cash",
            "account_name": "Cash / नकद",
            "payment_mode": "Cash",
            "purpose": "Counter cash",
            "remarks": "",
            "created_at": "2026-12-16T00:00:00Z",
        }
    ]
    fake_obs = [
        {
            "id": "ob1",
            "person_id": "p1",
            "person_name": "Ramesh",
            "kind": "Lena",
            "amount": 1000.0,
            "as_of": "2026-12-01",
            "remarks": "Old balance",
            "created_at": "2026-12-01T00:00:00Z",
        }
    ]
    fake_transfers = [
        {
            "id": "tr1",
            "transfer_date": "2026-12-16",
            "from_account_id": "a_bank",
            "to_account_id": "a_cash",
            "from_account_name": "Bank / बैंक",
            "to_account_name": "Cash / नकद",
            "amount": 1000.0,
            "remarks": "ATM",
            "created_at": "2026-12-16T00:00:00Z",
        }
    ]

    page_configs = [
        (
            "pages/transactions.py",
            [
                patch("db.fetch_entries_missing_person", return_value=[]),
                patch("db.fetch_categories", return_value=fake_cats),
                patch("db.fetch_people", return_value=fake_people),
                patch("db.fetch_accounts", return_value=fake_accounts),
                patch("db.fetch_transactions", return_value=fake_txns),
                patch("db.get_transaction_nikasi_lock_reason", return_value=None),
                patch("db.get_closed_dates", return_value=set()),
            ],
        ),
        (
            "pages/khata.py",
            [
                patch("db.fetch_entries_missing_person", return_value=[]),
                patch("db.fetch_people", return_value=fake_people),
                patch("db.fetch_opening_balances", return_value=fake_obs),
                patch("db.fetch_transactions", return_value=fake_txns),
            ],
        ),
        (
            "pages/counter_nikasi.py",
            [
                patch("db.fetch_entries_missing_person", return_value=[]),
                patch("db.fetch_people", return_value=fake_people),
                patch("db.fetch_accounts", return_value=fake_accounts),
                patch("db.fetch_counter_nikasi_entries", return_value=fake_txns),
                patch("db.fetch_nikasi_settlements", return_value=[]),
            ],
        ),
        (
            "pages/wallets.py",
            [
                patch("db.fetch_accounts", return_value=fake_accounts),
                patch("db.fetch_transactions", return_value=fake_txns),
                patch("db.fetch_transfers", return_value=fake_transfers),
                patch("db.wallet_has_entries", return_value=True),
                patch("db.fetch_day_closes", return_value=[]),
            ],
        ),
        (
            "pages/transfer.py",
            [
                patch("db.fetch_accounts", return_value=fake_accounts),
                patch("db.fetch_transfers", return_value=fake_transfers),
                patch("db.get_closed_dates", return_value=set()),
            ],
        ),
        (
            "pages/import_data.py",
            [
                patch("db.fetch_categories", return_value=fake_cats),
                patch("db.fetch_people", return_value=fake_people),
                patch("db.fetch_accounts", return_value=fake_accounts),
                patch("db.fetch_import_batches", return_value=[]),
            ],
        ),
        (
            "pages/day_close.py",
            [
                patch("db.fetch_accounts", return_value=fake_accounts),
                patch("db.fetch_day_closes", return_value=[]),
                patch("db.fetch_transactions", return_value=fake_txns),
                patch("db.fetch_transfers", return_value=fake_transfers),
                patch("db.fetch_day_close_logs", return_value=[]),
            ],
        ),
        (
            "pages/people.py",
            [patch("db.fetch_people", return_value=fake_people)],
        ),
        (
            "pages/categories.py",
            [patch("db.fetch_categories", return_value=fake_cats)],
        ),
        (
            "pages/backup.py",
            [
                patch(
                    "db.fetch_all_tables_for_backup",
                    return_value={
                        "ph_transactions": fake_txns,
                        "ph_categories": fake_cats,
                        "ph_people": fake_people,
                        "ph_opening_balances": fake_obs,
                        "ph_accounts": fake_accounts,
                        "ph_transfers": fake_transfers,
                        "ph_import_batches": [],
                        "ph_nikasi_settlements": [],
                        "ph_day_closes": [],
                        "ph_day_close_log": [],
                    },
                )
            ],
        ),
    ]

    for page_file, patches in page_configs:
        at = AppTest.from_file(str(PROJECT_DIR / page_file), default_timeout=10)
        at.session_state["auth_logged_in"] = True
        with ExitStack() as stack:
            for p in patches:
                stack.enter_context(p)
            at.run()
        assert not at.exception, f"Exception on {page_file}: {at.exception}"


def test_import_parsing_and_validation() -> None:
    today = date(2026, 12, 17)
    assert importer.parse_import_date("16-12-2026", today_ist=today) == date(2026, 12, 16)
    assert importer.parse_import_date("16/12/2026", today_ist=today) == date(2026, 12, 16)
    assert importer.parse_import_date("2026-12-16", today_ist=today) == date(2026, 12, 16)
    assert importer.parse_import_date(pd.Timestamp("2026-12-17"), today_ist=today) == today
    with pytest.raises(ValueError):
        importer.parse_import_date("18-12-2026", today_ist=today)  # future
    with pytest.raises(ValueError):
        importer.parse_import_date("bad-date", today_ist=today)

    assert importer.parse_import_direction("in") == "In"
    assert importer.parse_import_direction("  OUT ") == "Out"
    assert importer.parse_import_direction("आया") == "In"
    assert importer.parse_import_direction("गया") == "Out"
    with pytest.raises(ValueError):
        importer.parse_import_direction("Transfer")

    cats = [
        {"id": "c1", "name": "Business / व्यापार", "direction_type": "Both", "is_active": True},
        {"id": "c2", "name": "Ghar Kharch / घर खर्च", "direction_type": "Out", "is_active": True},
        {"id": "c3", "name": db.CAT_UDHAAR_DIYA, "direction_type": "Out", "is_active": True},
    ]
    people = [{"id": "p1", "name": "Ramesh Kumar", "person_type": "Staff", "is_active": True}]
    accounts = _sample_accounts()

    # Template Excel generation includes Entries, Instructions, hidden _Lists, and 5 dropdowns
    tpl_bytes = importer.build_import_template_bytes(cats, accounts, people)
    wb = openpyxl.load_workbook(io.BytesIO(tpl_bytes))
    assert wb.sheetnames == ["Entries", "Instructions", "_Lists"]
    assert wb["_Lists"].sheet_state == "hidden"
    assert wb["_Lists"]["E1"].value == "Dates"
    assert wb["_Lists"]["E91"].value is not None  # 90 recent dates
    dvs = wb["Entries"].data_validations.dataValidation
    assert len(dvs) == 5
    dv_formulas = {dv.formula1 for dv in dvs}
    assert any("$A$2:$A$5" in f for f in dv_formulas)
    assert any("$B$2:$B$4" in f for f in dv_formulas)
    assert any("$C$2:$C$5" in f for f in dv_formulas)
    assert any("$D$2:$D$2" in f for f in dv_formulas)
    assert any("$E$2:$E$91" in f for f in dv_formulas)
    # Also verify load_uploaded_dataframe reads 'Entries' cleanly even with _Lists present
    loaded_tpl = importer.load_uploaded_dataframe("template.xlsx", tpl_bytes)
    assert len(loaded_tpl) == 2

    # Blank date carry-forward test (fill_blank_dates=True)
    df_blank_dates = pd.DataFrame(
        [
            {"Date": "", "In/Out": "In", "Amount": 100, "Category": "Business / व्यापार", "Person": "", "Wallet": "", "Purpose": "Row 1 blank -> ERROR", "Remarks": ""},
            {"Date": "15-12-2026", "In/Out": "In", "Amount": 200, "Category": "Business / व्यापार", "Person": "", "Wallet": "", "Purpose": "Row 2 valid", "Remarks": ""},
            {"Date": "", "In/Out": "Out", "Amount": 50, "Category": "Ghar Kharch / घर खर्च", "Person": "", "Wallet": "", "Purpose": "Row 3 inherits 15-12-2026", "Remarks": ""},
        ]
    )
    res_fill = importer.analyze_import_rows(
        df_blank_dates, cats, people, accounts, existing_transactions=[], fill_blank_dates=True, today_ist=today
    )
    assert res_fill["rows"][0]["status"] == "ERROR"
    assert res_fill["rows"][1]["txn_date"] == date(2026, 12, 15)
    assert res_fill["rows"][2]["status"] == "OK"
    assert res_fill["rows"][2]["txn_date"] == date(2026, 12, 15)

    # Case & extra-space name matching + every validation rule
    df = pd.DataFrame(
        [
            # OK: fuzzy case/spaces, blank wallet -> default Cash
            {"Date": "16-12-2026", "In/Out": "आया", "Amount": "1,500", "Category": "  business   /   व्यापार ", "Person": "  ramesh   kumar ", "Wallet": "", "Purpose": "Sale", "Remarks": ""},
            # ERROR: negative amount
            {"Date": "16-12-2026", "In/Out": "Out", "Amount": -50, "Category": "Ghar Kharch / घर खर्च", "Person": "", "Wallet": "upi", "Purpose": "Bad", "Remarks": ""},
            # ERROR: direction mismatch (Ghar Kharch is Out only)
            {"Date": "16-12-2026", "In/Out": "In", "Amount": 100, "Category": "Ghar Kharch / घर खर्च", "Person": "", "Wallet": "Cash / नकद", "Purpose": "Mismatch", "Remarks": ""},
            # ERROR: person required for Udhaar Diya
            {"Date": "16-12-2026", "In/Out": "गया", "Amount": 500, "Category": db.CAT_UDHAAR_DIYA, "Person": "", "Wallet": "Cash / नकद", "Purpose": "Loan", "Remarks": ""},
            # ERROR: unknown person when auto_create_people=False
            {"Date": "16-12-2026", "In/Out": "Out", "Amount": 200, "Category": "Ghar Kharch / घर खर्च", "Person": "New Guy", "Wallet": "  bank /  बैंक ", "Purpose": "Tea", "Remarks": ""},
            # ERROR: unknown wallet
            {"Date": "16-12-2026", "In/Out": "Out", "Amount": 200, "Category": "Ghar Kharch / घर खर्च", "Person": "", "Wallet": "Unknown Wallet", "Purpose": "Tea", "Remarks": ""},
        ]
    )

    res = importer.analyze_import_rows(
        df, cats, people, accounts, existing_transactions=[], auto_create_people=False, today_ist=today
    )
    assert res["ok_count"] == 1
    assert res["error_count"] == 5
    assert res["rows"][0]["account_id"] == "a_cash"
    assert res["rows"][0]["person_id"] == "p1"
    assert res["rows"][0]["direction"] == "In"
    assert res["rows"][0]["amount"] == Decimal("1500.00")

    # Error rows Excel downloadable
    err_xlsx = importer.build_error_rows_excel(res["rows"])
    err_wb = openpyxl.load_workbook(io.BytesIO(err_xlsx))
    assert err_wb["Errors"].max_row == 6  # header + 5 error rows

    # When auto_create_people=True, 'New Guy' becomes OK & listed in new_people
    res_auto = importer.analyze_import_rows(
        df, cats, people, accounts, existing_transactions=[], auto_create_people=True, today_ist=today
    )
    assert res_auto["ok_count"] == 2
    assert res_auto["new_people"] == ["New Guy"]


def test_import_duplicates_opening_date_and_all_or_nothing() -> None:
    today = date(2026, 12, 17)
    cats = [{"id": "c1", "name": "Business / व्यापार", "direction_type": "Both", "is_active": True}]
    people = [{"id": "p1", "name": "Ramesh", "person_type": "Staff", "is_active": True}]
    accounts = _sample_accounts()  # Cash has opening_date = 2026-12-01
    existing = [
        {
            "id": "tx_old",
            "txn_date": "2026-12-10",
            "direction": "In",
            "amount": 500.0,
            "person_id": "p1",
            "purpose": "Shop Sale",
        }
    ]
    df = pd.DataFrame(
        [
            # Duplicate of existing
            {"Date": "10/12/2026", "In/Out": "In", "Amount": 500, "Category": "Business / व्यापार", "Person": "ramesh", "Wallet": "Cash / नकद", "Purpose": "  shop sale ", "Remarks": ""},
            # Dated before Cash opening_date (2026-12-01) -> OK + before_opening_date warning!
            {"Date": "2026-11-25", "In/Out": "In", "Amount": 300, "Category": "Business / व्यापार", "Person": "New Person", "Wallet": "Cash / नकद", "Purpose": "Old cash", "Remarks": ""},
        ]
    )

    analysis = importer.analyze_import_rows(
        df, cats, people, accounts, existing_transactions=existing, auto_create_people=True, today_ist=today
    )
    assert analysis["duplicate_count"] == 1
    assert analysis["ok_count"] == 1
    assert analysis["before_opening_count"] == 1
    assert analysis["rows"][1]["before_opening_date"] is True

    # All-or-nothing rollback test: simulate failure during bulk_insert_transactions
    with (
        patch("db.get_closed_dates", return_value=set()),
        patch("db.create_person", return_value={"id": "p_new", "name": "New Person"}) as m_cp,
        patch("db.create_import_batch", return_value={"id": "b_1"}) as m_cb,
        patch("db.bulk_insert_transactions", side_effect=RuntimeError("DB write failed")),
        patch("db.delete_import_batch_record") as m_del_batch,
        patch("db.delete_people_by_ids") as m_del_ppl,
    ):
        with pytest.raises(RuntimeError):
            importer.execute_import_batch("test.xlsx", analysis, include_duplicates=False)
        m_cp.assert_called_once()
        m_cb.assert_called_once()
        m_del_batch.assert_called_once_with("b_1")
        m_del_ppl.assert_called_once_with(["p_new"])

    # Successful import tags batch_id and respects include_duplicates flag
    with (
        patch("db.get_closed_dates", return_value=set()),
        patch("db.create_person", return_value={"id": "p_new", "name": "New Person"}),
        patch("db.create_import_batch", return_value={"id": "b_2"}) as m_cb2,
        patch("db.bulk_insert_transactions", return_value=[{"id": "x"}]) as m_bulk,
    ):
        out = importer.execute_import_batch("test.xlsx", analysis, include_duplicates=False)
        assert out["rows_imported"] == 1
        assert out["rows_skipped"] == 1
        assert m_bulk.call_args[0][0][0]["import_batch_id"] == "b_2"
        assert m_cb2.call_args.kwargs["rows_imported"] == 1


def test_import_undo_rules() -> None:
    batch_ok = {
        "id": "b1",
        "file_name": "entries.xlsx",
        "rows_total": 2,
        "rows_imported": 2,
        "rows_skipped": 0,
        "status": "Imported",
    }
    untouched_rows = [
        {"id": "t1", "import_batch_id": "b1", "updated_at": None},
        {"id": "t2", "import_batch_id": "b1", "updated_at": None},
    ]

    # Edited row blocks undo
    edited_rows = [
        {"id": "t1", "import_batch_id": "b1", "updated_at": "2026-12-17T01:00:00Z"},
        {"id": "t2", "import_batch_id": "b1", "updated_at": None},
    ]
    with (
        patch("db.fetch_import_batches", return_value=[batch_ok]),
        patch("db.fetch_batch_transactions", return_value=edited_rows),
    ):
        with pytest.raises(ValueError, match="edited"):
            db.undo_import_batch("b1")

    # Missing/deleted row blocks undo
    with (
        patch("db.fetch_import_batches", return_value=[batch_ok]),
        patch("db.fetch_batch_transactions", return_value=[untouched_rows[0]]),
    ):
        with pytest.raises(ValueError, match="expected 2"):
            db.undo_import_batch("b1")

    # Untouched batch succeeds
    class _FakeResp:
        def __init__(self, data):
            self.data = data

    class _FakeTable:
        def __init__(self, name):
            self.name = name

        def delete(self):
            return self

        def update(self, *args, **kwargs):
            return self

        def eq(self, *args, **kwargs):
            return self

        def execute(self):
            return _FakeResp([{"id": "b1", "status": "Undone"}])

    class _FakeClient:
        def table(self, name):
            return _FakeTable(name)

    with (
        patch("db.fetch_import_batches", return_value=[batch_ok]),
        patch("db.fetch_batch_transactions", return_value=untouched_rows),
        patch("db.fetch_nikasi_settlements", return_value=[]),
        patch("db.get_supabase", return_value=_FakeClient()),
    ):
        res = db.undo_import_batch("b1")
        assert res["status"] == "Undone"

    # Batch containing a Nikasi entry with a settlement blocks undo
    with (
        patch("db.fetch_import_batches", return_value=[batch_ok]),
        patch("db.fetch_batch_transactions", return_value=untouched_rows),
        patch(
            "db.fetch_nikasi_settlements",
            return_value=[{"id": "s1", "nikasi_txn_id": "t1", "return_txn_id": None}],
        ),
    ):
        with pytest.raises(ValueError, match="settlement"):
            db.undo_import_batch("b1")

    # Batch containing a linked return transaction blocks undo too
    with (
        patch("db.fetch_import_batches", return_value=[batch_ok]),
        patch("db.fetch_batch_transactions", return_value=untouched_rows),
        patch(
            "db.fetch_nikasi_settlements",
            return_value=[{"id": "s2", "nikasi_txn_id": "other_tx", "return_txn_id": "t2"}],
        ),
    ):
        with pytest.raises(ValueError, match="Nikasi return"):
            db.undo_import_batch("b1")


def test_nikasi_status_date_rules_and_protections() -> None:
    nikasi = {
        "id": "tx_nik_1",
        "txn_date": "2026-12-10",
        "direction": "Out",
        "amount": 5000.0,
        "person_id": "p1",
        "account_id": "a_cash",
        "category_name": db.CAT_COUNTER_NIKASI,
    }

    # Pending (0 settled)
    st0 = db.compute_nikasi_entry_status(nikasi, [])
    assert st0["pending_amount"] == Decimal("5000.00")
    assert st0["status"] == "Pending"

    # Partly settled: Returned 2000 + Adjusted 1000 -> Pending 2000
    s_list = [
        {"id": "s1", "nikasi_txn_id": "tx_nik_1", "settle_type": "Returned", "amount": 2000.0},
        {"id": "s2", "nikasi_txn_id": "tx_nik_1", "settle_type": "Adjusted", "amount": 1000.0},
    ]
    st1 = db.compute_nikasi_entry_status(nikasi, s_list)
    assert st1["returned_amount"] == Decimal("2000.00")
    assert st1["adjusted_amount"] == Decimal("1000.00")
    assert st1["settled_amount"] == Decimal("3000.00")
    assert st1["pending_amount"] == Decimal("2000.00")
    assert st1["status"] == "Partly settled"

    # Settled: remaining 2000 returned -> Pending 0
    s_list.append(
        {"id": "s3", "nikasi_txn_id": "tx_nik_1", "settle_type": "Returned", "amount": 2000.0}
    )
    st2 = db.compute_nikasi_entry_status(nikasi, s_list)
    assert st2["pending_amount"] == Decimal("0.00")
    assert st2["status"] == "Settled"

    # Over-settlement blocked
    today = date(2026, 12, 17)
    with pytest.raises(ValueError, match="exceed pending"):
        db._validate_nikasi_settlement_inputs(
            nikasi, date(2026, 12, 15), "Returned", 2500, "a_cash", s_list[:2], today_ist=today
        )

    # Date before Nikasi entry date blocked
    with pytest.raises(ValueError, match="before"):
        db._validate_nikasi_settlement_inputs(
            nikasi, date(2026, 12, 9), "Adjusted", 500, None, [], today_ist=today
        )

    # Future date blocked
    with pytest.raises(ValueError, match="future"):
        db._validate_nikasi_settlement_inputs(
            nikasi, date(2026, 12, 18), "Adjusted", 500, None, [], today_ist=today
        )

    # Returned requires wallet
    with pytest.raises(ValueError, match="Wallet is required"):
        db._validate_nikasi_settlement_inputs(
            nikasi, date(2026, 12, 15), "Returned", 500, None, [], today_ist=today
        )

    # Nikasi Wapas is protected against rename/deactivate and ignored by Khata
    assert db.is_protected_category(db.CAT_NIKASI_WAPAS)
    prot_cats = [{"id": "c_nw", "name": db.CAT_NIKASI_WAPAS, "direction_type": "In", "is_active": True}]
    with patch("db.fetch_categories", return_value=prot_cats):
        with pytest.raises(ValueError):
            db.update_category("c_nw", "Custom Name", "In", True)
        with pytest.raises(ValueError):
            db.set_category_active("c_nw", False)

    khata = db.compute_khata_summary(
        [{"id": "p1", "name": "Ramesh", "person_type": "Staff", "is_active": True}],
        [],
        [
            {"id": "t_nw", "txn_date": "2026-12-12", "direction": "In", "amount": 2000, "category_name": db.CAT_NIKASI_WAPAS, "person_id": "p1"}
        ],
    )
    assert khata[0]["lena_hai"] == Decimal("0.00")
    assert khata[0]["dena_hai"] == Decimal("0.00")


def test_nikasi_atomic_rpc_wallet_impact_and_double_click() -> None:
    accounts = _sample_accounts()
    cash_acc = {**accounts[0], "opening_balance": 10000.0, "opening_date": "2026-12-01"}
    state = {
        "txns": [
            {
                "id": "tx_nik",
                "txn_date": "2026-12-10",
                "direction": "Out",
                "amount": 5000.0,
                "category_id": "c_cn",
                "category_name": db.CAT_COUNTER_NIKASI,
                "person_id": "p1",
                "account_id": "a_cash",
                "created_at": "2026-12-10T10:00:00Z",
            }
        ],
        "settlements": [],
        "ops": [],
        "fail_next_rpc": False,
    }

    class _MockRpcCall:
        def __init__(self, fn_name: str, params: dict):
            self.fn_name = fn_name
            self.params = params

        def execute(self):
            class _Resp:
                def __init__(self, data):
                    self.data = data

            if self.fn_name == "ph_settle_nikasi":
                # Simulate atomic rollback on DB failure: neither txn nor settlement saved
                if state["fail_next_rpc"]:
                    raise RuntimeError("Simulated DB error inside ph_settle_nikasi")

                nik = next(t for t in state["txns"] if t["id"] == self.params["p_nikasi_txn_id"])
                settled_so_far = sum(
                    Decimal(str(s["amount"]))
                    for s in state["settlements"]
                    if s["nikasi_txn_id"] == nik["id"]
                )
                amt = Decimal(str(self.params["p_amount"])).quantize(Decimal("0.01"))
                if amt > Decimal(str(nik["amount"])) - settled_so_far:
                    raise RuntimeError("Settlement amount exceeds pending amount (DB lock check)")

                ret_id = None
                if self.params["p_settle_type"] == "Returned":
                    ret_id = f"tx_ret_{len(state['txns'])}"
                    state["txns"].append(
                        {
                            "id": ret_id,
                            "txn_date": self.params["p_settle_date"],
                            "direction": "In",
                            "amount": float(amt),
                            "category_id": "c_nw",
                            "category_name": db.CAT_NIKASI_WAPAS,
                            "person_id": nik["person_id"],
                            "account_id": self.params["p_wallet_id"],
                            "created_at": "2026-12-12T10:00:00Z",
                        }
                    )
                s_row = {
                    "id": f"s_{len(state['settlements']) + 1}",
                    "nikasi_txn_id": nik["id"],
                    "settle_date": self.params["p_settle_date"],
                    "settle_type": self.params["p_settle_type"],
                    "amount": float(amt),
                    "wallet_id": self.params["p_wallet_id"],
                    "return_txn_id": ret_id,
                    "remarks": self.params["p_remarks"],
                }
                state["settlements"].append(s_row)
                return _Resp(s_row)

            if self.fn_name == "ph_undo_nikasi_settlement":
                sid = self.params["p_settlement_id"]
                s_row = next(s for s in state["settlements"] if s["id"] == sid)
                state["settlements"] = [s for s in state["settlements"] if s["id"] != sid]
                state["ops"].append(("delete_settlement", sid))
                if s_row["return_txn_id"]:
                    state["txns"] = [t for t in state["txns"] if t["id"] != s_row["return_txn_id"]]
                    state["ops"].append(("delete_return_txn", s_row["return_txn_id"]))
                return _Resp(sid)

            raise AssertionError(f"Unexpected RPC {self.fn_name}")

    class _MockClient:
        def rpc(self, fn_name: str, params: dict):
            return _MockRpcCall(fn_name, params)

    nik_txn = state["txns"][0]
    today_fixed = date(2026, 12, 17)

    with (
        patch("db.get_supabase", return_value=_MockClient()),
        patch("db.get_ist_today", return_value=today_fixed),
        patch("db.get_closed_dates", return_value=set()),
        patch("db._fetch_single_date", return_value=date(2026, 12, 12)),
    ):
        # 1. All-or-nothing check: RPC failure leaves 0 settlements and no orphan In txn
        state["fail_next_rpc"] = True
        with pytest.raises(RuntimeError):
            db.settle_nikasi_entry(
                nik_txn, date(2026, 12, 12), "Returned", 2000, wallet_id="a_cash", existing_settlements=[]
            )
        assert len(state["txns"]) == 1
        assert len(state["settlements"]) == 0
        state["fail_next_rpc"] = False

        # 2. Returned 2,000 to Cash -> creates linked In txn, Cash wallet increases by +2,000
        s1 = db.settle_nikasi_entry(
            nik_txn, date(2026, 12, 12), "Returned", 2000, wallet_id="a_cash", existing_settlements=[]
        )
        assert s1["return_txn_id"] is not None
        assert len(state["txns"]) == 2
        cash_bal = db.compute_wallet_balance(cash_acc, state["txns"], [], as_of_date=date(2026, 12, 17))
        # Cash = 10000 - 5000 (Nikasi Out) + 2000 (Returned In) = 7000
        assert cash_bal["balance"] == Decimal("7000.00")

        # 3. Adjusted 1,000 -> NO transaction created, Cash wallet unchanged (still 7,000)
        s2 = db.settle_nikasi_entry(
            nik_txn, date(2026, 12, 13), "Adjusted", 1000, existing_settlements=state["settlements"]
        )
        assert s2["return_txn_id"] is None
        assert len(state["txns"]) == 2
        cash_bal_after_adj = db.compute_wallet_balance(
            cash_acc, state["txns"], [], as_of_date=date(2026, 12, 17)
        )
        assert cash_bal_after_adj["balance"] == Decimal("7000.00")

        status_now = db.compute_nikasi_entry_status(nik_txn, state["settlements"])
        assert status_now["pending_amount"] == Decimal("2000.00")
        assert status_now["status"] == "Partly settled"

        # 4. Double-click guard: stale existing_settlements=[] tries 3,000 again -> RPC row lock rejects!
        with pytest.raises(RuntimeError, match="exceeds pending"):
            db.settle_nikasi_entry(
                nik_txn, date(2026, 12, 14), "Adjusted", 3000, existing_settlements=[]
            )

        # 5. Undo Returned deletes settlement first, then linked In txn (Cash drops back to 5,000)
        db.undo_nikasi_settlement(s1["id"])
        assert state["ops"][:2] == [
            ("delete_settlement", s1["id"]),
            ("delete_return_txn", s1["return_txn_id"]),
        ]
        assert len(state["txns"]) == 1
        cash_after_undo = db.compute_wallet_balance(
            cash_acc, state["txns"], [], as_of_date=date(2026, 12, 17)
        )
        assert cash_after_undo["balance"] == Decimal("5000.00")

        # 6. Undo Adjusted removes only settlement
        db.undo_nikasi_settlement(s2["id"])
        assert len(state["settlements"]) == 0
        assert len(state["txns"]) == 1


def test_nikasi_edit_delete_blocks_and_ui() -> None:
    # update_transaction & delete_transaction block locked Nikasi or linked return txn
    with patch(
        "db.get_transaction_nikasi_lock_reason",
        return_value="This Counter Nikasi entry has settlement(s)",
    ):
        with pytest.raises(ValueError, match="settlement"):
            db.update_transaction("tx_nik", date(2026, 12, 16), "Out", 500, "c_cn", person_id="p1", account_id="a_cash")
        with pytest.raises(ValueError, match="settlement"):
            db.delete_transaction("tx_nik")

    with patch(
        "db.get_transaction_nikasi_lock_reason",
        return_value="linked to a Counter Nikasi return settlement",
    ):
        with pytest.raises(ValueError, match="Counter Nikasi"):
            db.delete_transaction("tx_ret")

    # Transactions page disables Edit/Delete and shows warning when locked
    fake_cats = [{"id": "c_cn", "name": db.CAT_COUNTER_NIKASI, "direction_type": "Out", "is_active": True}]
    fake_people = [{"id": "p1", "name": "Ramesh", "person_type": "Staff", "is_active": True}]
    fake_txns = [
        {
            "id": "tx_nik",
            "txn_date": "2026-12-16",
            "direction": "Out",
            "amount": 5000.0,
            "category_id": "c_cn",
            "category_name": db.CAT_COUNTER_NIKASI,
            "person_id": "p1",
            "person_name": "Ramesh",
            "account_id": "a_cash",
            "account_name": "Cash / नकद",
            "payment_mode": "Cash",
            "purpose": "Counter cash",
            "remarks": "",
            "created_at": "2026-12-16T00:00:00Z",
        }
    ]
    at_tx = AppTest.from_file(str(PROJECT_DIR / "pages/transactions.py"), default_timeout=10)
    at_tx.session_state["auth_logged_in"] = True
    with (
        patch("db.fetch_entries_missing_person", return_value=[]),
        patch("db.fetch_categories", return_value=fake_cats),
        patch("db.fetch_people", return_value=fake_people),
        patch("db.fetch_accounts", return_value=_sample_accounts()),
        patch("db.fetch_transactions", return_value=fake_txns),
        patch(
            "db.get_transaction_nikasi_lock_reason",
            return_value="This Counter Nikasi entry has settlement(s) and cannot be edited or deleted here.",
        ),
        patch("db.get_closed_dates", return_value=set()),
    ):
        at_tx.run()
        assert not at_tx.exception
        assert any("settlement(s)" in w.value for w in at_tx.warning)
        save_btn = [b for b in at_tx.button if "Update Entry" in b.label][0]
        del_btn = [b for b in at_tx.button if "Delete Permanently" in b.label][0]
        assert save_btn.disabled is True
        assert del_btn.disabled is True


def test_day_close_calculation_and_validation_rules() -> None:
    cash_wallet = {
        "id": "a_cash",
        "name": "Cash / नकद",
        "account_type": "Cash",
        "opening_balance": 10000.0,
        "opening_date": "2026-12-01",
        "is_active": True,
    }
    bank_wallet = {
        "id": "a_bank",
        "name": "Bank / बैंक",
        "account_type": "Bank",
        "opening_balance": 0.0,
        "opening_date": "2026-12-01",
        "is_active": True,
    }
    wallets = [cash_wallet, bank_wallet]
    txs = [
        # Ignored (before opening_date 2026-12-01)
        {"id": "t0", "txn_date": "2026-11-30", "direction": "In", "amount": 9999.0, "account_id": "a_cash"},
        # Prior date (2026-12-09): +500 -200 => prev balance 10,300
        {"id": "t1", "txn_date": "2026-12-09", "direction": "In", "amount": 500.0, "account_id": "a_cash"},
        {"id": "t2", "txn_date": "2026-12-09", "direction": "Out", "amount": 200.0, "account_id": "a_cash"},
        # Close date (2026-12-10): +3000 In, -1000 Out
        {"id": "t3", "txn_date": "2026-12-10", "direction": "In", "amount": 3000.0, "account_id": "a_cash"},
        {"id": "t4", "txn_date": "2026-12-10", "direction": "Out", "amount": 1000.0, "account_id": "a_cash"},
        # Different wallet on close date -> ignored
        {"id": "t5", "txn_date": "2026-12-10", "direction": "In", "amount": 7000.0, "account_id": "a_bank"},
    ]
    trs = [
        # Transfer out from cash on 2026-12-10 (-500)
        {
            "id": "tr1",
            "transfer_date": "2026-12-10",
            "from_account_id": "a_cash",
            "to_account_id": "a_bank",
            "amount": 500.0,
        },
        # Future transfer ignored
        {
            "id": "tr2",
            "transfer_date": "2026-12-11",
            "from_account_id": "a_bank",
            "to_account_id": "a_cash",
            "amount": 250.0,
        },
    ]

    preview = db.compute_day_close_preview(date(2026, 12, 10), cash_wallet, txs, trs)
    # opening_cash = 10000 + 500 - 200 = 10300; expected = 10300 + 3000 - 1000 - 500 = 11800
    assert preview["opening_cash"] == Decimal("10300.00")
    assert preview["total_in"] == Decimal("3000.00")
    assert preview["total_out"] == Decimal("1000.00")
    assert preview["transfers_in"] == Decimal("0.00")
    assert preview["transfers_out"] == Decimal("500.00")
    assert preview["expected_cash"] == Decimal("11800.00")

    today_fixed = date(2026, 12, 17)

    # Before wallet opening_date check (both backend and UI)
    with pytest.raises(ValueError, match="before the wallet's opening date, nothing to close"):
        db.close_day(
            close_date=date(2026, 11, 30),
            wallet_id="a_cash",
            actual_cash=10000,
            remarks=None,
            wallets=wallets,
            existing_closes=[],
            transactions=txs,
            transfers=trs,
            today_ist=today_fixed,
        )

    at_dc = AppTest.from_file(str(PROJECT_DIR / "pages/day_close.py"), default_timeout=10)
    at_dc.session_state["auth_logged_in"] = True
    at_dc.session_state["dc_date"] = date(2026, 11, 30)
    with (
        patch("db.fetch_accounts", return_value=wallets),
        patch("db.fetch_day_closes", return_value=[]),
        patch("db.fetch_transactions", return_value=txs),
        patch("db.fetch_transfers", return_value=trs),
        patch("db.fetch_day_close_logs", return_value=[]),
        patch("db.get_ist_today", return_value=today_fixed),
    ):
        at_dc.run()
        assert not at_dc.exception
        assert any("before the wallet's opening date, nothing to close" in e.value for e in at_dc.error)
        close_btn = [b for b in at_dc.button if "Close this day" in b.label][0]
        assert close_btn.disabled is True

    # Future date blocked
    with pytest.raises(ValueError, match="future"):
        db.close_day(
            date(2026, 12, 18), "a_cash", 10000, None, wallets, [], txs, trs, today_ist=today_fixed
        )

    # Non-Cash wallet blocked
    with pytest.raises(ValueError, match="Cash wallet"):
        db.close_day(
            date(2026, 12, 10), "a_bank", 0, None, wallets, [], txs, trs, today_ist=today_fixed
        )

    # Negative cash blocked
    with pytest.raises(ValueError, match="negative"):
        db.close_day(
            date(2026, 12, 10), "a_cash", -1, "oops", wallets, [], txs, trs, today_ist=today_fixed
        )

    # Difference != 0 requires remarks
    with pytest.raises(ValueError, match="Remarks are required"):
        db.close_day(
            date(2026, 12, 10), "a_cash", 11700, "   ", wallets, [], txs, trs, today_ist=today_fixed
        )

    # Double close blocked
    already_closed = [{"id": "dc1", "close_date": "2026-12-10", "status": "Closed", "wallet_id": "a_cash"}]
    with pytest.raises(ValueError, match="already Closed"):
        db.close_day(
            date(2026, 12, 10), "a_cash", 11800, None, wallets, already_closed, txs, trs, today_ist=today_fixed
        )

    # Mocked RPC close and reopen
    class _FakeResp:
        def __init__(self, data):
            self.data = data

    class _FakeRpcCall:
        def __init__(self, fn_name, params):
            self.fn_name = fn_name
            self.params = params

        def execute(self):
            return _FakeResp({"close_date": self.params["p_close_date"], "status": "Closed" if self.fn_name == "ph_close_day" else "Reopened"})

    class _FakeClient:
        def rpc(self, fn_name, params):
            return _FakeRpcCall(fn_name, params)

    with patch("db.get_supabase", return_value=_FakeClient()):
        closed_res = db.close_day(
            date(2026, 12, 10), "a_cash", 11700, "Short by 100", wallets, [], txs, trs, today_ist=today_fixed
        )
        assert closed_res["status"] == "Closed"

        # Reopen rules: reason >= 5 chars and must be Closed
        with pytest.raises(ValueError, match="5 characters"):
            db.reopen_day(date(2026, 12, 10), "abc", existing_closes=already_closed)
        with pytest.raises(ValueError, match="Only a Closed date"):
            db.reopen_day(date(2026, 12, 11), "Valid reason here", existing_closes=already_closed)
        reopened_res = db.reopen_day(
            date(2026, 12, 10), "Forgot bill in drawer", existing_closes=already_closed
        )
        assert reopened_res["status"] == "Reopened"


def test_day_close_stale_check_and_reopen_warning() -> None:
    cash_wallet = {
        "id": "a_cash",
        "name": "Cash / नकद",
        "account_type": "Cash",
        "opening_balance": 10000.0,
        "opening_date": "2026-12-09",
        "is_active": True,
    }
    txs = [
        # Dec 9 initially had In 1000 -> end bal 11000; suppose user reopened Dec 9 & added In 500 -> end bal 11500
        {"id": "t1", "txn_date": "2026-12-09", "direction": "In", "amount": 1000.0, "account_id": "a_cash"},
        {"id": "t2", "txn_date": "2026-12-09", "direction": "In", "amount": 500.0, "account_id": "a_cash"},
        {"id": "t3", "txn_date": "2026-12-10", "direction": "In", "amount": 2000.0, "account_id": "a_cash"},
    ]
    closes = [
        {
            "id": "dc_9",
            "close_date": "2026-12-09",
            "wallet_id": "a_cash",
            "wallet_name": "Cash / नकद",
            "opening_cash": 10000.0,
            "total_in": 1000.0,
            "total_out": 0.0,
            "transfers_in": 0.0,
            "transfers_out": 0.0,
            "expected_cash": 11000.0,
            "actual_cash": 11000.0,
            "difference": 0.0,
            "remarks": None,
            "status": "Closed",
        },
        {
            "id": "dc_10",
            "close_date": "2026-12-10",
            "wallet_id": "a_cash",
            "wallet_name": "Cash / नकद",
            # Stale saved opening_cash was 11000 instead of new 11500
            "opening_cash": 11000.0,
            "total_in": 2000.0,
            "total_out": 0.0,
            "transfers_in": 0.0,
            "transfers_out": 0.0,
            "expected_cash": 13000.0,
            "actual_cash": 13000.0,
            "difference": 0.0,
            "remarks": None,
            "status": "Closed",
        },
        {
            "id": "dc_11",
            "close_date": "2026-12-11",
            "wallet_id": "a_cash",
            "wallet_name": "Cash / नकद",
            # Saved correctly matches 11500 + 2000 = 13500
            "opening_cash": 13500.0,
            "total_in": 0.0,
            "total_out": 0.0,
            "transfers_in": 0.0,
            "transfers_out": 0.0,
            "expected_cash": 13500.0,
            "actual_cash": 13500.0,
            "difference": 0.0,
            "remarks": None,
            "status": "Closed",
        },
    ]

    later = db.find_later_closed_dates(date(2026, 12, 9), closes)
    assert later == [date(2026, 12, 10), date(2026, 12, 11)]

    rc = db.recheck_closed_days(closes, [cash_wallet], txs, [])
    assert rc["2026-12-09"]["recheck_status"] == "CHANGED"
    assert rc["2026-12-09"]["recomputed_expected_cash"] == Decimal("11500.00")
    assert rc["2026-12-10"]["recheck_status"] == "CHANGED"
    assert rc["2026-12-10"]["recomputed_expected_cash"] == Decimal("13500.00")
    assert rc["2026-12-11"]["recheck_status"] == "OK"

    # UI verifies stale warning on Reopen form AND Re-check column in History
    at_dc = AppTest.from_file(str(PROJECT_DIR / "pages/day_close.py"), default_timeout=10)
    at_dc.session_state["auth_logged_in"] = True
    at_dc.session_state["dc_date"] = date(2026, 12, 9)
    with (
        patch("db.fetch_accounts", return_value=[cash_wallet]),
        patch("db.fetch_day_closes", return_value=closes),
        patch("db.fetch_transactions", return_value=txs),
        patch("db.fetch_transfers", return_value=[]),
        patch("db.fetch_day_close_logs", return_value=[]),
        patch("db.get_ist_today", return_value=date(2026, 12, 17)),
    ):
        at_dc.run()
        assert not at_dc.exception
        assert any(
            "Changing this day can make the saved opening cash of later closed days wrong"
            in w.value
            for w in at_dc.warning
        )
        hist_df = at_dc.dataframe[0].value
        assert "Re-check / दोबारा जाँच" in hist_df.columns
        statuses = dict(zip(hist_df["Date / तारीख"], hist_df["Re-check / दोबारा जाँच"]))
        assert statuses["11-12-2026"] == "OK"
        assert "CHANGED" in statuses["10-12-2026"]


def test_day_close_locks_all_write_paths_and_import_preview() -> None:
    closed_date = date(2026, 12, 10)
    closed_set = {closed_date}
    cats = [{"id": "c1", "name": "Business / व्यापार", "direction_type": "Both", "is_active": True}]
    people = [{"id": "p1", "name": "Ramesh", "person_type": "Staff", "is_active": True}]
    accounts = _sample_accounts()

    # 1. All db mutation helpers raise DayClosedError with required message + date
    with (
        patch("db.get_closed_dates", return_value=closed_set),
        patch("db.fetch_accounts", return_value=accounts),
        patch("db.fetch_categories", return_value=cats),
        patch("db.get_transaction_nikasi_lock_reason", return_value=None),
        patch("db._fetch_single_date", return_value=closed_date),
    ):
        for call in (
            lambda: db.insert_transaction(closed_date, "In", 100, "c1", account_id="a_cash"),
            lambda: db.update_transaction("tx1", closed_date, "In", 100, "c1", account_id="a_cash"),
            lambda: db.delete_transaction("tx1"),
            lambda: db.create_transfer(closed_date, "a_cash", "a_bank", 100),
            lambda: db.update_transfer("tr1", closed_date, "a_cash", "a_bank", 100),
            lambda: db.delete_transfer("tr1"),
            lambda: db.settle_nikasi_entry(
                {"id": "tx_n", "txn_date": "2026-12-09", "amount": 500},
                closed_date,
                "Adjusted",
                100,
                existing_settlements=[],
            ),
            lambda: db.undo_nikasi_settlement("s1"),
        ):
            with pytest.raises(db.DayClosedError) as exc_info:
                call()
            assert "Day is closed, reopen it on the Day Close page" in str(exc_info.value)
            assert "10-12-2026" in str(exc_info.value)

    # Wallet opening balance lock when Cash wallet has Closed days
    with patch(
        "db.fetch_day_closes",
        return_value=[{"close_date": "2026-12-10", "wallet_id": "a_cash", "status": "Closed"}],
    ):
        with pytest.raises(db.DayClosedError, match="Day is closed, reopen it on the Day Close page"):
            db.set_account_opening_balance("a_cash", 5000, date(2026, 12, 1))

    # Import Undo blocked if batch contains any transaction on a closed date
    with (
        patch("db.fetch_import_batches", return_value=[{"id": "b1", "status": "Imported", "rows_imported": 1}]),
        patch(
            "db.fetch_batch_transactions",
            return_value=[{"id": "t1", "txn_date": "2026-12-10", "updated_at": None}],
        ),
        patch("db.get_closed_dates", return_value=closed_set),
    ):
        with pytest.raises(db.DayClosedError, match="Day is closed, reopen it on the Day Close page"):
            db.undo_import_batch("b1")

    # 2. Import preview marks rows on closed date as ERROR with exact message
    df_imp = pd.DataFrame(
        [
            {"Date": "10-12-2026", "In/Out": "In", "Amount": 250, "Category": "Business / व्यापार", "Person": "", "Wallet": "Cash / नकद", "Purpose": "Locked day", "Remarks": ""},
            {"Date": "11-12-2026", "In/Out": "In", "Amount": 250, "Category": "Business / व्यापार", "Person": "", "Wallet": "Cash / नकद", "Purpose": "Open day", "Remarks": ""},
        ]
    )
    analysis = importer.analyze_import_rows(
        df_imp,
        cats,
        people,
        accounts,
        existing_transactions=[],
        today_ist=date(2026, 12, 17),
        closed_dates=closed_set,
    )
    assert analysis["error_count"] == 1
    assert analysis["ok_count"] == 1
    assert analysis["rows"][0]["status"] == "ERROR"
    assert "Day is closed, reopen it on the Day Close page" in analysis["rows"][0]["reason"]
    assert analysis["closed_day_dates"] == [closed_date]

    # 3. Quick Entry & Transactions UI block messages display closed date and Day Close text
    at_qe = AppTest.from_file(str(PROJECT_DIR / "pages/quick_entry.py"), default_timeout=10)
    at_qe.session_state["auth_logged_in"] = True
    with (
        patch("db.fetch_today_summary", return_value={"total_in": Decimal("0.00"), "total_out": Decimal("0.00"), "net": Decimal("0.00")}),
        patch("db.fetch_categories", return_value=cats),
        patch("db.fetch_people", return_value=people),
        patch("db.fetch_accounts", return_value=accounts),
        patch("db.fetch_recent_transactions", return_value=[]),
        patch("db.get_closed_dates", return_value=closed_set),
    ):
        at_qe.run()
        at_qe.date_input(key="qe_txn_date").set_value(closed_date)
        at_qe.number_input(key="qe_amount").set_value(100.0)
        save_btn = [b for b in at_qe.button if b.label == "Save / सेव करें"][0]
        save_btn.click().run()
        assert not at_qe.exception
        assert any(
            "10-12-2026" in e.value and "Day is closed, reopen it on the Day Close page" in e.value
            for e in at_qe.error
        )

    closed_tx = [
        {
            "id": "tx_closed",
            "txn_date": "2026-12-10",
            "direction": "In",
            "amount": 100.0,
            "category_id": "c1",
            "category_name": "Business / व्यापार",
            "person_id": None,
            "person_name": "",
            "account_id": "a_cash",
            "account_name": "Cash / नकद",
            "payment_mode": "Cash",
            "purpose": "Sale",
            "remarks": "",
            "created_at": "2026-12-10T00:00:00Z",
        }
    ]
    at_tx = AppTest.from_file(str(PROJECT_DIR / "pages/transactions.py"), default_timeout=10)
    at_tx.session_state["auth_logged_in"] = True
    with (
        patch("db.fetch_entries_missing_person", return_value=[]),
        patch("db.fetch_categories", return_value=cats),
        patch("db.fetch_people", return_value=people),
        patch("db.fetch_accounts", return_value=accounts),
        patch("db.fetch_transactions", return_value=closed_tx),
        patch("db.get_transaction_nikasi_lock_reason", return_value=None),
        patch("db.get_closed_dates", return_value=closed_set),
    ):
        at_tx.run()
        assert not at_tx.exception
        assert any(
            "10-12-2026" in e.value and "Day is closed, reopen it on the Day Close page" in e.value
            for e in at_tx.error
        )


def test_ui_xss_escaping_and_styled_table_rules() -> None:
    xss_script = "<script>alert(1)</script>"
    xss_bold = "<b>x</b>"

    # 1. Centralized palette & zero external font/CDN links in CSS
    assert ui.PALETTE["primary_blue"] == ui.THEMES[ui.DEFAULT_THEME]["primary"]
    assert ui.PALETTE["in_green"] == ui.THEMES[ui.DEFAULT_THEME]["in_green"]
    assert ui.PALETTE["out_red"] == ui.THEMES[ui.DEFAULT_THEME]["out_red"]
    rendered_blocks: list[str] = []
    with patch("streamlit.markdown", side_effect=lambda html_str, **kw: rendered_blocks.append(str(html_str))):
        ui.apply_base_styles()
        css_blob = "\n".join(rendered_blocks).lower()
        assert "fonts.googleapis" not in css_blob
        assert "http://" not in css_blob
        assert "https://" not in css_blob

    # 2. Quick Entry rendered HTML escapes person_name, purpose, category & wallet
    fake_cats = [{"id": "c1", "name": "Business / व्यापार", "direction_type": "Both", "is_active": True}]
    fake_recent = [
        {
            "id": "tx_xss",
            "txn_date": "2026-12-17",
            "direction": "In",
            "amount": 500.0,
            "category_id": "c1",
            "category_name": "Business / व्यापार",
            "person_name": xss_script,
            "account_name": "Cash / नकद",
            "payment_mode": "Cash",
            "purpose": xss_bold,
            "remarks": f"{xss_script} {xss_bold}",
        }
    ]
    at_qe = AppTest.from_file(str(PROJECT_DIR / "pages/quick_entry.py"), default_timeout=10)
    at_qe.session_state["auth_logged_in"] = True
    with (
        patch("db.fetch_today_summary", return_value={"total_in": Decimal("500.00"), "total_out": Decimal("0.00"), "net": Decimal("500.00")}),
        patch("db.fetch_categories", return_value=fake_cats),
        patch("db.fetch_people", return_value=[{"id": "p1", "name": xss_script, "person_type": "Staff", "is_active": True}]),
        patch("db.fetch_accounts", return_value=_sample_accounts()),
        patch("db.fetch_recent_transactions", return_value=fake_recent),
    ):
        at_qe.run()
        assert not at_qe.exception
        all_md = "\n".join(m.value for m in at_qe.markdown)
        assert "&lt;script&gt;alert(1)&lt;/script&gt;" in all_md
        assert "&lt;b&gt;x&lt;/b&gt;" in all_md
        assert xss_script not in all_md
        assert xss_bold not in all_md

    # 3. Direct render helpers escape remarks, person name & purpose, and >=200 rows uses st.dataframe
    captured_html: list[str] = []
    captured_dfs: list[pd.DataFrame] = []
    with (
        patch("streamlit.markdown", side_effect=lambda h, **kw: captured_html.append(str(h))),
        patch("streamlit.dataframe", side_effect=lambda df, **kw: captured_dfs.append(df)),
    ):
        ui.render_styled_table(
            headers=["Person", "Purpose", "Remarks"],
            rows=[[{"text": xss_script}, {"text": xss_bold}, {"text": f"{xss_script} {xss_bold}"}]],
            totals_row=[{"text": xss_bold}, {"text": ""}, {"text": xss_script}],
        )
        ui.render_kpi_cards([{"label": xss_bold, "value": xss_script, "tone": "in"}])
        ui.render_page_header(title=xss_script, subtitle=xss_bold)

        joined = "\n".join(captured_html)
        assert "&lt;script&gt;alert(1)&lt;/script&gt;" in joined
        assert "&lt;b&gt;x&lt;/b&gt;" in joined
        assert xss_script not in joined
        assert xss_bold not in joined

        # 200-row table automatically falls back to st.dataframe instead of HTML table
        big_rows = [[{"text": f"Row {i}"}, {"text": xss_bold}, {"text": "OK"}] for i in range(200)]
        ui.render_styled_table(headers=["Name", "Purpose", "Status"], rows=big_rows)
        assert len(captured_dfs) == 1
        assert len(captured_dfs[0]) == 200


def test_theme_definitions_and_chooser() -> None:
    # 1. Default theme is Official Navy and only the default theme remains in ui.THEMES
    assert ui.DEFAULT_THEME == "Official Navy"
    assert list(ui.THEMES.keys()) == ["Official Navy"]

    required_groups = {"entry", "khata_nikasi", "wallets_transfer", "day_close", "import_backup", "master"}
    required_badges = {"pending", "partly settled", "settled", "closed", "reopened", "error"}

    for name, theme in ui.THEMES.items():
        missing = set(ui.REQUIRED_THEME_KEYS) - set(theme.keys())
        assert not missing, f"Theme '{name}' missing keys: {missing}"
        assert set(theme["header_gradients"].keys()) == required_groups
        assert required_badges.issubset(set(theme["badges"].keys()))
        assert theme["in_green"]
        assert theme["out_red"]

        # Zero external CDN or Google Fonts links in generated CSS
        rendered_css: list[str] = []
        with patch("streamlit.markdown", side_effect=lambda s, **kw: rendered_css.append(str(s))):
            ui.apply_base_styles()
            css_lower = "\n".join(rendered_css).lower()
            assert "fonts.googleapis" not in css_lower
            assert "http://" not in css_lower
            assert "https://" not in css_lower
            assert theme["primary"].lower() in css_lower
            assert theme["bg_start"].lower() in css_lower

    # 2. Verify selectors are removed from app.py & ui.py while Official Navy stays active
    assert not hasattr(ui, "render_look_choosers")
    assert not hasattr(ui, "render_theme_chooser")
    assert not hasattr(ui, "apply_query_param_resets")
    at_app = AppTest.from_file(str(PROJECT_DIR / "app.py"), default_timeout=15)
    at_app.session_state["auth_logged_in"] = True
    fake_summary = {"total_in": Decimal("0.00"), "total_out": Decimal("0.00"), "net": Decimal("0.00")}
    with (
        patch("db.fetch_today_summary", return_value=fake_summary),
        patch("db.fetch_categories", return_value=[{"id": "c1", "name": "Business / व्यापार", "direction_type": "Both", "is_active": True}]),
        patch("db.fetch_people", return_value=[]),
        patch("db.fetch_accounts", return_value=_sample_accounts()),
        patch("db.fetch_recent_transactions", return_value=[]),
    ):
        at_app.run()
        assert not at_app.exception
        assert len(at_app.sidebar.selectbox) == 0
        assert len(at_app.sidebar.expander) == 0
        assert len(at_app.get("popover")) == 0
        assert ui.THEMES["Official Navy"]["bg_start"].lower() in "\n".join(m.value for m in at_app.markdown).lower()


def test_all_pages_render_and_xss_under_every_theme() -> None:
    fake_cats = [
        {"id": "c1", "name": "Business / व्यापार", "direction_type": "Both", "is_active": True},
        {"id": "c2", "name": db.CAT_PURANA_HISAAB, "direction_type": "Both", "is_active": True},
        {"id": "c3", "name": db.CAT_COUNTER_NIKASI, "direction_type": "Out", "is_active": True},
    ]
    fake_people = [
        {"id": "p1", "name": "Ramesh", "mobile": "9999999999", "person_type": "Staff", "is_active": True}
    ]
    fake_accounts = _sample_accounts()
    xss_script = "<script>alert(1)</script>"
    xss_bold = "<b>x</b>"
    fake_txns = [
        {
            "id": "tx1",
            "txn_date": date.today().isoformat(),
            "direction": "Out",
            "amount": 2500.0,
            "category_id": "c3",
            "category_name": db.CAT_COUNTER_NIKASI,
            "person_id": "p1",
            "person_name": xss_script,
            "account_id": "a_cash",
            "account_name": "Cash / नकद",
            "payment_mode": "Cash",
            "purpose": xss_bold,
            "remarks": f"{xss_script} {xss_bold}",
            "created_at": "2026-12-16T00:00:00Z",
        }
    ]
    fake_obs = [
        {
            "id": "ob1",
            "person_id": "p1",
            "person_name": xss_script,
            "kind": "Lena",
            "amount": 1000.0,
            "as_of": "2026-12-01",
            "remarks": xss_bold,
            "created_at": "2026-12-01T00:00:00Z",
        }
    ]
    fake_transfers = [
        {
            "id": "tr1",
            "transfer_date": "2026-12-16",
            "from_account_id": "a_bank",
            "to_account_id": "a_cash",
            "from_account_name": "Bank / बैंक",
            "to_account_name": "Cash / नकद",
            "amount": 1000.0,
            "remarks": "ATM",
            "created_at": "2026-12-16T00:00:00Z",
        }
    ]
    backup_tables = {
        "ph_transactions": fake_txns,
        "ph_categories": fake_cats,
        "ph_people": fake_people,
        "ph_opening_balances": fake_obs,
        "ph_accounts": fake_accounts,
        "ph_transfers": fake_transfers,
        "ph_import_batches": [],
        "ph_nikasi_settlements": [],
        "ph_day_closes": [],
        "ph_day_close_log": [],
    }
    fake_summary = {"total_in": Decimal("100.00"), "total_out": Decimal("50.00"), "net": Decimal("50.00")}

    page_specs = [
        (
            "pages/quick_entry.py",
            [
                patch("db.fetch_today_summary", return_value=fake_summary),
                patch("db.fetch_categories", return_value=fake_cats),
                patch("db.fetch_people", return_value=fake_people),
                patch("db.fetch_accounts", return_value=fake_accounts),
                patch("db.fetch_recent_transactions", return_value=fake_txns),
            ],
        ),
        (
            "pages/transactions.py",
            [
                patch("db.fetch_entries_missing_person", return_value=[]),
                patch("db.fetch_categories", return_value=fake_cats),
                patch("db.fetch_people", return_value=fake_people),
                patch("db.fetch_accounts", return_value=fake_accounts),
                patch("db.fetch_transactions", return_value=fake_txns),
                patch("db.get_transaction_nikasi_lock_reason", return_value=None),
                patch("db.get_closed_dates", return_value=set()),
            ],
        ),
        (
            "pages/khata.py",
            [
                patch("db.fetch_entries_missing_person", return_value=[]),
                patch("db.fetch_people", return_value=[{"id": "p1", "name": xss_script, "mobile": "999", "person_type": "Staff", "is_active": True}]),
                patch("db.fetch_opening_balances", return_value=fake_obs),
                patch("db.fetch_transactions", return_value=fake_txns),
            ],
        ),
        (
            "pages/counter_nikasi.py",
            [
                patch("db.fetch_entries_missing_person", return_value=[]),
                patch("db.fetch_people", return_value=fake_people),
                patch("db.fetch_accounts", return_value=fake_accounts),
                patch("db.fetch_counter_nikasi_entries", return_value=fake_txns),
                patch("db.fetch_nikasi_settlements", return_value=[]),
            ],
        ),
        (
            "pages/wallets.py",
            [
                patch("db.fetch_accounts", return_value=fake_accounts),
                patch("db.fetch_transactions", return_value=fake_txns),
                patch("db.fetch_transfers", return_value=fake_transfers),
                patch("db.wallet_has_entries", return_value=True),
                patch("db.fetch_day_closes", return_value=[]),
            ],
        ),
        (
            "pages/transfer.py",
            [
                patch("db.fetch_accounts", return_value=fake_accounts),
                patch("db.fetch_transfers", return_value=fake_transfers),
                patch("db.get_closed_dates", return_value=set()),
            ],
        ),
        (
            "pages/day_close.py",
            [
                patch("db.fetch_accounts", return_value=fake_accounts),
                patch("db.fetch_day_closes", return_value=[]),
                patch("db.fetch_transactions", return_value=fake_txns),
                patch("db.fetch_transfers", return_value=fake_transfers),
                patch("db.fetch_day_close_logs", return_value=[]),
            ],
        ),
        (
            "pages/import_data.py",
            [
                patch("db.fetch_categories", return_value=fake_cats),
                patch("db.fetch_people", return_value=fake_people),
                patch("db.fetch_accounts", return_value=fake_accounts),
                patch("db.fetch_import_batches", return_value=[]),
            ],
        ),
        ("pages/people.py", [patch("db.fetch_people", return_value=fake_people)]),
        ("pages/categories.py", [patch("db.fetch_categories", return_value=fake_cats)]),
        ("pages/backup.py", [patch("db.fetch_all_tables_for_backup", return_value=backup_tables)]),
    ]

    for theme_name in ui.THEMES:
        for page_file, patches in page_specs:
            at = AppTest.from_file(str(PROJECT_DIR / page_file), default_timeout=10)
            at.session_state["auth_logged_in"] = True
            at.session_state["ui_theme"] = theme_name
            with ExitStack() as stack:
                for p in patches:
                    stack.enter_context(p)
                at.run()
            assert not at.exception, f"[{theme_name}] Exception on {page_file}: {at.exception}"

            if page_file in ("pages/quick_entry.py", "pages/khata.py", "pages/counter_nikasi.py"):
                rendered = "\n".join(m.value for m in at.markdown)
                assert "&lt;script&gt;alert(1)&lt;/script&gt;" in rendered
                assert xss_script not in rendered
                if page_file == "pages/quick_entry.py":
                    assert "&lt;b&gt;x&lt;/b&gt;" in rendered
                    assert xss_bold not in rendered


# ---------------------------------------------------------------------------
# Step 9 Restore Tests
# ---------------------------------------------------------------------------


def _parse_sql_defined_columns() -> dict[str, set[str]]:
    """Parse real CREATE TABLE & ALTER TABLE ADD COLUMN definitions from schema.sql + step2..6.sql."""
    import re

    sql_files = [
        "schema.sql",
        "step2.sql",
        "step3.sql",
        "step4.sql",
        "step5.sql",
        "step6.sql",
    ]
    tables: dict[str, set[str]] = {}
    for fname in sql_files:
        text = (PROJECT_DIR / fname).read_text(encoding="utf-8")
        # Strip -- line comments so words inside comments never confuse table parsing
        cleaned = "\n".join(
            re.sub(r"--.*$", "", line) for line in text.splitlines()
        )
        for m in re.finditer(
            r"CREATE\s+TABLE\s+IF\s+NOT\s+EXISTS\s+(?:public\.)?(ph_[a-z_]+)\s*\((.*?)\)\s*;",
            cleaned,
            flags=re.IGNORECASE | re.DOTALL,
        ):
            tname = m.group(1)
            body = m.group(2)
            cols = tables.setdefault(tname, set())
            # Split top-level comma-separated items
            depth = 0
            cur: list[str] = []
            parts: list[str] = []
            for ch in body:
                if ch == "(":
                    depth += 1
                elif ch == ")":
                    depth -= 1
                if ch == "," and depth == 0:
                    parts.append("".join(cur))
                    cur = []
                else:
                    cur.append(ch)
            if cur:
                parts.append("".join(cur))
            for item in parts:
                stmt = item.strip()
                if not stmt:
                    continue
                first_word = stmt.split()[0].upper()
                if first_word in ("CONSTRAINT", "PRIMARY", "UNIQUE", "CHECK", "FOREIGN"):
                    continue
                cols.add(stmt.split()[0])

        for m in re.finditer(
            r"ALTER\s+TABLE\s+(?:public\.)?(ph_[a-z_]+)\s+ADD\s+COLUMN\s+IF\s+NOT\s+EXISTS\s+([a-z_]+)\b",
            cleaned,
            flags=re.IGNORECASE,
        ):
            tname, col = m.group(1), m.group(2)
            tables.setdefault(tname, set()).add(col)

    return tables


def test_sql_schema_backup_and_restore_column_completeness() -> None:
    import ast
    import re

    real_cols = _parse_sql_defined_columns()
    assert set(real_cols.keys()) == set(db.BACKUP_TABLE_ORDER)

    # 1. Parse pages/backup.py _TABLE_COLUMNS without executing Streamlit runtime
    backup_src = (PROJECT_DIR / "pages/backup.py").read_text(encoding="utf-8")
    tree = ast.parse(backup_src)
    backup_cols: dict[str, list[str]] = {}
    for node in tree.body:
        target_name = None
        val_node = None
        if isinstance(node, ast.AnnAssign) and isinstance(node.target, ast.Name):
            target_name = node.target.id
            val_node = node.value
        elif isinstance(node, ast.Assign) and len(node.targets) == 1 and isinstance(node.targets[0], ast.Name):
            target_name = node.targets[0].id
            val_node = node.value
        if target_name == "_TABLE_COLUMNS" and val_node is not None:
            backup_cols = ast.literal_eval(val_node)
            break
    assert set(backup_cols.keys()) == set(real_cols.keys())

    # 2. Parse step9.sql ph_restore_backup INSERT INTO public.<table> (...) column lists
    step9_sql = (PROJECT_DIR / "step9.sql").read_text(encoding="utf-8")
    insert_cols: dict[str, list[str]] = {}
    for m in re.finditer(
        r"INSERT\s+INTO\s+public\.(ph_[a-z_]+)\s*\((.*?)\)\s*SELECT\b",
        step9_sql,
        flags=re.IGNORECASE | re.DOTALL,
    ):
        tname = m.group(1)
        cols = [c.strip() for c in m.group(2).split(",") if c.strip()]
        insert_cols[tname] = cols

    assert set(insert_cols.keys()) == set(real_cols.keys())

    for tname, expected_set in real_cols.items():
        assert set(db.BACKUP_TABLE_COLUMNS[tname]) == expected_set, (
            f"db.BACKUP_TABLE_COLUMNS[{tname}] mismatch: {set(db.BACKUP_TABLE_COLUMNS[tname]) ^ expected_set}"
        )
        assert set(backup_cols[tname]) == expected_set, (
            f"backup.py _TABLE_COLUMNS[{tname}] mismatch: {set(backup_cols[tname]) ^ expected_set}"
        )
        assert set(insert_cols[tname]) == expected_set, (
            f"step9.sql INSERT[{tname}] mismatch: {set(insert_cols[tname]) ^ expected_set}"
        )

    # 3. Pre-delete checks, post-insert row count verification & service_role-only grants
    assert "DELETE FROM public.ph_categories WHERE id IS NOT NULL;" in step9_sql
    assert "DELETE FROM public.ph_accounts WHERE id IS NOT NULL;" in step9_sql
    del_pos = step9_sql.index("DELETE FROM public.ph_categories WHERE id IS NOT NULL;")
    pre_del = step9_sql[:del_pos]
    for prot_cat in db.PROTECTED_REPORT_CATEGORIES:
        assert prot_cat in pre_del
    assert "account_type' = 'Cash'" in pre_del
    assert "ROW_COUNT" in step9_sql[del_pos:]
    assert "jsonb_array_length(v_transactions)" in step9_sql[del_pos:]
    assert "GRANT EXECUTE ON FUNCTION public.ph_restore_backup(jsonb, boolean) TO service_role" in step9_sql

    # 4. Danger reset file lives in docs/danger/, starts with DO $$ RAISE EXCEPTION, and is never wired into app
    danger_sql = (PROJECT_DIR / "docs/danger/reset_for_restore_test.sql").read_text(encoding="utf-8")
    assert "DO $$" in danger_sql
    assert "Remove this guard only if you are sure you are on TEST data" in danger_sql
    assert danger_sql.index("RAISE EXCEPTION") < danger_sql.index("TRUNCATE TABLE")
    for py_path in list(PROJECT_DIR.glob("*.py")) + list((PROJECT_DIR / "pages").glob("*.py")):
        assert "reset_for_restore_test" not in py_path.read_text(encoding="utf-8")


def test_restore_enable_toggle_and_single_password_check() -> None:
    fake_cats = [{"id": "c1", "name": "Business / व्यापार", "direction_type": "Both", "is_active": True}]
    fake_summary = {"total_in": Decimal("0.00"), "total_out": Decimal("0.00"), "net": Decimal("0.00")}

    # 1. Disabled by default (ENABLE_RESTORE missing or false)
    with patch("db.get_setting", side_effect=lambda k: "secret123" if k == "APP_PASSWORD" else None):
        assert db.is_restore_enabled() is False
        at_off = AppTest.from_file(str(PROJECT_DIR / "app.py"), default_timeout=15)
        at_off.session_state["auth_logged_in"] = True
        with (
            patch("db.fetch_today_summary", return_value=fake_summary),
            patch("db.fetch_categories", return_value=fake_cats),
            patch("db.fetch_people", return_value=[]),
            patch("db.fetch_accounts", return_value=_sample_accounts()),
            patch("db.fetch_recent_transactions", return_value=[]),
        ):
            at_off.run()
            assert not at_off.exception

        # Direct page load also refuses when disabled
        at_page_off = AppTest.from_file(str(PROJECT_DIR / "pages/restore.py"), default_timeout=10)
        at_page_off.session_state["auth_logged_in"] = True
        at_page_off.run()
        assert any("disabled by default" in e.value.lower() for e in at_page_off.error)

        # db.restore_backup_json refuses when disabled
        with pytest.raises(db.RestoreError, match="disabled by default"):
            db.restore_backup_json({"tables": {t: [] for t in db.BACKUP_TABLE_ORDER}})

    # 2. Enabled when ENABLE_RESTORE = "true"
    with patch(
        "db.get_setting",
        side_effect=lambda k: "true" if k == "ENABLE_RESTORE" else ("secret123" if k == "APP_PASSWORD" else None),
    ):
        assert db.is_restore_enabled() is True
        at_on = AppTest.from_file(str(PROJECT_DIR / "app.py"), default_timeout=15)
        at_on.session_state["auth_logged_in"] = True
        with (
            patch("db.fetch_today_summary", return_value=fake_summary),
            patch("db.fetch_categories", return_value=fake_cats),
            patch("db.fetch_people", return_value=[]),
            patch("db.fetch_accounts", return_value=_sample_accounts()),
            patch("db.fetch_recent_transactions", return_value=[]),
        ):
            at_on.run()
            assert not at_on.exception

    # 3. Single shared password comparison function (only ui.verify_app_password uses hmac.compare_digest)
    restore_src = (PROJECT_DIR / "pages/restore.py").read_text(encoding="utf-8")
    assert "hmac.compare_digest" not in restore_src
    assert "ui.verify_app_password(" in restore_src


def _build_rich_backup_tables() -> dict[str, list[dict]]:
    import uuid

    def u(n: int) -> str:
        return str(uuid.UUID(int=n))

    cat_names = sorted(db.SEEDED_DEFAULT_CATEGORIES, key=lambda x: x[0])
    cats = [
        {
            "id": u(100 + i),
            "name": cname,
            "direction_type": dtype,
            "is_active": True,
            "created_at": "2026-12-01T00:00:00Z",
        }
        for i, (cname, dtype) in enumerate(cat_names, start=1)
    ]
    cat_id = {c["name"]: c["id"] for c in cats}

    cash_id, bank_id, upi_id = u(201), u(202), u(203)
    accounts = [
        {
            "id": cash_id,
            "name": "Cash / नकद",
            "account_type": "Cash",
            "opening_balance": 5000.0,
            "opening_date": "2026-12-01",
            "is_active": True,
            "created_at": "2026-12-01T00:00:00Z",
        },
        {
            "id": bank_id,
            "name": "Bank / बैंक",
            "account_type": "Bank",
            "opening_balance": 10000.0,
            "opening_date": "2026-12-01",
            "is_active": True,
            "created_at": "2026-12-01T00:00:00Z",
        },
        {
            "id": upi_id,
            "name": "UPI",
            "account_type": "UPI",
            "opening_balance": 0.0,
            "opening_date": None,
            "is_active": True,
            "created_at": "2026-12-01T00:00:00Z",
        },
    ]

    p1, p2 = u(301), u(302)
    people = [
        {
            "id": p1,
            "name": "Ramesh Kumar",
            "mobile": "9876543210",
            "person_type": "Staff",
            "is_active": True,
            "created_at": "2026-12-01T00:00:00Z",
        },
        {
            "id": p2,
            "name": "Suresh Trader",
            "mobile": "9123456789",
            "person_type": "Party",
            "is_active": True,
            "created_at": "2026-12-01T00:00:00Z",
        },
    ]

    batch1 = u(401)
    batches = [
        {
            "id": batch1,
            "created_at": "2026-12-10T10:00:00Z",
            "file_name": "notebook_dec.xlsx",
            "rows_total": 1,
            "rows_imported": 1,
            "rows_skipped": 0,
            "status": "Imported",
            "undone_at": None,
        }
    ]

    tx_sale = u(501)
    tx_nikasi_1 = u(502)
    tx_nikasi_ret = u(503)
    tx_nikasi_2 = u(504)
    tx_udhaar = u(505)
    transactions = [
        {
            "id": tx_sale,
            "txn_date": "2026-12-10",
            "direction": "In",
            "amount": 3000.0,
            "category_id": cat_id["Business / व्यापार"],
            "person_id": None,
            "account_id": cash_id,
            "import_batch_id": batch1,
            "payment_mode": "Cash",
            "purpose": "Counter sale",
            "remarks": None,
            "created_at": "2026-12-10T10:05:00Z",
            "updated_at": None,
        },
        {
            "id": tx_nikasi_1,
            "txn_date": "2026-12-10",
            "direction": "Out",
            "amount": 2000.0,
            "category_id": cat_id[db.CAT_COUNTER_NIKASI],
            "person_id": p1,
            "account_id": cash_id,
            "import_batch_id": None,
            "payment_mode": "Cash",
            "purpose": "Market purchase",
            "remarks": None,
            "created_at": "2026-12-10T11:00:00Z",
            "updated_at": None,
        },
        {
            "id": tx_nikasi_ret,
            "txn_date": "2026-12-10",
            "direction": "In",
            "amount": 800.0,
            "category_id": cat_id[db.CAT_NIKASI_WAPAS],
            "person_id": p1,
            "account_id": cash_id,
            "import_batch_id": None,
            "payment_mode": "Cash",
            "purpose": "Nikasi Wapas (Market purchase)",
            "remarks": "Cash left",
            "created_at": "2026-12-10T15:00:00Z",
            "updated_at": None,
        },
        {
            "id": tx_nikasi_2,
            "txn_date": "2026-12-11",
            "direction": "Out",
            "amount": 1000.0,
            "category_id": cat_id[db.CAT_COUNTER_NIKASI],
            "person_id": p1,
            "account_id": cash_id,
            "import_batch_id": None,
            "payment_mode": "Cash",
            "purpose": "Fuel",
            "remarks": None,
            "created_at": "2026-12-11T09:00:00Z",
            "updated_at": None,
        },
        {
            "id": tx_udhaar,
            "txn_date": "2026-12-11",
            "direction": "Out",
            "amount": 1500.0,
            "category_id": cat_id[db.CAT_UDHAAR_DIYA],
            "person_id": p2,
            "account_id": upi_id,
            "import_batch_id": None,
            "payment_mode": "UPI",
            "purpose": "Short loan",
            "remarks": None,
            "created_at": "2026-12-11T12:00:00Z",
            "updated_at": None,
        },
    ]

    opening_balances = [
        {
            "id": u(601),
            "person_id": p2,
            "kind": "Lena",
            "amount": 4000.0,
            "as_of": "2026-12-01",
            "remarks": "Old bill",
            "created_at": "2026-12-01T00:00:00Z",
        }
    ]

    transfers = [
        {
            "id": u(701),
            "transfer_date": "2026-12-10",
            "from_account_id": cash_id,
            "to_account_id": bank_id,
            "amount": 500.0,
            "remarks": "Bank deposit",
            "created_at": "2026-12-10T17:00:00Z",
        }
    ]

    settlements = [
        {
            "id": u(801),
            "nikasi_txn_id": tx_nikasi_1,
            "settle_date": "2026-12-10",
            "settle_type": "Returned",
            "amount": 800.0,
            "wallet_id": cash_id,
            "return_txn_id": tx_nikasi_ret,
            "remarks": "Cash left",
            "created_at": "2026-12-10T15:00:00Z",
        },
        {
            "id": u(802),
            "nikasi_txn_id": tx_nikasi_1,
            "settle_date": "2026-12-11",
            "settle_type": "Adjusted",
            "amount": 500.0,
            "wallet_id": None,
            "return_txn_id": None,
            "remarks": "Adjusted in salary",
            "created_at": "2026-12-11T18:00:00Z",
        },
    ]

    # Note: 2026-12-10 was Closed, so inserting transactions/transfers BEFORE day_closes is critical!
    day_closes = [
        {
            "id": u(901),
            "close_date": "2026-12-10",
            "wallet_id": cash_id,
            "opening_cash": 5000.0,
            "total_in": 3800.0,
            "total_out": 2000.0,
            "transfers_in": 0.0,
            "transfers_out": 500.0,
            "expected_cash": 6300.0,
            "actual_cash": 6300.0,
            "difference": 0.0,
            "remarks": None,
            "status": "Closed",
            "closed_at": "2026-12-10T21:00:00Z",
            "reopened_at": None,
        }
    ]
    day_close_log = [
        {
            "id": u(1001),
            "close_date": "2026-12-10",
            "action": "Closed",
            "reason": None,
            "expected_cash": 6300.0,
            "actual_cash": 6300.0,
            "difference": 0.0,
            "created_at": "2026-12-10T21:00:00Z",
        }
    ]
    return {
        "ph_people": people,
        "ph_categories": cats,
        "ph_accounts": accounts,
        "ph_import_batches": batches,
        "ph_transactions": transactions,
        "ph_opening_balances": opening_balances,
        "ph_transfers": transfers,
        "ph_nikasi_settlements": settlements,
        "ph_day_closes": day_closes,
        "ph_day_close_log": day_close_log,
    }


def test_restore_validation_errors_and_legacy_backup() -> None:
    rich_tables = _build_rich_backup_tables()
    payload = db.build_json_backup_payload(rich_tables)

    # 1. Corrupted JSON
    res_bad = db.validate_backup_payload(b"{not-valid-json")
    assert res_bad["ok"] is False

    # 2. Missing column
    bad_col_payload = json.loads(json.dumps(payload, default=str))
    del bad_col_payload["tables"]["ph_transactions"][0]["amount"]
    res_col = db.validate_backup_payload(json.dumps(bad_col_payload).encode("utf-8"))
    assert res_col["ok"] is False
    assert any("missing columns" in e.lower() for e in res_col["errors"])

    # 3. Wrong foreign-key reference
    bad_ref_payload = json.loads(json.dumps(payload, default=str))
    bad_ref_payload["tables"]["ph_transactions"][0]["category_id"] = "00000000-0000-0000-0000-999999999999"
    res_ref = db.validate_backup_payload(json.dumps(bad_ref_payload).encode("utf-8"))
    assert res_ref["ok"] is False
    assert any("category_id" in e for e in res_ref["errors"])

    # 4. Missing protected category & missing Cash wallet
    bad_cat_payload = json.loads(json.dumps(payload, default=str))
    bad_cat_payload["tables"]["ph_categories"] = [
        c for c in bad_cat_payload["tables"]["ph_categories"] if c["name"] != db.CAT_COUNTER_NIKASI
    ]
    res_cat = db.validate_backup_payload(json.dumps(bad_cat_payload).encode("utf-8"))
    assert res_cat["ok"] is False

    bad_cash_payload = json.loads(json.dumps(payload, default=str))
    bad_cash_payload["tables"]["ph_accounts"] = [
        a for a in bad_cash_payload["tables"]["ph_accounts"] if a["account_type"] != "Cash"
    ]
    res_cash = db.validate_backup_payload(json.dumps(bad_cash_payload).encode("utf-8"))
    assert res_cash["ok"] is False

    # 5. Size limit refusal
    with patch("db.RESTORE_MAX_BYTES", 200):
        res_big = db.validate_backup_payload(json.dumps(payload, default=str).encode("utf-8"))
        assert res_big["ok"] is False
        assert any("size limit" in e.lower() for e in res_big["errors"])

    # 6. Older backup without manifest is accepted with a clear warning
    legacy_payload = {"exported_at_ist_date": "2026-12-12", "tables": payload["tables"]}
    res_legacy = db.validate_backup_payload(json.dumps(legacy_payload, default=str).encode("utf-8"))
    assert res_legacy["ok"] is True
    assert res_legacy["has_manifest"] is False
    assert any("without manifest" in w.lower() for w in res_legacy["warnings"])


def test_restore_full_roundtrip_and_guards() -> None:
    rich_tables = _build_rich_backup_tables()
    backup_payload = db.build_json_backup_payload(rich_tables)
    backup_bytes = json.dumps(backup_payload, indent=2, ensure_ascii=False, default=str).encode("utf-8")

    # Seeded defaults (untouched schema.sql state)
    import uuid

    seeded_cats = [
        {"id": str(uuid.uuid4()), "name": cname, "direction_type": dtype, "is_active": True, "created_at": "2026-12-18T00:00:00Z"}
        for cname, dtype in sorted(db.SEEDED_DEFAULT_CATEGORIES, key=lambda x: x[0])
    ]
    seeded_accs = [
        {"id": str(uuid.uuid4()), "name": wname, "account_type": wtype, "opening_balance": 0.0, "opening_date": None, "is_active": True, "created_at": "2026-12-18T00:00:00Z"}
        for wname, wtype in sorted(db.SEEDED_DEFAULT_WALLETS, key=lambda x: x[0])
    ]

    # Mocked target DB starts with untouched schema.sql defaults (all operational tables empty)
    mock_db: dict[str, list[dict]] = {t: [] for t in db.BACKUP_TABLE_ORDER}
    mock_db["ph_categories"] = list(seeded_cats)
    mock_db["ph_accounts"] = list(seeded_accs)

    # 1. Non-empty database refusal
    non_empty_db = {t: list(rows) for t, rows in mock_db.items()}
    non_empty_db["ph_transactions"] = [rich_tables["ph_transactions"][0]]
    ok_empty, msg_empty, _ = db.check_restore_target_empty(non_empty_db)
    assert ok_empty is False
    assert "already contains data" in msg_empty.lower()

    # 2. Fake atomic RPC simulating dependency-order inserts & Day Close trigger enforcement
    class _FakeResp:
        def __init__(self, data):
            self.data = data

    class _FakeRpcCall:
        def __init__(self, fn_name: str, params: dict):
            self.fn_name = fn_name
            self.params = params

        def execute(self):
            assert self.fn_name == "ph_restore_backup"
            assert self.params["p_enabled"] is True
            ok_tgt, err_tgt, _ = db.check_restore_target_empty(mock_db)
            if not ok_tgt:
                raise RuntimeError(err_tgt)
            src_tables = self.params["p_payload"]["tables"]
            # Simulate dependency-order insertion (day_closes MUST come after transactions/transfers/settlements)
            closed_so_far: set[str] = set()
            mock_db["ph_categories"] = []
            mock_db["ph_accounts"] = []
            for tname in db.BACKUP_TABLE_ORDER:
                rows = [dict(r) for r in src_tables[tname]]
                if tname == "ph_transactions":
                    assert all(r["txn_date"] not in closed_so_far for r in rows)
                if tname == "ph_day_closes":
                    closed_so_far.update(r["close_date"] for r in rows if r["status"] == "Closed")
                mock_db[tname] = rows
            return _FakeResp({t: len(mock_db[t]) for t in db.BACKUP_TABLE_ORDER})

    class _FakeClient:
        def rpc(self, fn_name: str, params: dict):
            return _FakeRpcCall(fn_name, params)

    def _get_setting(key: str):
        if key == "ENABLE_RESTORE":
            return "true"
        if key == "APP_PASSWORD":
            return "restore_test_pw_14"
        return None

    with (
        patch("db.get_setting", side_effect=_get_setting),
        patch("db.fetch_all_tables_for_backup", side_effect=lambda: {k: list(v) for k, v in mock_db.items()}),
        patch("db.get_supabase", return_value=_FakeClient()),
    ):
        at = AppTest.from_file(str(PROJECT_DIR / "pages/restore.py"), default_timeout=15)
        at.session_state["auth_logged_in"] = True
        at.run()
        assert not at.exception

        # Upload backup JSON -> Step 1 Validate renders PASS
        at.get("file_uploader")[0].upload("paisa_hisaab_backup.json", backup_bytes, "application/json").run()
        assert not at.exception
        assert any("Validation PASSED" in s.value for s in at.success)

        # Wrong password uses shared ui.verify_app_password & updates global lockout
        at.text_input(key="rst_confirm_word").set_value("RESTORE")
        at.text_input(key="rst_password").set_value("wrong_pw")
        at.button(key="rst_submit_btn").click().run()
        assert any("4 attempt(s) left" in e.value for e in at.error)

        # Correct password executes atomic Restore & Step 3 Verify
        at.text_input(key="rst_confirm_word").set_value("RESTORE")
        at.text_input(key="rst_password").set_value("restore_test_pw_14")
        at.button(key="rst_submit_btn").click().run()
        assert not at.exception
        assert any("Verification PASSED" in s.value for s in at.success)

        # Compare EVERY table, original UUID id, wallet balance, and Counter Nikasi status
        for tname in db.BACKUP_TABLE_ORDER:
            exp_ids = [r["id"] for r in rich_tables[tname]]
            act_ids = [r["id"] for r in mock_db[tname]]
            assert act_ids == exp_ids, f"ID mismatch after restore in {tname}"

        exp_snap = db.compute_backup_snapshot(rich_tables)
        act_snap = db.compute_backup_snapshot(mock_db)
        assert act_snap == exp_snap

        # Verify Cash wallet balance = 5000 + 3000 - 2000 + 800 - 1000 - 500 = 5300.00
        cash_bal = next(w["balance"] for w in act_snap["wallet_balances"] if w["account_type"] == "Cash")
        assert cash_bal == "5300.00"
        # Bank = 10000 + 500 = 10500.00; UPI = -1500.00
        bank_bal = next(w["balance"] for w in act_snap["wallet_balances"] if w["account_type"] == "Bank")
        upi_bal = next(w["balance"] for w in act_snap["wallet_balances"] if w["account_type"] == "UPI")
        assert bank_bal == "10500.00"
        assert upi_bal == "-1500.00"

        # Double click / second restore attempt is refused because DB is now non-empty
        assert any("already contains data" in e.value.lower() for e in at.error)
        with pytest.raises(db.RestoreError, match="already contains data"):
            db.restore_backup_json(backup_payload, raw_bytes_len=len(backup_bytes))


def test_style_definitions_and_chooser() -> None:
    assert ui.DEFAULT_STYLE == "Modern Cards"
    assert list(ui.STYLES.keys()) == ["Modern Cards"]

    for sname, sdict in ui.STYLES.items():
        missing = set(ui.REQUIRED_STYLE_KEYS) - set(sdict.keys())
        assert not missing, f"Style '{sname}' missing keys: {missing}"
        assert sdict["nav_position"] == "sidebar"

        rendered_css: list[str] = []
        with patch("streamlit.markdown", side_effect=lambda s, **kw: rendered_css.append(str(s))):
            ui.apply_base_styles()
            css_lower = "\n".join(rendered_css).lower()
            assert "fonts.googleapis" not in css_lower
            assert "http://" not in css_lower
            assert "https://" not in css_lower

    # Verify style selectors are removed from app.py & pages while Modern Cards stays active
    at_app = AppTest.from_file(str(PROJECT_DIR / "app.py"), default_timeout=15)
    at_app.session_state["auth_logged_in"] = True
    fake_summary = {"total_in": Decimal("0.00"), "total_out": Decimal("0.00"), "net": Decimal("0.00")}
    with (
        patch("db.fetch_today_summary", return_value=fake_summary),
        patch("db.fetch_categories", return_value=[{"id": "c1", "name": "Business / व्यापार", "direction_type": "Both", "is_active": True}]),
        patch("db.fetch_people", return_value=[]),
        patch("db.fetch_accounts", return_value=_sample_accounts()),
        patch("db.fetch_recent_transactions", return_value=[]),
    ):
        at_app.run()
        assert not at_app.exception
        assert len(at_app.sidebar.selectbox) == 0
        assert len(at_app.sidebar.expander) == 0
        assert len(at_app.get("popover")) == 0
        assert ui.get_active_style_name() == "Modern Cards"
        assert ui.get_active_theme_name() == "Official Navy"


def test_all_pages_render_and_xss_under_every_style() -> None:
    fake_cats = [
        {"id": "c1", "name": "Business / व्यापार", "direction_type": "Both", "is_active": True},
        {"id": "c2", "name": db.CAT_PURANA_HISAAB, "direction_type": "Both", "is_active": True},
        {"id": "c3", "name": db.CAT_COUNTER_NIKASI, "direction_type": "Out", "is_active": True},
    ]
    fake_people = [
        {"id": "p1", "name": "Ramesh", "mobile": "9999999999", "person_type": "Staff", "is_active": True}
    ]
    fake_accounts = _sample_accounts()
    xss_script = "<script>alert(1)</script>"
    xss_bold = "<b>x</b>"
    fake_txns = [
        {
            "id": "tx1",
            "txn_date": date.today().isoformat(),
            "direction": "Out",
            "amount": 2500.0,
            "category_id": "c3",
            "category_name": db.CAT_COUNTER_NIKASI,
            "person_id": "p1",
            "person_name": xss_script,
            "account_id": "a_cash",
            "account_name": "Cash / नकद",
            "payment_mode": "Cash",
            "purpose": xss_bold,
            "remarks": f"{xss_script} {xss_bold}",
            "created_at": "2026-12-16T00:00:00Z",
        }
    ]
    fake_obs = [
        {
            "id": "ob1",
            "person_id": "p1",
            "person_name": xss_script,
            "kind": "Lena",
            "amount": 1000.0,
            "as_of": "2026-12-01",
            "remarks": xss_bold,
            "created_at": "2026-12-01T00:00:00Z",
        }
    ]
    fake_transfers = [
        {
            "id": "tr1",
            "transfer_date": "2026-12-16",
            "from_account_id": "a_bank",
            "to_account_id": "a_cash",
            "from_account_name": "Bank / बैंक",
            "to_account_name": "Cash / नकद",
            "amount": 1000.0,
            "remarks": "ATM",
            "created_at": "2026-12-16T00:00:00Z",
        }
    ]
    backup_tables = {
        "ph_transactions": fake_txns,
        "ph_categories": fake_cats,
        "ph_people": fake_people,
        "ph_opening_balances": fake_obs,
        "ph_accounts": fake_accounts,
        "ph_transfers": fake_transfers,
        "ph_import_batches": [],
        "ph_nikasi_settlements": [],
        "ph_day_closes": [],
        "ph_day_close_log": [],
    }
    fake_summary = {"total_in": Decimal("100.00"), "total_out": Decimal("50.00"), "net": Decimal("50.00")}

    page_specs = [
        (
            "pages/quick_entry.py",
            [
                patch("db.fetch_today_summary", return_value=fake_summary),
                patch("db.fetch_categories", return_value=fake_cats),
                patch("db.fetch_people", return_value=fake_people),
                patch("db.fetch_accounts", return_value=fake_accounts),
                patch("db.fetch_recent_transactions", return_value=fake_txns),
            ],
        ),
        (
            "pages/transactions.py",
            [
                patch("db.fetch_entries_missing_person", return_value=[]),
                patch("db.fetch_categories", return_value=fake_cats),
                patch("db.fetch_people", return_value=fake_people),
                patch("db.fetch_accounts", return_value=fake_accounts),
                patch("db.fetch_transactions", return_value=fake_txns),
                patch("db.get_transaction_nikasi_lock_reason", return_value=None),
                patch("db.get_closed_dates", return_value=set()),
            ],
        ),
        (
            "pages/khata.py",
            [
                patch("db.fetch_entries_missing_person", return_value=[]),
                patch("db.fetch_people", return_value=[{"id": "p1", "name": xss_script, "mobile": "999", "person_type": "Staff", "is_active": True}]),
                patch("db.fetch_opening_balances", return_value=fake_obs),
                patch("db.fetch_transactions", return_value=fake_txns),
            ],
        ),
        (
            "pages/counter_nikasi.py",
            [
                patch("db.fetch_entries_missing_person", return_value=[]),
                patch("db.fetch_people", return_value=fake_people),
                patch("db.fetch_accounts", return_value=fake_accounts),
                patch("db.fetch_counter_nikasi_entries", return_value=fake_txns),
                patch("db.fetch_nikasi_settlements", return_value=[]),
            ],
        ),
        (
            "pages/wallets.py",
            [
                patch("db.fetch_accounts", return_value=fake_accounts),
                patch("db.fetch_transactions", return_value=fake_txns),
                patch("db.fetch_transfers", return_value=fake_transfers),
                patch("db.wallet_has_entries", return_value=True),
                patch("db.fetch_day_closes", return_value=[]),
            ],
        ),
        (
            "pages/transfer.py",
            [
                patch("db.fetch_accounts", return_value=fake_accounts),
                patch("db.fetch_transfers", return_value=fake_transfers),
                patch("db.get_closed_dates", return_value=set()),
            ],
        ),
        (
            "pages/day_close.py",
            [
                patch("db.fetch_accounts", return_value=fake_accounts),
                patch("db.fetch_day_closes", return_value=[]),
                patch("db.fetch_transactions", return_value=fake_txns),
                patch("db.fetch_transfers", return_value=fake_transfers),
                patch("db.fetch_day_close_logs", return_value=[]),
            ],
        ),
        (
            "pages/import_data.py",
            [
                patch("db.fetch_categories", return_value=fake_cats),
                patch("db.fetch_people", return_value=fake_people),
                patch("db.fetch_accounts", return_value=fake_accounts),
                patch("db.fetch_import_batches", return_value=[]),
            ],
        ),
        ("pages/people.py", [patch("db.fetch_people", return_value=fake_people)]),
        ("pages/categories.py", [patch("db.fetch_categories", return_value=fake_cats)]),
        ("pages/backup.py", [patch("db.fetch_all_tables_for_backup", return_value=backup_tables)]),
    ]

    combos: list[tuple[str, str]] = [
        (sname, ui.DEFAULT_THEME) for sname in ui.STYLES
    ]

    for style_name, theme_name in combos:
        for page_file, patches in page_specs:
            at = AppTest.from_file(str(PROJECT_DIR / page_file), default_timeout=10)
            at.session_state["auth_logged_in"] = True
            at.session_state["ui_style"] = style_name
            at.session_state["ui_theme"] = theme_name
            with ExitStack() as stack:
                for p in patches:
                    stack.enter_context(p)
                at.run()
            assert not at.exception, f"[{style_name} + {theme_name}] Exception on {page_file}: {at.exception}"

            if page_file in ("pages/quick_entry.py", "pages/khata.py", "pages/counter_nikasi.py"):
                rendered = "\n".join(m.value for m in at.markdown)
                assert "&lt;script&gt;alert(1)&lt;/script&gt;" in rendered
                assert xss_script not in rendered
                if page_file == "pages/quick_entry.py":
                    assert "&lt;b&gt;x&lt;/b&gt;" in rendered
                    assert xss_bold not in rendered


# ---------------------------------------------------------------------------
# Step 9 Restore Tests
# ---------------------------------------------------------------------------


def _parse_sql_defined_columns() -> dict[str, set[str]]:
    """Parse real CREATE TABLE & ALTER TABLE ADD COLUMN definitions from schema.sql + step2..6.sql."""
    import re

    sql_files = [
        "schema.sql",
        "step2.sql",
        "step3.sql",
        "step4.sql",
        "step5.sql",
        "step6.sql",
    ]
    tables: dict[str, set[str]] = {}
    for fname in sql_files:
        text = (PROJECT_DIR / fname).read_text(encoding="utf-8")
        # Strip -- line comments so words inside comments never confuse table parsing
        cleaned = "\n".join(
            re.sub(r"--.*$", "", line) for line in text.splitlines()
        )
        for m in re.finditer(
            r"CREATE\s+TABLE\s+IF\s+NOT\s+EXISTS\s+(?:public\.)?(ph_[a-z_]+)\s*\((.*?)\)\s*;",
            cleaned,
            flags=re.IGNORECASE | re.DOTALL,
        ):
            tname = m.group(1)
            body = m.group(2)
            cols = tables.setdefault(tname, set())
            # Split top-level comma-separated items
            depth = 0
            cur: list[str] = []
            parts: list[str] = []
            for ch in body:
                if ch == "(":
                    depth += 1
                elif ch == ")":
                    depth -= 1
                if ch == "," and depth == 0:
                    parts.append("".join(cur))
                    cur = []
                else:
                    cur.append(ch)
            if cur:
                parts.append("".join(cur))
            for item in parts:
                stmt = item.strip()
                if not stmt:
                    continue
                first_word = stmt.split()[0].upper()
                if first_word in ("CONSTRAINT", "PRIMARY", "UNIQUE", "CHECK", "FOREIGN"):
                    continue
                cols.add(stmt.split()[0])

        for m in re.finditer(
            r"ALTER\s+TABLE\s+(?:public\.)?(ph_[a-z_]+)\s+ADD\s+COLUMN\s+IF\s+NOT\s+EXISTS\s+([a-z_]+)\b",
            cleaned,
            flags=re.IGNORECASE,
        ):
            tname, col = m.group(1), m.group(2)
            tables.setdefault(tname, set()).add(col)

    return tables


def test_sql_schema_backup_and_restore_column_completeness() -> None:
    import ast
    import re

    real_cols = _parse_sql_defined_columns()
    assert set(real_cols.keys()) == set(db.BACKUP_TABLE_ORDER)

    # 1. Parse pages/backup.py _TABLE_COLUMNS without executing Streamlit runtime
    backup_src = (PROJECT_DIR / "pages/backup.py").read_text(encoding="utf-8")
    tree = ast.parse(backup_src)
    backup_cols: dict[str, list[str]] = {}
    for node in tree.body:
        target_name = None
        val_node = None
        if isinstance(node, ast.AnnAssign) and isinstance(node.target, ast.Name):
            target_name = node.target.id
            val_node = node.value
        elif isinstance(node, ast.Assign) and len(node.targets) == 1 and isinstance(node.targets[0], ast.Name):
            target_name = node.targets[0].id
            val_node = node.value
        if target_name == "_TABLE_COLUMNS" and val_node is not None:
            backup_cols = ast.literal_eval(val_node)
            break
    assert set(backup_cols.keys()) == set(real_cols.keys())

    # 2. Parse step9.sql ph_restore_backup INSERT INTO public.<table> (...) column lists
    step9_sql = (PROJECT_DIR / "step9.sql").read_text(encoding="utf-8")
    insert_cols: dict[str, list[str]] = {}
    for m in re.finditer(
        r"INSERT\s+INTO\s+public\.(ph_[a-z_]+)\s*\((.*?)\)\s*SELECT\b",
        step9_sql,
        flags=re.IGNORECASE | re.DOTALL,
    ):
        tname = m.group(1)
        cols = [c.strip() for c in m.group(2).split(",") if c.strip()]
        insert_cols[tname] = cols

    assert set(insert_cols.keys()) == set(real_cols.keys())

    for tname, expected_set in real_cols.items():
        assert set(db.BACKUP_TABLE_COLUMNS[tname]) == expected_set, (
            f"db.BACKUP_TABLE_COLUMNS[{tname}] mismatch: {set(db.BACKUP_TABLE_COLUMNS[tname]) ^ expected_set}"
        )
        assert set(backup_cols[tname]) == expected_set, (
            f"backup.py _TABLE_COLUMNS[{tname}] mismatch: {set(backup_cols[tname]) ^ expected_set}"
        )
        assert set(insert_cols[tname]) == expected_set, (
            f"step9.sql INSERT[{tname}] mismatch: {set(insert_cols[tname]) ^ expected_set}"
        )

    # 3. Pre-delete checks, post-insert row count verification & service_role-only grants
    assert "DELETE FROM public.ph_categories WHERE id IS NOT NULL;" in step9_sql
    assert "DELETE FROM public.ph_accounts WHERE id IS NOT NULL;" in step9_sql
    del_pos = step9_sql.index("DELETE FROM public.ph_categories WHERE id IS NOT NULL;")
    pre_del = step9_sql[:del_pos]
    for prot_cat in db.PROTECTED_REPORT_CATEGORIES:
        assert prot_cat in pre_del
    assert "account_type' = 'Cash'" in pre_del
    assert "ROW_COUNT" in step9_sql[del_pos:]
    assert "jsonb_array_length(v_transactions)" in step9_sql[del_pos:]
    assert "GRANT EXECUTE ON FUNCTION public.ph_restore_backup(jsonb, boolean) TO service_role" in step9_sql

    # 4. Danger reset file lives in docs/danger/, starts with DO $$ RAISE EXCEPTION, and is never wired into app
    danger_sql = (PROJECT_DIR / "docs/danger/reset_for_restore_test.sql").read_text(encoding="utf-8")
    assert "DO $$" in danger_sql
    assert "Remove this guard only if you are sure you are on TEST data" in danger_sql
    assert danger_sql.index("RAISE EXCEPTION") < danger_sql.index("TRUNCATE TABLE")
    for py_path in list(PROJECT_DIR.glob("*.py")) + list((PROJECT_DIR / "pages").glob("*.py")):
        assert "reset_for_restore_test" not in py_path.read_text(encoding="utf-8")


def test_restore_enable_toggle_and_single_password_check() -> None:
    fake_cats = [{"id": "c1", "name": "Business / व्यापार", "direction_type": "Both", "is_active": True}]
    fake_summary = {"total_in": Decimal("0.00"), "total_out": Decimal("0.00"), "net": Decimal("0.00")}

    # 1. Disabled by default (ENABLE_RESTORE missing or false)
    with patch("db.get_setting", side_effect=lambda k: "secret123" if k == "APP_PASSWORD" else None):
        assert db.is_restore_enabled() is False
        at_off = AppTest.from_file(str(PROJECT_DIR / "app.py"), default_timeout=15)
        at_off.session_state["auth_logged_in"] = True
        with (
            patch("db.fetch_today_summary", return_value=fake_summary),
            patch("db.fetch_categories", return_value=fake_cats),
            patch("db.fetch_people", return_value=[]),
            patch("db.fetch_accounts", return_value=_sample_accounts()),
            patch("db.fetch_recent_transactions", return_value=[]),
        ):
            at_off.run()
            assert not at_off.exception

        # Direct page load also refuses when disabled
        at_page_off = AppTest.from_file(str(PROJECT_DIR / "pages/restore.py"), default_timeout=10)
        at_page_off.session_state["auth_logged_in"] = True
        at_page_off.run()
        assert any("disabled by default" in e.value.lower() for e in at_page_off.error)

        # db.restore_backup_json refuses when disabled
        with pytest.raises(db.RestoreError, match="disabled by default"):
            db.restore_backup_json({"tables": {t: [] for t in db.BACKUP_TABLE_ORDER}})

    # 2. Enabled when ENABLE_RESTORE = "true"
    with patch(
        "db.get_setting",
        side_effect=lambda k: "true" if k == "ENABLE_RESTORE" else ("secret123" if k == "APP_PASSWORD" else None),
    ):
        assert db.is_restore_enabled() is True
        at_on = AppTest.from_file(str(PROJECT_DIR / "app.py"), default_timeout=15)
        at_on.session_state["auth_logged_in"] = True
        with (
            patch("db.fetch_today_summary", return_value=fake_summary),
            patch("db.fetch_categories", return_value=fake_cats),
            patch("db.fetch_people", return_value=[]),
            patch("db.fetch_accounts", return_value=_sample_accounts()),
            patch("db.fetch_recent_transactions", return_value=[]),
        ):
            at_on.run()
            assert not at_on.exception

    # 3. Single shared password comparison function (only ui.verify_app_password uses hmac.compare_digest)
    restore_src = (PROJECT_DIR / "pages/restore.py").read_text(encoding="utf-8")
    assert "hmac.compare_digest" not in restore_src
    assert "ui.verify_app_password(" in restore_src


def _build_rich_backup_tables() -> dict[str, list[dict]]:
    import uuid

    def u(n: int) -> str:
        return str(uuid.UUID(int=n))

    cat_names = sorted(db.SEEDED_DEFAULT_CATEGORIES, key=lambda x: x[0])
    cats = [
        {
            "id": u(100 + i),
            "name": cname,
            "direction_type": dtype,
            "is_active": True,
            "created_at": "2026-12-01T00:00:00Z",
        }
        for i, (cname, dtype) in enumerate(cat_names, start=1)
    ]
    cat_id = {c["name"]: c["id"] for c in cats}

    cash_id, bank_id, upi_id = u(201), u(202), u(203)
    accounts = [
        {
            "id": cash_id,
            "name": "Cash / नकद",
            "account_type": "Cash",
            "opening_balance": 5000.0,
            "opening_date": "2026-12-01",
            "is_active": True,
            "created_at": "2026-12-01T00:00:00Z",
        },
        {
            "id": bank_id,
            "name": "Bank / बैंक",
            "account_type": "Bank",
            "opening_balance": 10000.0,
            "opening_date": "2026-12-01",
            "is_active": True,
            "created_at": "2026-12-01T00:00:00Z",
        },
        {
            "id": upi_id,
            "name": "UPI",
            "account_type": "UPI",
            "opening_balance": 0.0,
            "opening_date": None,
            "is_active": True,
            "created_at": "2026-12-01T00:00:00Z",
        },
    ]

    p1, p2 = u(301), u(302)
    people = [
        {
            "id": p1,
            "name": "Ramesh Kumar",
            "mobile": "9876543210",
            "person_type": "Staff",
            "is_active": True,
            "created_at": "2026-12-01T00:00:00Z",
        },
        {
            "id": p2,
            "name": "Suresh Trader",
            "mobile": "9123456789",
            "person_type": "Party",
            "is_active": True,
            "created_at": "2026-12-01T00:00:00Z",
        },
    ]

    batch1 = u(401)
    batches = [
        {
            "id": batch1,
            "created_at": "2026-12-10T10:00:00Z",
            "file_name": "notebook_dec.xlsx",
            "rows_total": 1,
            "rows_imported": 1,
            "rows_skipped": 0,
            "status": "Imported",
            "undone_at": None,
        }
    ]

    tx_sale = u(501)
    tx_nikasi_1 = u(502)
    tx_nikasi_ret = u(503)
    tx_nikasi_2 = u(504)
    tx_udhaar = u(505)
    transactions = [
        {
            "id": tx_sale,
            "txn_date": "2026-12-10",
            "direction": "In",
            "amount": 3000.0,
            "category_id": cat_id["Business / व्यापार"],
            "person_id": None,
            "account_id": cash_id,
            "import_batch_id": batch1,
            "payment_mode": "Cash",
            "purpose": "Counter sale",
            "remarks": None,
            "created_at": "2026-12-10T10:05:00Z",
            "updated_at": None,
        },
        {
            "id": tx_nikasi_1,
            "txn_date": "2026-12-10",
            "direction": "Out",
            "amount": 2000.0,
            "category_id": cat_id[db.CAT_COUNTER_NIKASI],
            "person_id": p1,
            "account_id": cash_id,
            "import_batch_id": None,
            "payment_mode": "Cash",
            "purpose": "Market purchase",
            "remarks": None,
            "created_at": "2026-12-10T11:00:00Z",
            "updated_at": None,
        },
        {
            "id": tx_nikasi_ret,
            "txn_date": "2026-12-10",
            "direction": "In",
            "amount": 800.0,
            "category_id": cat_id[db.CAT_NIKASI_WAPAS],
            "person_id": p1,
            "account_id": cash_id,
            "import_batch_id": None,
            "payment_mode": "Cash",
            "purpose": "Nikasi Wapas (Market purchase)",
            "remarks": "Cash left",
            "created_at": "2026-12-10T15:00:00Z",
            "updated_at": None,
        },
        {
            "id": tx_nikasi_2,
            "txn_date": "2026-12-11",
            "direction": "Out",
            "amount": 1000.0,
            "category_id": cat_id[db.CAT_COUNTER_NIKASI],
            "person_id": p1,
            "account_id": cash_id,
            "import_batch_id": None,
            "payment_mode": "Cash",
            "purpose": "Fuel",
            "remarks": None,
            "created_at": "2026-12-11T09:00:00Z",
            "updated_at": None,
        },
        {
            "id": tx_udhaar,
            "txn_date": "2026-12-11",
            "direction": "Out",
            "amount": 1500.0,
            "category_id": cat_id[db.CAT_UDHAAR_DIYA],
            "person_id": p2,
            "account_id": upi_id,
            "import_batch_id": None,
            "payment_mode": "UPI",
            "purpose": "Short loan",
            "remarks": None,
            "created_at": "2026-12-11T12:00:00Z",
            "updated_at": None,
        },
    ]

    opening_balances = [
        {
            "id": u(601),
            "person_id": p2,
            "kind": "Lena",
            "amount": 4000.0,
            "as_of": "2026-12-01",
            "remarks": "Old bill",
            "created_at": "2026-12-01T00:00:00Z",
        }
    ]

    transfers = [
        {
            "id": u(701),
            "transfer_date": "2026-12-10",
            "from_account_id": cash_id,
            "to_account_id": bank_id,
            "amount": 500.0,
            "remarks": "Bank deposit",
            "created_at": "2026-12-10T17:00:00Z",
        }
    ]

    settlements = [
        {
            "id": u(801),
            "nikasi_txn_id": tx_nikasi_1,
            "settle_date": "2026-12-10",
            "settle_type": "Returned",
            "amount": 800.0,
            "wallet_id": cash_id,
            "return_txn_id": tx_nikasi_ret,
            "remarks": "Cash left",
            "created_at": "2026-12-10T15:00:00Z",
        },
        {
            "id": u(802),
            "nikasi_txn_id": tx_nikasi_1,
            "settle_date": "2026-12-11",
            "settle_type": "Adjusted",
            "amount": 500.0,
            "wallet_id": None,
            "return_txn_id": None,
            "remarks": "Adjusted in salary",
            "created_at": "2026-12-11T18:00:00Z",
        },
    ]

    # Note: 2026-12-10 was Closed, so inserting transactions/transfers BEFORE day_closes is critical!
    day_closes = [
        {
            "id": u(901),
            "close_date": "2026-12-10",
            "wallet_id": cash_id,
            "opening_cash": 5000.0,
            "total_in": 3800.0,
            "total_out": 2000.0,
            "transfers_in": 0.0,
            "transfers_out": 500.0,
            "expected_cash": 6300.0,
            "actual_cash": 6300.0,
            "difference": 0.0,
            "remarks": None,
            "status": "Closed",
            "closed_at": "2026-12-10T21:00:00Z",
            "reopened_at": None,
        }
    ]
    day_close_log = [
        {
            "id": u(1001),
            "close_date": "2026-12-10",
            "action": "Closed",
            "reason": None,
            "expected_cash": 6300.0,
            "actual_cash": 6300.0,
            "difference": 0.0,
            "created_at": "2026-12-10T21:00:00Z",
        }
    ]
    return {
        "ph_people": people,
        "ph_categories": cats,
        "ph_accounts": accounts,
        "ph_import_batches": batches,
        "ph_transactions": transactions,
        "ph_opening_balances": opening_balances,
        "ph_transfers": transfers,
        "ph_nikasi_settlements": settlements,
        "ph_day_closes": day_closes,
        "ph_day_close_log": day_close_log,
    }


def test_restore_validation_errors_and_legacy_backup() -> None:
    rich_tables = _build_rich_backup_tables()
    payload = db.build_json_backup_payload(rich_tables)

    # 1. Corrupted JSON
    res_bad = db.validate_backup_payload(b"{not-valid-json")
    assert res_bad["ok"] is False

    # 2. Missing column
    bad_col_payload = json.loads(json.dumps(payload, default=str))
    del bad_col_payload["tables"]["ph_transactions"][0]["amount"]
    res_col = db.validate_backup_payload(json.dumps(bad_col_payload).encode("utf-8"))
    assert res_col["ok"] is False
    assert any("missing columns" in e.lower() for e in res_col["errors"])

    # 3. Wrong foreign-key reference
    bad_ref_payload = json.loads(json.dumps(payload, default=str))
    bad_ref_payload["tables"]["ph_transactions"][0]["category_id"] = "00000000-0000-0000-0000-999999999999"
    res_ref = db.validate_backup_payload(json.dumps(bad_ref_payload).encode("utf-8"))
    assert res_ref["ok"] is False
    assert any("category_id" in e for e in res_ref["errors"])

    # 4. Missing protected category & missing Cash wallet
    bad_cat_payload = json.loads(json.dumps(payload, default=str))
    bad_cat_payload["tables"]["ph_categories"] = [
        c for c in bad_cat_payload["tables"]["ph_categories"] if c["name"] != db.CAT_COUNTER_NIKASI
    ]
    res_cat = db.validate_backup_payload(json.dumps(bad_cat_payload).encode("utf-8"))
    assert res_cat["ok"] is False

    bad_cash_payload = json.loads(json.dumps(payload, default=str))
    bad_cash_payload["tables"]["ph_accounts"] = [
        a for a in bad_cash_payload["tables"]["ph_accounts"] if a["account_type"] != "Cash"
    ]
    res_cash = db.validate_backup_payload(json.dumps(bad_cash_payload).encode("utf-8"))
    assert res_cash["ok"] is False

    # 5. Size limit refusal
    with patch("db.RESTORE_MAX_BYTES", 200):
        res_big = db.validate_backup_payload(json.dumps(payload, default=str).encode("utf-8"))
        assert res_big["ok"] is False
        assert any("size limit" in e.lower() for e in res_big["errors"])

    # 6. Older backup without manifest is accepted with a clear warning
    legacy_payload = {"exported_at_ist_date": "2026-12-12", "tables": payload["tables"]}
    res_legacy = db.validate_backup_payload(json.dumps(legacy_payload, default=str).encode("utf-8"))
    assert res_legacy["ok"] is True
    assert res_legacy["has_manifest"] is False
    assert any("without manifest" in w.lower() for w in res_legacy["warnings"])


def test_restore_full_roundtrip_and_guards() -> None:
    rich_tables = _build_rich_backup_tables()
    backup_payload = db.build_json_backup_payload(rich_tables)
    backup_bytes = json.dumps(backup_payload, indent=2, ensure_ascii=False, default=str).encode("utf-8")

    # Seeded defaults (untouched schema.sql state)
    import uuid

    seeded_cats = [
        {"id": str(uuid.uuid4()), "name": cname, "direction_type": dtype, "is_active": True, "created_at": "2026-12-18T00:00:00Z"}
        for cname, dtype in sorted(db.SEEDED_DEFAULT_CATEGORIES, key=lambda x: x[0])
    ]
    seeded_accs = [
        {"id": str(uuid.uuid4()), "name": wname, "account_type": wtype, "opening_balance": 0.0, "opening_date": None, "is_active": True, "created_at": "2026-12-18T00:00:00Z"}
        for wname, wtype in sorted(db.SEEDED_DEFAULT_WALLETS, key=lambda x: x[0])
    ]

    # Mocked target DB starts with untouched schema.sql defaults (all operational tables empty)
    mock_db: dict[str, list[dict]] = {t: [] for t in db.BACKUP_TABLE_ORDER}
    mock_db["ph_categories"] = list(seeded_cats)
    mock_db["ph_accounts"] = list(seeded_accs)

    # 1. Non-empty database refusal
    non_empty_db = {t: list(rows) for t, rows in mock_db.items()}
    non_empty_db["ph_transactions"] = [rich_tables["ph_transactions"][0]]
    ok_empty, msg_empty, _ = db.check_restore_target_empty(non_empty_db)
    assert ok_empty is False
    assert "already contains data" in msg_empty.lower()

    # 2. Fake atomic RPC simulating dependency-order inserts & Day Close trigger enforcement
    class _FakeResp:
        def __init__(self, data):
            self.data = data

    class _FakeRpcCall:
        def __init__(self, fn_name: str, params: dict):
            self.fn_name = fn_name
            self.params = params

        def execute(self):
            assert self.fn_name == "ph_restore_backup"
            assert self.params["p_enabled"] is True
            ok_tgt, err_tgt, _ = db.check_restore_target_empty(mock_db)
            if not ok_tgt:
                raise RuntimeError(err_tgt)
            src_tables = self.params["p_payload"]["tables"]
            # Simulate dependency-order insertion (day_closes MUST come after transactions/transfers/settlements)
            closed_so_far: set[str] = set()
            mock_db["ph_categories"] = []
            mock_db["ph_accounts"] = []
            for tname in db.BACKUP_TABLE_ORDER:
                rows = [dict(r) for r in src_tables[tname]]
                if tname == "ph_transactions":
                    assert all(r["txn_date"] not in closed_so_far for r in rows)
                if tname == "ph_day_closes":
                    closed_so_far.update(r["close_date"] for r in rows if r["status"] == "Closed")
                mock_db[tname] = rows
            return _FakeResp({t: len(mock_db[t]) for t in db.BACKUP_TABLE_ORDER})

    class _FakeClient:
        def rpc(self, fn_name: str, params: dict):
            return _FakeRpcCall(fn_name, params)

    def _get_setting(key: str):
        if key == "ENABLE_RESTORE":
            return "true"
        if key == "APP_PASSWORD":
            return "restore_test_pw_14"
        return None

    with (
        patch("db.get_setting", side_effect=_get_setting),
        patch("db.fetch_all_tables_for_backup", side_effect=lambda: {k: list(v) for k, v in mock_db.items()}),
        patch("db.get_supabase", return_value=_FakeClient()),
    ):
        at = AppTest.from_file(str(PROJECT_DIR / "pages/restore.py"), default_timeout=15)
        at.session_state["auth_logged_in"] = True
        at.run()
        assert not at.exception

        # Upload backup JSON -> Step 1 Validate renders PASS
        at.get("file_uploader")[0].upload("paisa_hisaab_backup.json", backup_bytes, "application/json").run()
        assert not at.exception
        assert any("Validation PASSED" in s.value for s in at.success)

        # Wrong password uses shared ui.verify_app_password & updates global lockout
        at.text_input(key="rst_confirm_word").set_value("RESTORE")
        at.text_input(key="rst_password").set_value("wrong_pw")
        at.button(key="rst_submit_btn").click().run()
        assert any("4 attempt(s) left" in e.value for e in at.error)

        # Correct password executes atomic Restore & Step 3 Verify
        at.text_input(key="rst_confirm_word").set_value("RESTORE")
        at.text_input(key="rst_password").set_value("restore_test_pw_14")
        at.button(key="rst_submit_btn").click().run()
        assert not at.exception
        assert any("Verification PASSED" in s.value for s in at.success)

        # Compare EVERY table, original UUID id, wallet balance, and Counter Nikasi status
        for tname in db.BACKUP_TABLE_ORDER:
            exp_ids = [r["id"] for r in rich_tables[tname]]
            act_ids = [r["id"] for r in mock_db[tname]]
            assert act_ids == exp_ids, f"ID mismatch after restore in {tname}"

        exp_snap = db.compute_backup_snapshot(rich_tables)
        act_snap = db.compute_backup_snapshot(mock_db)
        assert act_snap == exp_snap

        # Verify Cash wallet balance = 5000 + 3000 - 2000 + 800 - 1000 - 500 = 5300.00
        cash_bal = next(w["balance"] for w in act_snap["wallet_balances"] if w["account_type"] == "Cash")
        assert cash_bal == "5300.00"
        # Bank = 10000 + 500 = 10500.00; UPI = -1500.00
        bank_bal = next(w["balance"] for w in act_snap["wallet_balances"] if w["account_type"] == "Bank")
        upi_bal = next(w["balance"] for w in act_snap["wallet_balances"] if w["account_type"] == "UPI")
        assert bank_bal == "10500.00"
        assert upi_bal == "-1500.00"

        # Double click / second restore attempt is refused because DB is now non-empty
        assert any("already contains data" in e.value.lower() for e in at.error)
        with pytest.raises(db.RestoreError, match="already contains data"):
            db.restore_backup_json(backup_payload, raw_bytes_len=len(backup_bytes))
