# Warehouse quality findings

## Validation result

87 of 88 checks passed.
One source-data anomaly remains unresolved.
Passing expected counts does not mean the source data is clean.

## Invalid historical assignment

Source: group_E/warehouse/branch_assignments.csv
CSV line: 9
valid_from: 2025-06-03
valid_to: 2024-10-10
is_current: 0

The end date precedes the start date.

Handling:
- Preserve the supplied source values; do not guess corrected dates.
- Retain the record for traceability.
- Current-assignment queries must select current records.
- Historical interval queries must require valid_from <= valid_to.
- Verify these query rules during role-view/metric integration.
- Do not describe this anomaly as repaired.

## Legacy account balances

All 4,864 open accounts have a disagreement between balance
and balance_cents / 100.

Among open, nondeleted accounts, 4,729 of 4,729 disagree.

Handling:
- Preserve balance for diagnosis.
- Official calculations use balance_cents / 100.
- Apply the FX date and filters specified in metrics.yaml.

## Other measured checks

The profiler verified supplied raw counts, transaction duplicates,
tested primary/foreign keys, FX coverage, fiscal-calendar values,
and local Parquet counts and flag preservation.

The 48 account/member orphan rows match the supplied dev check.
They remain a quality finding; do not silently remove them.

History, deleted and reversed flags remain in the curated data.
Metric-specific exclusions must be applied and tested separately.

Evidence: artifacts/warehouse_quality_report.json