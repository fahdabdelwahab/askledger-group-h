"""Profile warehouse quality without modifying the source data."""

import csv
import json
from collections import Counter
from datetime import date
from decimal import Decimal
from pathlib import Path

import yaml


ROOT = Path(__file__).resolve().parent.parent
SOURCE = ROOT / "group_H"

expected = json.loads(
    (SOURCE / "dev_checks.json").read_text()
)

metrics = yaml.safe_load(
    (SOURCE / "catalog/metrics.yaml").read_text()
)

as_of = str(expected["as_of"])
checks = []


def read_table(name):
    path = SOURCE / "warehouse" / f"{name}.csv"

    with path.open(newline="", encoding="utf-8-sig") as file:
        return list(csv.DictReader(file))


tables = {
    name: read_table(name)
    for name in expected["rows"]
}


def check(name, actual, wanted):
    passed = actual == wanted

    checks.append({
        "check": name,
        "expected": wanted,
        "actual": actual,
        "passed": passed,
    })

    print(f"{name:<55} {'PASS' if passed else 'FAIL'}")


def distribution(table, column):
    return dict(sorted(
        Counter(row[column] for row in tables[table]).items()
    ))


# 1. Raw counts and supplied development checks.
for name, count in expected["rows"].items():
    check(f"Raw rows: {name}", len(tables[name]), count)

check(
    "Metric/check as-of agreement",
    str(metrics["as_of"]),
    as_of,
)

members = tables["members"]
accounts = tables["accounts"]
transactions = tables["transactions"]

versions = Counter(row["member_key"] for row in members)
current_members = [
    row for row in members if row["is_current"] == "1"
]

check(
    "Distinct member keys",
    len(versions),
    expected["members"]["distinct_member_keys"],
)

check(
    "Current member rows",
    len(current_members),
    expected["members"]["current_rows"],
)

check(
    "Current deleted members",
    sum(row["is_deleted"] == "1" for row in current_members),
    expected["members"]["current_and_deleted"],
)

check(
    "Member keys with two versions",
    sum(count == 2 for count in versions.values()),
    expected["members"]["keys_with_two_versions"],
)

check(
    "Repeated current member keys",
    len(current_members)
    - len({row["member_key"] for row in current_members}),
    0,
)

check(
    "Deleted accounts",
    sum(row["is_deleted"] == "1" for row in accounts),
    expected["accounts"]["is_deleted_1"],
)

for table, column, label in [
    ("accounts", "status", "by_status"),
    ("accounts", "currency", "by_currency"),
    ("transactions", "currency", "by_currency"),
    ("loans", "status", "by_status"),
]:
    check(
        f"Distribution: {table}.{column}",
        distribution(table, column),
        expected[table][label],
    )


# 2. Exact duplicates and conflicting transaction records.
unique_transactions = {}
conflicts = set()

for row in transactions:
    key = row["txn_id"]

    if (
        key in unique_transactions
        and unique_transactions[key] != row
    ):
        conflicts.add(key)

    unique_transactions.setdefault(key, row)

check(
    "Distinct transaction IDs",
    len(unique_transactions),
    expected["transactions"]["distinct_txn_id"],
)

check(
    "Repeated transaction IDs",
    len(transactions) - len(unique_transactions),
    expected["transactions"]["repeated_rows"],
)

check(
    "Conflicting records with the same transaction ID",
    len(conflicts),
    0,
)

exact_repeats = (
    len(transactions)
    - len({tuple(row.items()) for row in transactions})
)

check(
    "Exact duplicate transaction rows",
    exact_repeats,
    expected["transactions"]["repeated_rows"],
)

check(
    "Raw reversed transaction rows",
    sum(row["is_reversed"] == "1" for row in transactions),
    expected["transactions"]["reversed"],
)

for label, operation, expected_key in [
    ("First transaction date", min, "min_date"),
    ("Last transaction date", max, "max_date"),
]:
    check(
        label,
        operation(row["txn_date"] for row in transactions),
        expected["transactions"][expected_key],
    )

current_branches = [
    row for row in tables["branches"]
    if row["is_current"] == "1"
]

check(
    "Current branch rows",
    len(current_branches),
    expected["branches"]["current_rows"],
)

check(
    "Repeated current branch keys",
    len(current_branches)
    - len({row["branch_id"] for row in current_branches}),
    0,
)


# 3. Primary keys: include version numbers for history tables.
primary_keys = {
    "branches": ("branch_id", "branch_version"),
    "members": ("member_key", "member_version"),
    "products": ("product_id",),
    "staff": ("staff_id",),
    "branch_assignments": ("assignment_id",),
    "accounts": ("account_id",),
    "loans": ("loan_id",),
    "dim_date": ("date_key",),
    "fx_rates": ("rate_date", "from_currency", "to_currency"),
}

