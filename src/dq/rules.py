"""Row-level data quality rules. Each rule returns a boolean Series: True = row FAILS the rule."""
from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Callable

import pandas as pd

EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[A-Za-z]{2,}$")
NG_PHONE_RE = re.compile(r"^\+234[789][01]\d{8}$")
VALID_STATUS = {"completed", "pending", "refunded"}
VALID_CHANNEL = {"web", "mobile", "pos"}


@dataclass(frozen=True)
class Rule:
    name: str
    dimension: str  # completeness | validity | uniqueness | consistency | integrity | accuracy
    column: str
    check: Callable[[pd.DataFrame, dict], pd.Series]
    severity: str = "error"


def _parsed_dates(df: pd.DataFrame) -> pd.Series:
    return pd.to_datetime(df["transaction_date"], format="%Y-%m-%d", errors="coerce")


def build_rules(max_reasonable_amount: float) -> list[Rule]:
    return [
        Rule("amount_not_null", "completeness", "amount_ngn", lambda d, c: d["amount_ngn"].isna()),
        Rule("amount_positive", "validity", "amount_ngn", lambda d, c: d["amount_ngn"].notna() & (d["amount_ngn"] <= 0)),
        Rule("amount_not_outlier", "accuracy", "amount_ngn",
             lambda d, c: d["amount_ngn"] > max_reasonable_amount, severity="warning"),
        Rule("email_format", "validity", "email",
             lambda d, c: ~d["email"].fillna("").astype(str).str.match(EMAIL_RE)),
        Rule("phone_format_ng", "validity", "phone",
             lambda d, c: ~d["phone"].fillna("").astype(str).str.match(NG_PHONE_RE)),
        Rule("date_parseable", "validity", "transaction_date", lambda d, c: _parsed_dates(d).isna()),
        Rule("date_not_future", "accuracy", "transaction_date",
             lambda d, c: _parsed_dates(d) > c["as_of"]),
        Rule("status_allowed", "consistency", "status", lambda d, c: ~d["status"].isin(VALID_STATUS)),
        Rule("channel_allowed", "consistency", "channel", lambda d, c: ~d["channel"].isin(VALID_CHANNEL)),
        Rule("currency_is_ngn", "consistency", "currency", lambda d, c: d["currency"].fillna("") != "NGN"),
        Rule("customer_exists", "integrity", "customer_id",
             lambda d, c: ~d["customer_id"].isin(c["known_customers"])),
        Rule("row_not_duplicate", "uniqueness", "*", lambda d, c: d.duplicated(keep="first")),
        Rule("transaction_id_unique", "uniqueness", "transaction_id",
             lambda d, c: d["transaction_id"].duplicated(keep="first")),
    ]


def robust_upper_bound(s: pd.Series, k: float = 6.0) -> float:
    """Median + k * MAD on the log scale. Robust to the outliers we are trying to catch."""
    import numpy as np
    x = np.log(s[s > 0].dropna())
    med = x.median()
    mad = (x - med).abs().median() * 1.4826
    return float(np.exp(med + k * mad))
