import csv
import json
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent
DATA_FOLDER = PROJECT_ROOT / "group_H"

with (DATA_FOLDER / "dev_checks.json").open(encoding="utf-8") as file:
    expected_counts = json.load(file)["rows"]

results = []
all_passed = True

print(f"{'Table':<22} {'Expected':>10} {'Actual':>10} {'Status':>8}")
print("-" * 54)

for table_name, expected in expected_counts.items():
    csv_path = DATA_FOLDER / "warehouse" / f"{table_name}.csv"
    actual = None

    if csv_path.is_file():
        with csv_path.open(newline="", encoding="utf-8-sig") as file:
            actual = sum(1 for row in csv.DictReader(file))

    passed = actual == expected
    status = "PASS" if passed else "FAIL"
    all_passed = all_passed and passed

    results.append({
        "table": table_name,
        "expected_rows": expected,
        "actual_rows": actual,
        "status": status,
    })

    display = actual if actual is not None else "MISSING"
    print(f"{table_name:<22} {expected:>10} {display:>10} {status:>8}")

report_path = PROJECT_ROOT / "artifacts" / "warehouse_row_counts.json"
report_path.parent.mkdir(parents=True, exist_ok=True)
report_path.write_text(
    json.dumps({"all_passed": all_passed, "tables": results}, indent=2) + "\n",
    encoding="utf-8",
)

print(f"\nReport saved: {report_path}")
print("Overall:", "PASS" if all_passed else "FAIL")

raise SystemExit(0 if all_passed else 1)