for table, columns in primary_keys.items():
    keys = [
        tuple(row[column] for column in columns)
        for row in tables[table]
    ]

    check(
        f"Missing key fields: {table}",
        sum(any(not value for value in key) for key in keys),
        0,
    )

    check(
        f"Duplicate primary/version keys: {table}",
        len(keys) - len(set(keys)),
        0,
    )


# 4. Foreign keys.
# The supplied account/member orphan count is a known finding.
relationships = [
    ("accounts", "member_key", "members", "member_key"),
    ("accounts", "branch_id", "branches", "branch_id"),
    ("accounts", "product_id", "products", "product_id"),
    ("transactions", "account_id", "accounts", "account_id"),
    ("loans", "member_key", "members", "member_key"),
    ("loans", "branch_id", "branches", "branch_id"),
    ("loans", "product_id", "products", "product_id"),
    ("members", "home_branch_id", "branches", "branch_id"),
    ("branch_assignments", "staff_id", "staff", "staff_id"),
    ("branch_assignments", "branch_id", "branches", "branch_id"),
]

for child, column, parent, parent_column in relationships:
    parent_keys = {
        row[parent_column] for row in tables[parent]
    }

    orphan_rows = sum(
        row[column] not in parent_keys
        for row in tables[child]
    )

    wanted = (
        expected["accounts"]["member_key_not_in_members"]
        if (child, column) == ("accounts", "member_key")
        else 0
    )

    check(
        f"Orphan rows: {child}.{column}",
        orphan_rows,
        wanted,
    )


# 5. History intervals and monetary units.
for table in ("members", "branches", "branch_assignments"):
    invalid = sum(
        date.fromisoformat(row["valid_from"])
        > date.fromisoformat(row["valid_to"])
        for row in tables[table]
    )

    check(f"Reversed validity intervals: {table}", invalid, 0)

for table, column in [
    ("accounts", "balance_cents"),
    ("transactions", "amount_cents"),
    ("loans", "principal_cents"),
]:
    invalid = 0

    for row in tables[table]:
        try:
            int(row[column])
        except (ValueError, TypeError):
            invalid += 1

    check(f"Integer minor units: {table}.{column}", invalid, 0)


# 6. FX coverage: transaction-date flows and as-of stocks.
rates = {
    (
        row["rate_date"],
        row["from_currency"],
        row["to_currency"],
    ): Decimal(row["rate"])
    for row in tables["fx_rates"]
}

check(
    "Nonpositive FX rates",
    sum(rate <= 0 for rate in rates.values()),
    0,
)

reporting_currency = metrics["reporting_currency"]

required_rates = {
    (row["txn_date"], row["currency"], reporting_currency)
    for row in transactions
    if row["currency"] != reporting_currency
}

required_rates.update(
    (as_of, row["currency"], reporting_currency)
    for table in ("accounts", "loans")
    for row in tables[table]
    if row["currency"] != reporting_currency
)

check(
    "Missing transaction-date/as-of FX rates",
    len(required_rates - rates.keys()),
    0,
)


# 7. Fiscal calendar checks.
start_month, start_day = map(
    int, metrics["fiscal_year_starts"].split("-")
)

if start_day != 1:
    raise SystemExit(
        "This fiscal check supports month-start fiscal years only."
    )

calendar = {
    row["date"]: row for row in tables["dim_date"]
}

fiscal_errors = 0

for row in tables["dim_date"]:
    day = date.fromisoformat(row["date"])
    fiscal_month = (day.month - start_month) % 12 + 1

    fiscal_year = day.year + int(
        start_month != 1 and day.month >= start_month
    )

    fiscal_errors += (
        int(row["fiscal_year"]) != fiscal_year
        or int(row["fiscal_quarter"])
        != (fiscal_month - 1) // 3 + 1
        or int(row["fiscal_month_no"]) != fiscal_month
    )

check("Fiscal calendar mismatches: all date rows", fiscal_errors, 0)

for key, wanted in expected["dim_date"].items():
    column, sample_date = key.split("_of_")

    check(
        f"Fiscal sample: {key}",
        int(calendar[sample_date][column]),
        wanted,
    )

check(
    "Transactions outside the date dimension",
    sum(row["txn_date"] not in calendar for row in transactions),
    0,
)

# 8. Group H: soft deletes and renamed branches.
members = tables["members"]
branches = tables["branches"]

current_members = [
    row for row in members if row["is_current"] == "1"
]

deleted_current_members = [
    row for row in current_members if row["is_deleted"] == "1"
]

