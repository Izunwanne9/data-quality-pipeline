"""Create a dirty transactions dataset and JSON API payloads with KNOWN injected defects.

Because every defect is logged in `data/raw/injected_defects.csv`, the pipeline's
detection rate can be measured against ground truth instead of eyeballed.
"""
import json
import random
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
RAW = ROOT / "data" / "raw"
rng = np.random.default_rng(7)
random.seed(7)

N = 5000
STATUSES = ["completed", "pending", "refunded"]
CHANNELS = ["web", "mobile", "pos"]


def clean_frame() -> pd.DataFrame:
    ids = [f"TX{i:06d}" for i in range(1, N + 1)]
    dates = pd.to_datetime("2025-01-01") + pd.to_timedelta(rng.integers(0, 330, N), unit="D")
    return pd.DataFrame({
        "transaction_id": ids,
        "customer_id": [f"C{x:04d}" for x in rng.integers(1, 900, N)],
        "transaction_date": dates.strftime("%Y-%m-%d"),
        "amount_ngn": np.round(rng.gamma(2.2, 18000, N), 2),
        "currency": "NGN",
        "status": rng.choice(STATUSES, N, p=[0.85, 0.1, 0.05]),
        "channel": rng.choice(CHANNELS, N),
        "email": [f"user{x}@example.com" for x in rng.integers(1, 900, N)],
        "phone": [f"+234{rng.choice(['803','806','813','816','903','706'])}{rng.integers(1000000, 9999999)}" for _ in range(N)],
    })


def inject(df: pd.DataFrame):
    log = []
    pool = list(rng.permutation(df.index))  # each row gets at most one defect -> clean ground truth

    def pick(k):
        chosen, pool[:] = pool[:k], pool[k:]
        return chosen

    for i in pick(120):
        df.at[i, "amount_ngn"] = np.nan; log.append((df.at[i, "transaction_id"], "missing_amount"))
    for i in pick(60):
        df.at[i, "amount_ngn"] = -abs(df.at[i, "amount_ngn"]); log.append((df.at[i, "transaction_id"], "negative_amount"))
    for i in pick(40):
        df.at[i, "amount_ngn"] = float(rng.integers(5_000_000, 20_000_000)); log.append((df.at[i, "transaction_id"], "outlier_amount"))
    for i in pick(80):
        df.at[i, "email"] = random.choice(["user@@example.com", "no-at-sign.com", "user@example", ""]); log.append((df.at[i, "transaction_id"], "invalid_email"))
    for i in pick(80):
        df.at[i, "phone"] = random.choice(["0803123", "+1-555-0100", "phone", "+2348031234"]); log.append((df.at[i, "transaction_id"], "invalid_phone"))
    for i in pick(70):
        df.at[i, "transaction_date"] = random.choice(["2025/13/01", "31-02-2025", "2027-05-01", "yesterday"]); log.append((df.at[i, "transaction_id"], "invalid_date"))
    for i in pick(60):
        df.at[i, "status"] = random.choice(["Completed ", "COMPLETE", "done", "refund"]); log.append((df.at[i, "transaction_id"], "invalid_status"))
    for i in pick(50):
        df.at[i, "currency"] = random.choice(["USD", "ngn", ""]); log.append((df.at[i, "transaction_id"], "invalid_currency"))
    for i in pick(40):
        df.at[i, "customer_id"] = random.choice(["C9999", "", "X0001"]); log.append((df.at[i, "transaction_id"], "orphan_customer"))

    dupes = df.loc[pick(75)].copy()
    for tid in dupes["transaction_id"]:
        log.append((tid, "duplicate_row"))
    df = pd.concat([df, dupes], ignore_index=True).sample(frac=1, random_state=7).reset_index(drop=True)
    return df, pd.DataFrame(log, columns=["transaction_id", "defect"])


def api_payloads(df: pd.DataFrame) -> list[dict]:
    """Simulate JSON payloads from a payments API, some malformed."""
    payloads = []
    for _, r in df.head(400).iterrows():
        p = {
            "transaction_id": r["transaction_id"],
            "customer": {"id": r["customer_id"], "email": r["email"]},
            "amount": {"value": None if pd.isna(r["amount_ngn"]) else float(r["amount_ngn"]), "currency": r["currency"]},
            "status": r["status"],
            "created_at": f"{r['transaction_date']}T10:15:00Z",
            "metadata": {"channel": r["channel"]},
        }
        roll = rng.random()
        if roll < 0.04:
            del p["customer"]
        elif roll < 0.08:
            p["amount"]["value"] = str(p["amount"]["value"])  # wrong type
        elif roll < 0.11:
            p["metadata"]["channel"] = "fax"
        elif roll < 0.13:
            p["unexpected_field"] = True
        payloads.append(p)
    return payloads


def main():
    RAW.mkdir(parents=True, exist_ok=True)
    customers = pd.DataFrame({"customer_id": [f"C{x:04d}" for x in range(1, 900)]})
    df, log = inject(clean_frame())
    df.to_csv(RAW / "transactions.csv", index=False)
    customers.to_csv(RAW / "customers.csv", index=False)
    log.to_csv(RAW / "injected_defects.csv", index=False)
    (RAW / "api_payloads.json").write_text(json.dumps(api_payloads(df), indent=1))
    print(f"{len(df):,} rows written with {len(log):,} injected defects")


if __name__ == "__main__":
    main()
