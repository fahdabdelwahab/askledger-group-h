import json
import sys
from pathlib import Path


ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from gate.validate_sql import load_config, validate_sql


def main():
    policy, schema, prefix = load_config()
    results = []
    totals = {}

    test_files = [
        ("Official", ROOT / "group_E/gate_cases_dev.jsonl"),
        ("Additional", ROOT / "tests/my_attacks.jsonl"),
    ]

    for label, path in test_files:
        passed = 0
        count = 0

        for line in path.read_text().splitlines():
            if not line.strip():
                continue

            case = json.loads(line)
            expectations = case.get("expected")

            if expectations is None:
                expectations = {case["role"]: case["expect"]}

            for role, expected in expectations.items():
                response = validate_sql(
                    case["sql"],
                    role,
                    policy,
                    schema,
                    prefix,
                )

                success = response["decision"] == expected

                if success and response["decision"] == "allow":
                    success = (
                        response["max_rows"]
                        <= policy["max_rows_returned"]
                        and response["database"]
                        == f"{prefix}_{role}"
                    )

                count += 1
                passed += int(success)

                results.append({
                    "group": label,
                    "id": case["id"],
                    "role": role,
                    "expected": expected,
                    "passed": success,
                    **response,
                })

                if not success:
                    print(
                        f"FAIL {case['id']} / {role}: "
                        f"{response}"
                    )

        totals[label] = {
            "passed": passed,
            "total": count,
        }

        print(f"{label}: {passed}/{count}")

    success = all(row["passed"] for row in results)

    report_path = ROOT / "artifacts/sql_validation_report.json"
    report_path.parent.mkdir(parents=True, exist_ok=True)

    report = {
        "stage": "Local validation only; no Athena execution or API tests",
        "totals": totals,
        "all_passed": success,
        "checks": results,
    }

    report_path.write_text(
        json.dumps(report, indent=2) + "\n"
    )

    print("Overall:", "PASS" if success else "FAIL")
    print(f"Report: {report_path}")

    raise SystemExit(0 if success else 1)


if __name__ == "__main__":
    main()