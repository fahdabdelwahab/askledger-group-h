# Group H Warehouse Quality Findings

## Scope

Source: group_H/warehouse.
As-of date: 2026-11-01.

The profiler checks raw CSVs and local Parquet files.
It does not establish correctness of AWS role views or final answers.

## Results

88 of 89 checks passed. The failed validity-interval check
identified two historical branch-assignment records.

| CSV line | valid_from | valid_to | is_current |
|---|---|---|---|
| 36 | 2026-04-08 | 2023-01-25 | 0 |
| 108 | 2026-02-06 | 2025-09-23 | 0 |

The supplied records were preserved without repair.
Historical interval queries must explicitly handle invalid intervals.
The records are not current assignments.

## Group H findings

- Current member rows: 4,000.
- Soft-deleted current members: 188.
- Soft-deleted accounts: 832.
- Open, nondeleted accounts: 4,250.
- Distinct transactions belonging to deleted accounts: 11,466.
- Branches with historical name changes: 3.
- Curated transactions after exact deduplication: 119,490.

Soft-deleted rows remain in storage for traceability.
Official metrics exclude them as specified by metrics.yaml,
including transactions belonging to deleted accounts.

Use current member and branch versions where required.
Preserve historical versions rather than deleting them globally.

## Definition precedence

metrics.yaml and glossary.csv override the older data dictionary.
Group H does not contain the legacy accounts.balance column.
Use balance_cents / 100, with the required currency conversion.

## Evidence

- artifacts/warehouse_row_counts.json
- artifacts/warehouse_load_report.json
- artifacts/warehouse_schema.json
- artifacts/warehouse_quality_report.json

Previous Group E results and screenshots are historical evidence,
not Group H validation.