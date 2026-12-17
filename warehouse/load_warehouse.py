import csv
import json
from datetime import date
from decimal import Decimal
from pathlib import Path

import pyarrow as pa
import pyarrow.parquet as pq


ROOT = Path(__file__).resolve().parent.parent
DATA = ROOT / "group_H"
OUT = ROOT / "out" / "warehouse"
ARTIFACTS = ROOT / "artifacts"

INTEGER_COLUMNS = {
    "branch_id", "branch_version", "is_open", "is_current",
    "product_id", "is_loan", "is_active", "assignment_id",
    "home_branch_id", "is_deleted", "member_version", "date_key",
    "year", "month", "day_of_week", "is_weekend", "quarter",
    "fiscal_year", "fiscal_quarter", "fiscal_month_no",
    "balance_cents", "amount_cents", "principal_cents",
    "term_months", "days_past_due", "is_reversed",
}

DATE_COLUMNS = {
    "opened_date", "closed_date", "valid_from", "valid_to",
    "hired_date", "date_of_birth", "joined_date", "start_date",
    "date", "rate_date", "txn_date",
}

DECIMAL_COLUMNS = {"balance", "rate", "interest_rate_pct"}


def column_type(name):
    if name in INTEGER_COLUMNS:
        return pa.int64()
    if name in DATE_COLUMNS:
        return pa.date32()
    if name in DECIMAL_COLUMNS:
        return pa.decimal128(20, 8)
    return pa.string()


def convert(name, value):
    if value == "":
        return None
    if name in INTEGER_COLUMNS:
        return int(value)
    if name in DATE_COLUMNS:
        return date.fromisoformat(value)
    if name in DECIMAL_COLUMNS:
        return Decimal(value)
    return value


def main():
    checks = json.loads((DATA / "dev_checks.json").read_text())

    report = {
        "tables": {},
        "policy": (
            "Remove exact transaction duplicates. Preserve historical, "
            "deleted and reversed rows and their flags for explicit "
            "view/metric filters. Preserve minor currency units and "
            "the legacy balance for diagnosis."
        ),
    }
    schemas = {}

    OUT.mkdir(parents=True, exist_ok=True)
    ARTIFACTS.mkdir(parents=True, exist_ok=True)

    for name, expected in checks["rows"].items():
        source = DATA / "warehouse" / f"{name}.csv"

        with source.open(newline="", encoding="utf-8-sig") as file:
            reader = csv.DictReader(file)
            headers = reader.fieldnames
            rows = list(reader)

        if len(rows) != expected:
            raise ValueError(
                f"{name}: expected {expected}, found {len(rows)}"
            )

        raw_count = len(rows)

        # Remove identical transactions, not different historical versions.
        if name == "transactions":
            seen = set()
            unique = []

            for row in rows:
                key = tuple(row[h] for h in headers)
                if key not in seen:
                    seen.add(key)
                    unique.append(row)

            rows = unique

            if len({r["txn_id"] for r in rows}) != len(rows):
                raise ValueError(
                    "Conflicting transaction IDs need investigation"
                )

        schema = pa.schema([
            (h, column_type(h)) for h in headers
        ])

        records = [
            {h: convert(h, row[h]) for h in headers}
            for row in rows
        ]

        table = pa.Table.from_pylist(records, schema=schema)

        target = OUT / name / "data.parquet"
        target.parent.mkdir(parents=True, exist_ok=True)
        pq.write_table(table, target, compression="snappy")

        # Read the file back to verify values and types survived.
        restored = pq.read_table(target)

        if not table.equals(restored):
            raise ValueError(
                f"{name}: Parquet round-trip check failed"
            )

        report["tables"][name] = {
            "raw_rows": raw_count,
            "parquet_rows": table.num_rows,
            "duplicates_removed": raw_count - table.num_rows,
            "round_trip": "PASS",
        }

        schemas[name] = [
            {"name": field.name, "arrow_type": str(field.type)}
            for field in schema
        ]

        print(
            f"{name:<22} raw={raw_count:>6} "
            f"parquet={table.num_rows:>6} PASS"
        )

    for filename, content in [
        ("warehouse_load_report.json", report),
        ("warehouse_schema.json", schemas),
    ]:
        (ARTIFACTS / filename).write_text(
            json.dumps(content, indent=2) + "\n"
        )

    print(f"\nParquet files: {OUT}")
    print("Local preparation complete. No files uploaded to AWS yet.")


if __name__ == "__main__":
    main()
    
