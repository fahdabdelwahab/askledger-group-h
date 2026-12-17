"""Data-layer check (Voke): run each dev question's gold SQL inside its role's views (local DuckDB stand-in)
and compare with the gold result using the starter kit's own matcher. Tests the views and note_insights,
not the assistant. Metric questions have no gold SQL and are skipped here (the agent run covers them).

    python3 evaluation/check_gold_data.py
"""
import json
import os
import sys

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
sys.path.insert(0, os.path.join(ROOT, "evaluation"))
sys.path.insert(0, os.path.join(ROOT, "Starter_Kit"))
sys.path.insert(0, os.path.join(ROOT, "catalog"))
import schema_source as S  # noqa: E402
from local_warehouse import connect  # noqa: E402
from score_sql import rows_match, table_of  # noqa: E402


def main():
    qs = json.load(open(os.path.join(S.PACK, "gold", "dev_questions.json")))
    con = connect()
    ok = bad = skip = 0
    for q in qs:
        if q["expected_action"] != "answer":
            continue
        sql = q.get("gold_sql") or ""
        if not sql.strip() or sql.strip().startswith("--"):
            skip += 1
            continue
        con.execute(f"SET schema = '{S.PREFIX}_{q['role']}'")
        try:
            cur = con.execute(sql)
            res = {"columns": [d[0] for d in cur.description], "rows": [list(r) for r in cur.fetchall()]}
            good, why = rows_match(table_of(q["gold_result"]), table_of(res), q.get("order_matters", False))
        except Exception as e:  # noqa: BLE001
            good, why = False, str(e).splitlines()[0][:100]
        print(f"{q['id']} {q['category']:12s} {'OK  ' if good else 'FAIL'} {why}")
        ok += good
        bad += not good
    print(f"\n{ok} match, {bad} differ, {skip} skipped (metric questions: no gold SQL)")


if __name__ == "__main__":
    main()
