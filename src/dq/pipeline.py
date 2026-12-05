"""Run validation → produce scorecard → clean/quarantine → re-validate."""
from __future__ import annotations

import json
from pathlib import Path

import pandas as pd
from jsonschema import Draft202012Validator, FormatChecker

from .rules import EMAIL_RE, NG_PHONE_RE, build_rules, robust_upper_bound


def validate(df: pd.DataFrame, known_customers: set[str], as_of: pd.Timestamp, max_amount: float):
    ctx = {"known_customers": known_customers, "as_of": as_of}
    results, flags = [], pd.DataFrame(index=df.index)
    for rule in build_rules(max_amount):
        failed = rule.check(df, ctx).fillna(False).astype(bool)
        flags[rule.name] = failed
        results.append({
            "rule": rule.name, "dimension": rule.dimension, "column": rule.column,
            "severity": rule.severity, "failed_rows": int(failed.sum()),
            "pass_rate_pct": round(100 * (1 - failed.mean()), 2),
        })
    return pd.DataFrame(results), flags


def clean(df: pd.DataFrame, flags: pd.DataFrame):
    """Fix what can be fixed safely; quarantine the rest (never silently drop)."""
    out = df.copy()
    status_map = {"completed ": "completed", "complete": "completed", "done": "completed", "refund": "refunded"}
    out["status"] = out["status"].astype(str).str.strip().str.lower().replace(status_map)
    out["currency"] = out["currency"].fillna("").str.upper().replace({"": "NGN"})
    out["email"] = out["email"].fillna("").str.strip().str.lower()

    fixable = ["status_allowed"]
    quarantine_rules = [c for c in flags.columns if c not in fixable and c != "amount_not_outlier"]
    out = out[~flags["row_not_duplicate"]]
    bad = flags.loc[out.index, [r for r in quarantine_rules if r != "row_not_duplicate"]].any(axis=1)
    bad |= ~out["status"].isin({"completed", "pending", "refunded"})
    bad |= out["currency"] != "NGN"
    reasons = flags.loc[out.index, quarantine_rules].apply(lambda r: ";".join(r.index[r]), axis=1)
    quarantined = out[bad].assign(quarantine_reason=reasons[bad])
    return out[~bad], quarantined


def validate_payloads(payloads: list[dict], schema: dict) -> pd.DataFrame:
    v = Draft202012Validator(schema, format_checker=FormatChecker())
    rows = []
    for p in payloads:
        errs = sorted(v.iter_errors(p), key=lambda e: e.path)
        rows.append({
            "transaction_id": p.get("transaction_id"),
            "valid": not errs,
            "errors": " | ".join(f"{'/'.join(map(str, e.path)) or '<root>'}: {e.message}" for e in errs),
        })
    return pd.DataFrame(rows)


def detection_recall(flags: pd.DataFrame, df: pd.DataFrame, truth: pd.DataFrame) -> pd.DataFrame:
    rule_for = {
        "missing_amount": "amount_not_null", "negative_amount": "amount_positive",
        "outlier_amount": "amount_not_outlier", "invalid_email": "email_format",
        "invalid_phone": "phone_format_ng", "invalid_date": ["date_parseable", "date_not_future"],
        "invalid_status": "status_allowed", "invalid_currency": "currency_is_ngn",
        "orphan_customer": "customer_exists", "duplicate_row": "row_not_duplicate",
    }
    rows = []
    for defect, group in truth.groupby("defect"):
        rules = rule_for[defect] if isinstance(rule_for[defect], list) else [rule_for[defect]]
        hit = flags[rules].any(axis=1)
        caught_ids = set(df.loc[hit, "transaction_id"])
        n = group["transaction_id"].nunique()
        caught = len(set(group["transaction_id"]) & caught_ids)
        rows.append({"defect": defect, "injected": n, "detected": caught, "recall_pct": round(100 * caught / n, 1)})
    return pd.DataFrame(rows).sort_values("defect")
