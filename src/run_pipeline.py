"""Entry point: validate raw data + API payloads, clean, and write the data quality report."""
import json
import sys
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))
from dq.pipeline import clean, detection_recall, validate, validate_payloads  # noqa: E402
from dq.rules import robust_upper_bound  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
RAW, CLEAN, REPORTS = ROOT / "data" / "raw", ROOT / "data" / "clean", ROOT / "reports"
AS_OF = pd.Timestamp("2025-12-31")


def main():
    CLEAN.mkdir(parents=True, exist_ok=True); REPORTS.mkdir(exist_ok=True)
    df = pd.read_csv(RAW / "transactions.csv", dtype=str, keep_default_na=False, na_values=[""])
    df["amount_ngn"] = pd.to_numeric(df["amount_ngn"], errors="coerce")
    df[["email", "currency", "customer_id"]] = df[["email", "currency", "customer_id"]].fillna("")
    known = set(pd.read_csv(RAW / "customers.csv")["customer_id"])
    truth = pd.read_csv(RAW / "injected_defects.csv")
    max_amt = robust_upper_bound(df["amount_ngn"])

    before, flags = validate(df, known, AS_OF, max_amt)
    recall = detection_recall(flags, df, truth)
    cleaned, quarantined = clean(df, flags)
    after, _ = validate(cleaned.reset_index(drop=True), known, AS_OF, max_amt)

    payloads = json.loads((RAW / "api_payloads.json").read_text())
    schema = json.loads((ROOT / "schemas" / "transaction_payload.schema.json").read_text())
    pv = validate_payloads(payloads, schema)

    cleaned.to_csv(CLEAN / "transactions_clean.csv", index=False)
    quarantined.to_csv(CLEAN / "transactions_quarantine.csv", index=False)
    pv[~pv["valid"]].to_csv(REPORTS / "invalid_api_payloads.csv", index=False)

    score_before = before["pass_rate_pct"].mean()
    score_after = after["pass_rate_pct"].mean()
    scorecard = before[["rule", "dimension", "severity", "failed_rows", "pass_rate_pct"]].merge(
        after[["rule", "failed_rows", "pass_rate_pct"]], on="rule", suffixes=("_before", "_after"))

    # Chart: pass rate before vs after per rule
    fig, ax = plt.subplots(figsize=(10, 5.5))
    y = range(len(scorecard))
    ax.barh([i + 0.2 for i in y], scorecard["pass_rate_pct_before"], height=0.4, label="Before", color="#C0703A")
    ax.barh([i - 0.2 for i in y], scorecard["pass_rate_pct_after"], height=0.4, label="After", color="#3B8B5A")
    ax.set_yticks(list(y)); ax.set_yticklabels(scorecard["rule"]); ax.set_xlim(90, 100.3)
    ax.set_xlabel("Pass rate % (x-axis starts at 90%)"); ax.set_title("Rule pass rates before vs after cleaning")
    ax.legend(loc="lower left"); fig.tight_layout(); fig.savefig(REPORTS / "pass_rates.png", dpi=130); plt.close(fig)

    err_types = pv.loc[~pv["valid"], "errors"].str.split(" \\| ").explode().str.replace(r"'[^']*'", "'…'", regex=True).str.replace(r"-?\d+(\.\d+)? is less", "<value> is less", regex=True)
    payload_summary = err_types.value_counts().rename_axis("error").reset_index(name="count")

    md = [
        "# Data Quality Report (auto-generated)", "",
        "| Metric | Value |", "|---|---|",
        f"| Rows in raw file | {len(df):,} |",
        f"| Rows passing to clean file | {len(cleaned):,} |",
        f"| Rows quarantined (with reason) | {len(quarantined):,} |",
        f"| Duplicates removed | {int(flags['row_not_duplicate'].sum()):,} |",
        f"| Overall quality score before | {score_before:.2f}% |",
        f"| Overall quality score after | {score_after:.2f}% |",
        f"| Outlier threshold (robust, log-MAD) | ₦{max_amt:,.0f} |",
        f"| API payloads valid against JSON Schema | {pv['valid'].sum()}/{len(pv)} |", "",
        "## Rule scorecard", "", scorecard.to_markdown(index=False), "",
        "## Detection recall against injected ground truth", "", recall.to_markdown(index=False), "",
        "## JSON payload validation errors", "", payload_summary.to_markdown(index=False), "",
        "![Pass rates](pass_rates.png)",
    ]
    (REPORTS / "data_quality_report.md").write_text("\n".join(md) + "\n")
    (REPORTS / "scorecard.json").write_text(scorecard.to_json(orient="records", indent=1))
    print("\n".join(md[:14])); print(recall.to_string(index=False)); print(payload_summary.to_string(index=False))


if __name__ == "__main__":
    main()
