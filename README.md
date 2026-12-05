# Data Quality & Validation Pipeline

A rule-based data quality framework for a payments dataset. It profiles raw transactions against 13 rules across six quality dimensions, validates JSON API payloads against a JSON Schema, then cleans what can be fixed safely and **quarantines** the rest with a recorded reason, so nothing is silently dropped. Finally it re-scores the output.

Every defect in the test dataset is logged in `data/raw/injected_defects.csv`, so the pipeline's detection rate is measured against ground truth instead of assumed.

## What it checks
| Dimension | Rules |
|---|---|
| Completeness | amount present |
| Validity | amount > 0, email format, Nigerian phone format (`+234…`), date parseable |
| Accuracy | statistical outlier (robust log-MAD threshold), no future dates |
| Consistency | status, channel and currency in allowed sets |
| Integrity | customer_id exists in the customer master table |
| Uniqueness | no duplicate rows or transaction IDs |

API payloads are validated against [`schemas/transaction_payload.schema.json`](schemas/transaction_payload.schema.json) (JSON Schema 2020-12): required fields, types, enums, formats and no unexpected properties.

## Results
| Metric | Value |
|---|---|
| Raw rows | 5,075 |
| Clean rows | 4,500 |
| Quarantined (with reason) | 500 |
| Duplicates removed | 75 |
| Quality score before → after | 98.86% → 99.93% |
| Defects detected / injected | 675 / 675 (100% recall) |
| API payloads valid | 327 / 400 |

The remaining 0.07% after cleaning is the 40 high-value outliers. These are intentionally **flagged for review rather than removed**, because a large amount can still be a genuine transaction.

The most common payload failures were missing required objects, `null` or string amounts where a number was expected, and channel values outside the allowed enum. Full breakdown: [`reports/data_quality_report.md`](reports/data_quality_report.md).

![Pass rates](reports/pass_rates.png)

> The 100% recall reflects rules written for the defect types that were injected. On real data, the same approach starts with profiling to discover which defect types exist.

## Project structure
```
data-quality-pipeline/
├── schemas/transaction_payload.schema.json
├── src/
│   ├── make_dirty_data.py   # dataset + API payloads with logged defects
│   ├── run_pipeline.py      # validate → clean/quarantine → re-validate → report
│   └── dq/
│       ├── rules.py         # declarative rule definitions
│       └── pipeline.py      # validation, cleaning, schema checks, recall scoring
├── tests/test_rules.py      # pytest unit tests for every rule
├── data/{raw,clean}/        # inputs, clean output and quarantine file
└── reports/                 # markdown report, scorecard.json, chart, invalid payloads
```

## How to run
```bash
pip install -r requirements.txt
python src/make_dirty_data.py
python src/run_pipeline.py
pytest -q
```

## Skills demonstrated
Data validation and cleansing · JSON Schema and API payload verification · regex-based format checks · robust outlier detection · referential integrity checks · test-driven QA with pytest · quality scorecards and reporting

---
**Hero Izunwanne**, Data Analyst & BI Specialist · [LinkedIn](https://linkedin.com/in/hero-izunwanne-97a496332)