eligible_members = [
    row for row in current_members
    if row["is_deleted"] == "0"
    and row["member_status"] != "closed"
]

deleted_accounts = [
    row for row in accounts if row["is_deleted"] == "1"
]

deleted_account_ids = {
    row["account_id"] for row in deleted_accounts
}

open_accounts = [
    row for row in accounts if row["status"] == "open"
]

eligible_open_accounts = [
    row for row in open_accounts if row["is_deleted"] == "0"
]

transactions_of_deleted_accounts = [
    row for row in unique_transactions.values()
    if row["account_id"] in deleted_account_ids
]

branch_names = {}
for row in branches:
    branch_names.setdefault(row["branch_id"], set()).add(
        row["branch_name"]
    )

renamed_branches = sum(
    len(names) > 1 for names in branch_names.values()
)

check(
    "Group H branches with historical name changes",
    renamed_branches,
    3,
)

soft_deletes = {
    "current_members": len(current_members),
    "deleted_current_members": len(deleted_current_members),
    "eligible_current_nonclosed_members": len(eligible_members),
    "deleted_accounts": len(deleted_accounts),
    "all_open_accounts": len(open_accounts),
    "open_nondeleted_accounts": len(eligible_open_accounts),
    "distinct_transactions_of_deleted_accounts": len(
        transactions_of_deleted_accounts
    ),
    "action": (
        "Preserve source rows and flags. Official metrics exclude "
        "soft-deleted members/accounts as specified by metrics.yaml, "
        "including transactions belonging to deleted accounts. "
        "Apply each metric's remaining eligibility rules."
    ),
}

branch_history = {
    "rows": len(branches),
    "current_rows": sum(
        row["is_current"] == "1" for row in branches
    ),
    "branches_with_name_changes": renamed_branches,
    "action": (
        "Preserve branch history. Use current branch versions "
        "for metrics requiring current branch names."
    ),
}


# 9. Check local Parquet row counts and preserved flags.
curated = []

try:
    import pyarrow.parquet as pq

    for name, raw in tables.items():
        path = ROOT / "out/warehouse" / name / "data.parquet"

        if not path.exists():
            check(f"Local Parquet exists: {name}", False, True)
            continue

        table = pq.read_table(path)

        reference = (
            list(unique_transactions.values())
            if name == "transactions"
            else raw
        )

        check(
            f"Curated row count: {name}",
            table.num_rows,
            len(reference),
        )

        curated.append({
            "table": name,
            "raw_rows": len(raw),
            "curated_rows": table.num_rows,
        })

        for flag in ("is_current", "is_deleted", "is_reversed"):
            if raw and flag in raw[0]:
                observed = Counter(
                    str(value)
                    for value in table.column(flag).to_pylist()
                )

                wanted = Counter(
                    row[flag] for row in reference
                )

                check(
                    f"Curated flags preserved: {name}.{flag}",
                    dict(observed),
                    dict(wanted),
                )

except ImportError:
    check("PyArrow available for curated verification", False, True)


# 10. Save measured findings without personal identifiers.
report = {
    "group": "H",
    "as_of": as_of,
    "all_checks_passed": all(item["passed"] for item in checks),
    "checks": checks,
    "soft_deletes": soft_deletes,
    "branch_history": branch_history,
    "curated_rows": curated,
    "findings": [
        "Group H amplifies soft deletes and historical branch renaming.",
        "metrics.yaml and glossary.csv override the older dictionary.",
        "Soft-deleted rows remain in storage for traceability.",
        "Official calculations must apply metric-specific eligibility filters.",
        "History, deleted and reversed flags are preserved.",
        "Orphan keys and invalid intervals remain quality findings.",
        "This checks raw/local Parquet, not AWS role views or final answers.",
    ],
}

report_path = ROOT / "artifacts/warehouse_quality_report.json"
report_path.parent.mkdir(parents=True, exist_ok=True)
report_path.write_text(
    json.dumps(report, indent=2) + "\n",
    encoding="utf-8",
)

print("\nGroup H soft-delete findings")
print("Current members:", len(current_members))
print("Deleted current members:", len(deleted_current_members))
print("Deleted accounts:", len(deleted_accounts))
print("Open nondeleted accounts:", len(eligible_open_accounts))
print(
    "Distinct transactions of deleted accounts:",
    len(transactions_of_deleted_accounts),
)
print("Branches with name changes:", renamed_branches)

print(
    "Checks passed:",
    sum(item["passed"] for item in checks),
    "/",
    len(checks),
)

print("Report:", report_path)
print("PASS means checks matched, not that all source data is clean.")

raise SystemExit(
    0 if report["all_checks_passed"] else 1
)
