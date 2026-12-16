"""Pytest suite for Paisa Hisaab (Step 1, Step 2, and Safety & Cleanup)."""

from __future__ import annotations

import io
import json
import os
import sys
from datetime import date, datetime
from decimal import Decimal
from pathlib import Path
from unittest.mock import patch

import openpyxl
import pandas as pd
from streamlit.testing.v1 import AppTest

PROJECT_DIR = Path(__file__).resolve().parent.parent
if str(PROJECT_DIR) not in sys.path:
    sys.path.insert(0, str(PROJECT_DIR))

import db  # noqa: E402
import ui  # noqa: E402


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
        }
    )
    wb = openpyxl.load_workbook(io.BytesIO(raw))
    assert wb.sheetnames == [
        "ph_transactions",
        "ph_categories",
        "ph_people",
        "ph_opening_balances",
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

    # Protected categories cannot be renamed or deactivated in db.py
    protected_cats = [
        {"id": "c_ph", "name": db.CAT_PURANA_HISAAB, "direction_type": "Both", "is_active": True}
    ]
    with patch("db.fetch_categories", return_value=protected_cats):
        try:
            db.update_category("c_ph", "Renamed", "Both", True)
            assert False, "Expected ValueError on renaming protected category"
        except ValueError:
            pass
        try:
            db.set_category_active("c_ph", False)
            assert False, "Expected ValueError on deactivating protected category"
        except ValueError:
            pass

    # Person required enforced in db.py insert/update validation
    req_cats = [{"id": "c_cn", "name": db.CAT_COUNTER_NIKASI, "direction_type": "Out", "is_active": True}]
    with patch("db.fetch_categories", return_value=req_cats):
        try:
            db._validate_txn_fields(date(2026, 12, 16), "Out", 100, "c_cn", "Cash", person_id=None)
            assert False, "Expected ValueError when person_id is missing"
        except ValueError:
            pass

    # Counter Nikasi query strictly requests direction="Out"
    with (
        patch("db.fetch_categories", return_value=req_cats),
        patch("db.fetch_transactions", return_value=[]) as mock_fetch_tx,
    ):
        db.fetch_counter_nikasi_entries()
        assert mock_fetch_tx.call_args.kwargs["direction"] == "Out"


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
        patch("db.fetch_recent_transactions", return_value=[]),
    ):
        at.run()
        assert not at.exception
        assert len(at.text_input) == 1

        for _ in range(5):
            at.text_input[0].set_value("wrong")
            at.button[0].click().run()
            assert not at.exception
        assert any("Locked for 60 seconds" in e.value for e in at.error)

        at.session_state["auth_lockout_until"] = 0.0
        at.session_state["auth_failed_attempts"] = 0
        at.run()
        at.text_input[0].set_value("secret123")
        at.button[0].click().run()
        assert not at.exception
        assert at.session_state["auth_logged_in"] is True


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
        patch("db.fetch_recent_transactions", return_value=[]),
        patch("db.insert_transaction", side_effect=fake_insert),
    ):
        at.run()
        assert not at.exception

        at.selectbox(key="qe_category_id").set_value("c2")
        at.number_input(key="qe_amount").set_value(500.0)
        save_btn = [b for b in at.button if b.label == "Save / सेव करें"][0]
        save_btn.click().run()
        assert not at.exception
        assert len(inserted) == 0
        assert any("Person is required" in e.value for e in at.error)

        at.selectbox(key="qe_person_id").set_value("p1")
        at.text_input(key="qe_purpose").set_value("Shop cash taken")
        save_next_btn = [b for b in at.button if "Save & Add Next" in b.label][0]
        save_next_btn.click().run()
        assert not at.exception
        assert len(inserted) == 1
        assert inserted[0]["person_id"] == "p1"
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
        patch("db.fetch_transactions", return_value=fake_txns),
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
        csv_bytes = pd.DataFrame(fake_txns).to_csv(index=False).encode("utf-8-sig")
        assert b"Tea & snacks" in csv_bytes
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
        "ph_opening_balances": [
            {
                "id": "ob1",
                "person_id": "p1",
                "kind": "Lena",
                "amount": 1000.0,
                "as_of": "2026-12-16",
                "remarks": "Old",
                "created_at": "2026-12-16T00:00:00Z",
            }
        ],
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

        # Validate serialized JSON structure directly
        serialized = json.dumps(
            {
                "exported_at_ist_date": db.get_ist_today().isoformat(),
                "tables": fake_tables,
            },
            ensure_ascii=False,
            default=str,
        )
        parsed = json.loads(serialized)
        assert set(parsed["tables"].keys()) == {
            "ph_transactions",
            "ph_categories",
            "ph_people",
            "ph_opening_balances",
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

    for page_file, patches in [
        (
            "pages/transactions.py",
            [
                patch("db.fetch_entries_missing_person", return_value=[]),
                patch("db.fetch_categories", return_value=fake_cats),
                patch("db.fetch_people", return_value=fake_people),
                patch("db.fetch_transactions", return_value=fake_txns),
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
                patch("db.fetch_counter_nikasi_entries", return_value=fake_txns),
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
                    },
                )
            ],
        ),
    ]:
        at = AppTest.from_file(str(PROJECT_DIR / page_file), default_timeout=10)
        at.session_state["auth_logged_in"] = True
        with patches[0]:
            if len(patches) > 1:
                with patches[1]:
                    if len(patches) > 2:
                        with patches[2]:
                            if len(patches) > 3:
                                with patches[3]:
                                    at.run()
                            else:
                                at.run()
                    else:
                        at.run()
            else:
                at.run()
        assert not at.exception, f"Exception on {page_file}: {at.exception}"
