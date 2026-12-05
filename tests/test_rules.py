import sys
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from dq.pipeline import clean, validate, validate_payloads  # noqa: E402

AS_OF = pd.Timestamp("2025-12-31")
KNOWN = {"C0001", "C0002"}


def frame(**overrides):
    row = {
        "transaction_id": "TX000001", "customer_id": "C0001", "transaction_date": "2025-03-01",
        "amount_ngn": 25000.0, "currency": "NGN", "status": "completed", "channel": "web",
        "email": "a@example.com", "phone": "+2348031234567",
    }
    row.update(overrides)
    return pd.DataFrame([row])


def failed(df):
    _, flags = validate(df, KNOWN, AS_OF, max_amount=1_000_000)
    return {c for c in flags.columns if flags[c].iloc[0]}


def test_clean_row_passes_everything():
    assert failed(frame()) == set()


def test_each_rule_catches_its_defect():
    assert "amount_not_null" in failed(frame(amount_ngn=float("nan")))
    assert "amount_positive" in failed(frame(amount_ngn=-5.0))
    assert "amount_not_outlier" in failed(frame(amount_ngn=9_000_000.0))
    assert "email_format" in failed(frame(email="user@@example.com"))
    assert "phone_format_ng" in failed(frame(phone="0803123"))
    assert "date_parseable" in failed(frame(transaction_date="31-02-2025"))
    assert "date_not_future" in failed(frame(transaction_date="2027-01-01"))
    assert "status_allowed" in failed(frame(status="done"))
    assert "currency_is_ngn" in failed(frame(currency="USD"))
    assert "customer_exists" in failed(frame(customer_id="C9999"))


def test_duplicates_flagged_once():
    df = pd.concat([frame(), frame()], ignore_index=True)
    _, flags = validate(df, KNOWN, AS_OF, 1_000_000)
    assert flags["row_not_duplicate"].tolist() == [False, True]


def test_clean_fixes_status_and_quarantines_bad_rows():
    df = pd.concat([frame(status="Completed "), frame(transaction_id="TX000002", email="bad")], ignore_index=True)
    _, flags = validate(df, KNOWN, AS_OF, 1_000_000)
    ok, quarantined = clean(df, flags)
    assert ok["status"].tolist() == ["completed"]
    assert quarantined["quarantine_reason"].iloc[0] == "email_format"


def test_payload_schema():
    import json
    schema = json.loads((Path(__file__).resolve().parents[1] / "schemas" / "transaction_payload.schema.json").read_text())
    good = {"transaction_id": "TX000001", "customer": {"id": "C0001", "email": "a@example.com"},
            "amount": {"value": 100.0, "currency": "NGN"}, "status": "completed",
            "created_at": "2025-03-01T10:15:00Z", "metadata": {"channel": "web"}}
    bad = {**good, "amount": {"value": "100", "currency": "NGN"}}
    res = validate_payloads([good, bad], schema)
    assert res["valid"].tolist() == [True, False]
