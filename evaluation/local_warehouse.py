"""Local stand-in for Athena (Voke, development only): DuckDB over the group_H CSVs.

Builds askledger_e_curated with the same table names, types and the one curated-zone fix Fahd's loader makes
(exact repeated transaction rows removed), adds advisor_notes and, when the notes pipeline has published them,
note_insights and topic_terms; then runs artifacts/role_views.sql so each role has its own schema, as on Athena.
Used by the mock gate, the retrieval sample values and the tests. Never a substitute for the real Athena run.
"""
import json
import os
import sys

import duckdb

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
sys.path.insert(0, os.path.join(ROOT, "catalog"))
import schema_source as S  # noqa: E402

DUCK = {"bigint": "BIGINT", "double": "DOUBLE", "string": "VARCHAR", "int": "BIGINT", "integer": "BIGINT", "date": "DATE"}


def duck_type(t):
    return "DOUBLE" if t.startswith("decimal") else DUCK.get(t, "VARCHAR")
PUBLISHED = os.path.join(ROOT, "artifacts", "published")


def connect(views=True):
    con = duckdb.connect()
    cur = S.CURATED_DB
    con.execute(f"CREATE SCHEMA IF NOT EXISTS {cur}")
    schema = S.tables()
    for t in S.WAREHOUSE_TABLES:
        path = os.path.join(S.PACK, "warehouse", f"{t}.csv")
        cols = ", ".join(f"'{c}': 'VARCHAR'" for c, _ in schema[t])
        sel = ", ".join(f'CAST(NULLIF("{c}", \'\') AS {duck_type(ty)}) AS "{c}"' for c, ty in schema[t])
        src = f"read_csv('{path}', header = true, columns = {{{cols}}}, all_varchar = true)"
        distinct = "DISTINCT " if t == "transactions" else ""
        con.execute(f'CREATE OR REPLACE TABLE {cur}."{t}" AS SELECT {distinct}{sel} FROM {src}')
    notes = [json.loads(l) for l in open(os.path.join(S.PACK, "notes", "notes_dev.jsonl"))]
    con.execute(f"CREATE OR REPLACE TABLE {cur}.advisor_notes (note_id VARCHAR, member_key VARCHAR, branch_id BIGINT, "
                f"note_date DATE, channel VARCHAR, author_role VARCHAR, note_text VARCHAR)")
    con.executemany(f"INSERT INTO {cur}.advisor_notes VALUES (?, ?, ?, ?, ?, ?, ?)",
                    [(n["note_id"], n["member_key"], int(n["branch_id"]), n["date"], n["channel"], n["author_role"], n["text"])
                     for n in notes])
    for t in ("note_insights", "topic_terms"):
        p = os.path.join(PUBLISHED, t, "part-0.parquet")
        if os.path.exists(p):
            con.execute(f"CREATE OR REPLACE TABLE {cur}.{t} AS SELECT * FROM read_parquet('{p}')")
    if views:
        sql = os.path.join(ROOT, "artifacts", "role_views.sql")
        text = "\n".join(l for l in open(sql).read().splitlines() if not l.startswith("--"))
        for stmt in text.split(";\n"):
            stmt = stmt.strip().rstrip(";")
            if not stmt or stmt.startswith("--"):
                continue
            stmt = stmt.replace("CREATE DATABASE IF NOT EXISTS", "CREATE SCHEMA IF NOT EXISTS")
            try:
                con.execute(stmt)
            except duckdb.CatalogException:
                pass  # note_insights before the notes pipeline has published it
    return con


if __name__ == "__main__":
    c = connect()
    for t in S.WAREHOUSE_TABLES + ["advisor_notes", "note_insights"]:
        try:
            print(t, c.execute(f"SELECT COUNT(*) FROM {S.CURATED_DB}.{t}").fetchone()[0])
        except duckdb.CatalogException:
            print(t, "not published yet")
