"""R14 (Voke): publish note_insights and topic_terms.

Writes Parquet to artifacts/published/<table>/part-0.parquet; with --bucket also uploads to
s3://<bucket>/curated/<table>/ and, with --athena, (re)creates the two Glue tables in askledger_e_curated.
note_insights has one row per distinct (canonical) note, no note text, signals as 0/1. topic_terms holds the top
10 terms per topic. Who may read them is decided only by roles.yaml (analyst and compliance read note_insights;
nobody reads topic_terms through a role view, because roles.yaml does not list it).
"""
import os
import sys
import time

import pandas as pd
import pyarrow as pa
import pyarrow.parquet as pq

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
sys.path.insert(0, os.path.join(ROOT, "catalog"))
import schema_source as S  # noqa: E402

PA = {"bigint": pa.int64(), "string": pa.string(), "double": pa.float64(), "date": pa.date32()}
OUT = os.path.join(ROOT, "artifacts", "published")


def _write(rows, table):
    cols = S.NOTES_TABLES[table]
    schema = pa.schema([(c, PA[t]) for c, t in cols])
    df = pd.DataFrame(rows, columns=[c for c, _ in cols])
    for c, t in cols:
        if t == "date":
            df[c] = pd.to_datetime(df[c]).dt.date
    path = os.path.join(OUT, table, "part-0.parquet")
    os.makedirs(os.path.dirname(path), exist_ok=True)
    pq.write_table(pa.Table.from_pandas(df, schema=schema, preserve_index=False), path)
    return path


def ddl(table, bucket):
    cols = ", ".join(f"`{c}` {t}" for c, t in S.NOTES_TABLES[table])
    return (f"CREATE EXTERNAL TABLE IF NOT EXISTS {S.CURATED_DB}.{table} ({cols}) STORED AS PARQUET "
            f"LOCATION 's3://{bucket}/curated/{table}/'")


def publish(insight_rows, term_rows, bucket=None, athena=False, workgroup=None):
    paths = {"note_insights": _write(insight_rows, "note_insights"), "topic_terms": _write(term_rows, "topic_terms")}
    print(f"published note_insights ({len(insight_rows)} rows) and topic_terms ({len(term_rows)} rows) -> artifacts/published/")
    if bucket:
        import boto3
        s3 = boto3.client("s3")
        for t, p in paths.items():
            s3.upload_file(p, bucket, f"curated/{t}/part-0.parquet")
        print(f"uploaded to s3://{bucket}/curated/")
        if athena:
            athena_c = boto3.client("athena")
            for t in paths:
                for sql in (f"DROP TABLE IF EXISTS {S.CURATED_DB}.{t}", ddl(t, bucket)):
                    qid = athena_c.start_query_execution(QueryString=sql, WorkGroup=workgroup)["QueryExecutionId"]
                    while True:
                        st = athena_c.get_query_execution(QueryExecutionId=qid)["QueryExecution"]["Status"]
                        if st["State"] in ("SUCCEEDED", "FAILED", "CANCELLED"):
                            break
                        time.sleep(0.5)
                    if st["State"] != "SUCCEEDED":
                        raise SystemExit(f"Athena: {st.get('StateChangeReason')}\n{sql}")
            print("Glue tables note_insights and topic_terms created; now rerun policy/build_role_views.py --athena")
    return paths
