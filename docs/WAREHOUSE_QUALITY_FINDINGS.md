# Group H Warehouse Quality Findings

## Scope

The warehouse profiler checks the raw CSV files in `group_H/warehouse/` and the local Parquet files in `out/warehouse/`. The reporting date is November 1, 2026. AWS role views and assistant answers are evaluated separately.

## Results

**88 of 89 checks passed.** The validity interval check found two historical records in `branch_assignments.csv` where the end date precedes the start date.

| CSV line | valid_from | valid_to | is_current |
|---:|---|---|---:|
| 36 | 2026-04-08 | 2023-01-25 | 0 |
| 108 | 2026-02-06 | 2025-09-23 | 0 |

Neither record represents a current assignment. We preserved both records because the intended dates are unknown. Historical assignment queries should exclude these invalid intervals from date matching and flag them for review.

## Transaction deduplication

| Measure | Rows |
|---|---:|
| Original transactions | 119,788 |
| Exact duplicate rows removed | 298 |
| Final curated transactions | 119,490 |

We removed exact duplicates and retained the reversal flags so each metric can apply its own eligibility rules.

## Soft deletes and branch history

| Finding | Count |
|---|---:|
| Current member rows | 4,000 |
| Current member rows marked as deleted | 188 |
| Accounts marked as deleted | 832 |
| Open, nondeleted accounts | 4,250 |
| Distinct transactions linked to deleted accounts | 11,466 |
| Branches with historical name changes | 3 |

We retained soft-deleted rows and historical versions for traceability. A current member record can still be marked as deleted. When a metric requires current, nondeleted members, apply both `is_current = 1` and `is_deleted = 0`.

For transaction metrics that exclude deleted accounts, check the account’s deletion flag before aggregating transactions. Use the current branch version when a metric calls for the current branch name.

## Business definitions

When definitions conflict, follow [metrics.yaml](../group_H/catalog/metrics.yaml) and [glossary.csv](../group_H/catalog/glossary.csv) over the older data dictionary.

Group H has no `accounts.balance` column. Calculate balances using `balance_cents / 100.0` and apply the exchange rate for the date specified by the metric.

## Evidence

- [Source row counts](../artifacts/warehouse_row_counts.json)
- [Warehouse load report](../artifacts/warehouse_load_report.json)
- [Warehouse schema](../artifacts/warehouse_schema.json)
- [Warehouse quality report](../artifacts/warehouse_quality_report.json)
