# Data Quality Report (auto-generated)

| Metric | Value |
|---|---|
| Rows in raw file | 5,075 |
| Rows passing to clean file | 4,500 |
| Rows quarantined (with reason) | 500 |
| Duplicates removed | 75 |
| Overall quality score before | 98.86% |
| Overall quality score after | 99.93% |
| Outlier threshold (robust, log-MAD) | ₦2,435,989 |
| API payloads valid against JSON Schema | 327/400 |

## Rule scorecard

| rule                  | dimension    | severity   |   failed_rows_before |   pass_rate_pct_before |   failed_rows_after |   pass_rate_pct_after |
|:----------------------|:-------------|:-----------|---------------------:|-----------------------:|--------------------:|----------------------:|
| amount_not_null       | completeness | error      |                  120 |                  97.64 |                   0 |                100    |
| amount_positive       | validity     | error      |                   60 |                  98.82 |                   0 |                100    |
| amount_not_outlier    | accuracy     | warning    |                   40 |                  99.21 |                  40 |                 99.11 |
| email_format          | validity     | error      |                   80 |                  98.42 |                   0 |                100    |
| phone_format_ng       | validity     | error      |                   80 |                  98.42 |                   0 |                100    |
| date_parseable        | validity     | error      |                   52 |                  98.98 |                   0 |                100    |
| date_not_future       | accuracy     | error      |                   18 |                  99.65 |                   0 |                100    |
| status_allowed        | consistency  | error      |                   60 |                  98.82 |                   0 |                100    |
| channel_allowed       | consistency  | error      |                    0 |                 100    |                   0 |                100    |
| currency_is_ngn       | consistency  | error      |                   50 |                  99.01 |                   0 |                100    |
| customer_exists       | integrity    | error      |                   40 |                  99.21 |                   0 |                100    |
| row_not_duplicate     | uniqueness   | error      |                   75 |                  98.52 |                   0 |                100    |
| transaction_id_unique | uniqueness   | error      |                   75 |                  98.52 |                   0 |                100    |

## Detection recall against injected ground truth

| defect           |   injected |   detected |   recall_pct |
|:-----------------|-----------:|-----------:|-------------:|
| duplicate_row    |         75 |         75 |          100 |
| invalid_currency |         50 |         50 |          100 |
| invalid_date     |         70 |         70 |          100 |
| invalid_email    |         80 |         80 |          100 |
| invalid_phone    |         80 |         80 |          100 |
| invalid_status   |         60 |         60 |          100 |
| missing_amount   |        120 |        120 |          100 |
| negative_amount  |         60 |         60 |          100 |
| orphan_customer  |         40 |         40 |          100 |
| outlier_amount   |         40 |         40 |          100 |

## JSON payload validation errors

| error                                                              |   count |
|:-------------------------------------------------------------------|--------:|
| <root>: '…' is a required property                                 |      18 |
| amount/value: None is not of type '…'                              |      13 |
| amount/value: '…' is not of type '…'                               |      12 |
| metadata/channel: '…' is not one of ['…', '…', '…']                |      10 |
| amount/value: <value> is less than or equal to the minimum of 0    |       7 |
| customer/email: '…' is not a '…'                                   |       7 |
| <root>: Additional properties are not allowed ('…' was unexpected) |       6 |
| amount/currency: '…' was expected                                  |       4 |
| status: '…' is not one of ['…', '…', '…']                          |       3 |
| customer/id: '…' does not match '…'                                |       1 |

![Pass rates](pass_rates.png)
