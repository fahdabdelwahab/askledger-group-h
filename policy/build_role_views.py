"""R2 (Voke): generate the teller / analyst / compliance views from group_H/catalog/roles.yaml.

    python3 policy/build_role_views.py                        # writes artifacts/role_manifest.json + artifacts/role_views.sql
    python3 policy/build_role_views.py --athena               # also runs the DDL on Athena (workgroup from ATHENA_WORKGROUP)

For each role and each table it may read:
    CREATE OR REPLACE VIEW askledger_e_<role>.<table> AS
      SELECT <every column except columns_denied> FROM askledger_e_curated.<table> [WHERE <row_filter>]

artifacts/role_manifest.json is the handoff to Fahd's gate (INTERFACE_CONTRACT.md section 7): per role the
database, the readable tables with their allowed columns, denied columns, row filters, the teller's own branch,
the row limit and a version hash of roles.yaml. roles.yaml is default-deny, so a table not listed for a role
(for example topic_terms, or note_insights for the teller) gets no view at all. The model never chooses a role:
the runner passes the role from the question, and the gate pins every query to that role's database.
"""
import argparse
import hashlib
import json
import re
import os
import sys
import time

import yaml

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
sys.path.insert(0, os.path.join(ROOT, "catalog"))
import schema_source as S  # noqa: E402


def q(name):
    return f'"{name}"'


def compile_manifest(roles_path):
    raw = open(roles_path, "rb").read()
    spec = yaml.safe_load(raw)
    schema = S.tables()
    manifest = {
        "roles_yaml_version": spec.get("version"),
        "policy_sha256": hashlib.sha256(raw).hexdigest()[:12],
        "default": spec.get("default", "deny"),
        "max_rows": int(spec.get("max_rows_returned", 1000)),
        "statements_allowed": spec.get("statements_allowed", ["select"]),
        "curated_db": S.CURATED_DB,
        "schema_source": S.source(),
        "all_columns": {t: [c for c, _ in cols] for t, cols in schema.items()},
        "roles": {},
    }
    for role, r in spec["roles"].items():
        tables = list(r.get("tables") or [])
        unknown = [t for t in tables if t not in schema]
        if unknown:
            raise SystemExit(f"roles.yaml: role {role} lists unknown tables {unknown}")
        denied = {t: [c.lower() for c in cols] for t, cols in (r.get("columns_denied") or {}).items()}
        for t, cols in denied.items():
            bad = [c for c in cols if c not in manifest["all_columns"].get(t, [])]
            if bad:
                raise SystemExit(f"roles.yaml: role {role} denies unknown columns {t}.{bad}")
        manifest["roles"][role] = {
            "database": f"{S.PREFIX}_{role}",
            "description": r.get("description", ""),
            "tables": {t: [c for c in manifest["all_columns"][t] if c not in denied.get(t, [])] for t in tables},
            "denied_columns": denied,
            "row_filter": r.get("row_filter") or {},
            "own_branch_id": r.get("own_branch_id"),
            "other_branches": r.get("other_branches"),
        }
    return manifest


def view_ddl(manifest):
    stmts = []
    for role, r in manifest["roles"].items():
        db = r["database"]
        stmts.append(f"CREATE DATABASE IF NOT EXISTS {db}")
        for table, cols in r["tables"].items():
            sql = (f"CREATE OR REPLACE VIEW {db}.{q(table)} AS SELECT {', '.join(q(c) for c in cols)} "
                   f"FROM {manifest['curated_db']}.{q(table)}")
            where = r["row_filter"].get(table)
            if where:
                sql += f" WHERE {where}"
            stmts.append(sql)
    return stmts


def run_athena(stmts, manifest, workgroup):
    import boto3
    athena, glue = boto3.client("athena"), boto3.client("glue")

    def run(sql):
        qid = athena.start_query_execution(QueryString=sql, WorkGroup=workgroup,
                                           QueryExecutionContext={"Database": manifest["curated_db"]})["QueryExecutionId"]
        while True:
            st = athena.get_query_execution(QueryExecutionId=qid)["QueryExecution"]["Status"]
            if st["State"] in ("SUCCEEDED", "FAILED", "CANCELLED"):
                break
            time.sleep(0.5)
        if st["State"] != "SUCCEEDED":
            raise SystemExit(f"Athena {st['State']}: {st.get('StateChangeReason')}\n{sql}")

    # skip views whose source table is not (yet) in the curated database, and say so
    have = {t["Name"] for pg in glue.get_paginator("get_tables").paginate(DatabaseName=manifest["curated_db"])
            for t in pg["TableList"]}
    kept = []
    for s in stmts:
        m = re.search(r'FROM\s+' + re.escape(manifest["curated_db"]) + r'\."?(\w+)"?', s)
        if m and m.group(1) not in have:
            print(f"SKIPPED (source table {m.group(1)} not in {manifest['curated_db']}): {s[:70]}...")
            for r in manifest["roles"].values():
                if m.group(1) in r["tables"] and isinstance(r["tables"], dict):
                    r["tables"].pop(m.group(1))
                elif m.group(1) in r["tables"]:
                    r["tables"].remove(m.group(1))
            continue
        kept.append(s)
    stmts[:] = kept
    json.dump(manifest, open(os.path.join(ROOT, "artifacts", "role_manifest.json"), "w"), indent=1)

    # drop views a changed policy no longer allows
    for role, r in manifest["roles"].items():
        try:
            existing = [t["Name"] for t in glue.get_tables(DatabaseName=r["database"])["TableList"]]
        except glue.exceptions.EntityNotFoundException:
            existing = []
        for t in existing:
            if t not in r["tables"]:
                run(f"DROP VIEW IF EXISTS {r['database']}.{q(t)}")
    for s in stmts:
        run(s)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--roles", default=os.path.join(S.PACK, "catalog", "roles.yaml"))
    ap.add_argument("--athena", action="store_true")
    ap.add_argument("--workgroup", default=os.environ.get("ATHENA_WORKGROUP", "askledger-e-dev"))
    args = ap.parse_args()
    manifest = compile_manifest(args.roles)
    stmts = view_ddl(manifest)
    os.makedirs(os.path.join(ROOT, "artifacts"), exist_ok=True)
    json.dump(manifest, open(os.path.join(ROOT, "artifacts", "role_manifest.json"), "w"), indent=1)
    open(os.path.join(ROOT, "artifacts", "role_views.sql"), "w").write(
        f"-- generated by policy/build_role_views.py from roles.yaml (sha {manifest['policy_sha256']}); do not edit\n"
        + ";\n".join(stmts) + ";\n")
    n = sum(len(r["tables"]) for r in manifest["roles"].values())
    print(f"policy {manifest['policy_sha256']}: {len(manifest['roles'])} roles, {n} views "
          f"(schema from {manifest['schema_source']}) -> artifacts/role_manifest.json, artifacts/role_views.sql")
    if args.athena:
        run_athena(stmts, manifest, args.workgroup)
        print(f"ran {len(stmts)} statements on Athena (workgroup {args.workgroup})")


if __name__ == "__main__":
    main()
