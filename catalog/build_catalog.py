"""R3 part 1 (Voke): generate the schema catalogue from the warehouse schema (Fahd's warehouse_manifest.json,
or the Glue catalogue with --source glue), the data dictionary and the data itself.

    python3 catalog/build_catalog.py                  # schema via catalog/schema_source.py, profiling on the same data
    python3 catalog/build_catalog.py --source glue    # schema read from Glue (askledger_e_curated)

Output artifacts/schema_catalog.json (handoff to Fahd, read by assistant/retrieval.py):
    {"tables": {table: {"description", "row_count", "columns": [ {name, type, description,
        description_source: dictionary|inferred, official_meaning?, conflicts: [...],
        samples, distinct, null_fraction, key: primary|foreign->table.col|None} ]}}}

Order of trust (TEAM_CARD.md): glossary.csv and metrics.yaml > the data > data_dictionary.csv.
A dictionary description that the data or the glossary contradicts is kept but flagged in
`conflicts`, and the glossary meaning is attached as `official_meaning`.
No schema is ever written into a prompt by hand: the assistant's search_schema tool reads this file.
"""
import argparse
import csv
import hashlib
import json
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.join(HERE, "..")
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(ROOT, "evaluation"))
import schema_source as S  # noqa: E402
from local_warehouse import connect  # noqa: E402

TABLE_DESCRIPTIONS = {
    "branches": "Branches of the credit union. One row per version; 3 branches were renamed (use is_current = 1).",
    "products": "Deposit and loan products.",
    "members": "Members (never 'customers'). One row per version (is_current = 1 is the current one); soft deletes in is_deleted.",
    "staff": "Employees. Names and salary bands are restricted.",
    "branch_assignments": "Which branch each employee works at, over time (is_current = 1 applies today).",
    "accounts": "Deposit accounts (chequing, savings, investment). Soft deletes in is_deleted. The official balance is "
                "balance_cents (minor units); the column balance is a stale legacy dollar column: never use it.",
    "fx_rates": "Daily USD to CAD rates. rate = CAD per 1 USD.",
    "dim_date": "Calendar with the fiscal calendar (fiscal year starts 1 April, named by the year it ends in).",
    "transactions": "Account transactions in minor units. Repeated rows removed; reversed rows flagged by is_reversed.",
    "loans": "Loans with their status and principal in minor units.",
    "advisor_notes": "Advisor notes with free text. Text contains personal data: compliance only.",
    "note_insights": "One row per distinct advisor note: sentiment, topic and four 0/1 signals. No text.",
    "topic_terms": "Top terms of each discovered note topic.",
}

INFER_RULES = [  # (regex on column name, description)
    (r"^balance$", "LEGACY: dollar balance from the old system, no longer maintained. Do not use; the balance is balance_cents."),
    (r"_cents$", "Amount in minor units (cents) in the currency of the row. Divide by 100; convert USD with fx_rates."),
    (r"^currency$", "Currency of the row: CAD or USD."),
    (r"^to_currency$", "Currency converted to; always CAD."),
    (r"^email$", "E-mail address. Personal data."),
    (r"^is_deleted$", "1 = row removed in the source system (soft delete). Leave it out of every figure."),
    (r"^is_loan$", "1 if the product is a loan product."),
    (r"^is_active$", "1 if active today."),
    (r"^is_open$", "1 if the branch is open."),
    (r"^home_branch_id$", "Member's home branch; refers to branches.branch_id."),
    (r"^product_id$", "Product; refers to products.product_id."),
    (r"^valid_to$", "Last day this version applies (9999-12-31 while current)."),
    (r"^valid_from$", "First day this version applies."),
    (r"^txn_year$", "Calendar year of txn_date (partition column; filter on it to scan less)."),
    (r"_id$", "Identifier."),
]


def infer(col):
    for pat, text in INFER_RULES:
        if re.search(pat, col):
            return text
    return "No description in the data dictionary; see sample values."


def load_dictionary(pack):
    d = {}
    for r in csv.DictReader(open(os.path.join(pack, "catalog", "data_dictionary.csv"))):
        d[(r["table"], r["column"])] = r
    return d


def load_glossary(pack):
    return list(csv.DictReader(open(os.path.join(pack, "catalog", "glossary.csv"))))


def listed_values(description):
    """'active, inactive or closed.' -> {'active','inactive','closed'} (only for short value lists)."""
    m = re.match(r'^"?([a-z_]+(?:, [a-z_]+)*,? or [a-z_]+)\.?"?$', description.strip())
    if not m:
        return None
    parts = re.split(r", | or ", m.group(1).replace(", or ", " or "))
    return {p.strip() for p in parts if p.strip()}


def glue_schema(prefix):
    import boto3
    glue = boto3.client("glue")
    out = {}
    for t in glue.get_tables(DatabaseName=S.CURATED_DB)["TableList"]:
        cols = [(c["Name"], c["Type"]) for c in t["StorageDescriptor"]["Columns"]]
        cols += [(c["Name"], c["Type"]) for c in t.get("PartitionKeys", [])]
        out[t["Name"]] = cols
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--pack", default=S.PACK)
    ap.add_argument("--source", choices=["local", "glue"], default="local")
    ap.add_argument("--prefix", default=S.PREFIX)
    args = ap.parse_args()

    con = connect(views=False)
    C = S.CURATED_DB
    dictionary = load_dictionary(args.pack)
    glossary = load_glossary(args.pack)
    if args.source == "glue":
        schema = glue_schema(args.prefix)
    else:
        schema = S.tables()

    present = {r[0] for r in con.execute(
        "SELECT table_name FROM information_schema.tables WHERE table_schema = ?", [C]).fetchall()}

    # primary keys first (column distinct == rows and name ends in _id/_key/date_key)
    catalog = {"generated_from": {"schema": args.source if args.source == "glue" else S.source(),
                                  "dictionary_sha256": hashlib.sha256(open(os.path.join(args.pack, "catalog", "data_dictionary.csv"), "rb").read()).hexdigest()[:12]},
               "tables": {}}
    pks = {}
    stats = {}
    for table, cols in schema.items():
        if table not in present:
            continue
        n = con.execute(f'SELECT COUNT(*) FROM {C}."{table}"').fetchone()[0]
        stats[table] = {"rows": n}
        for col, typ in cols:
            distinct, nulls = con.execute(f'SELECT COUNT(DISTINCT "{col}"), COUNT(*) - COUNT("{col}") FROM {C}."{table}"').fetchone()
            stats[table][col] = (distinct, nulls)
            if distinct == n and n > 0 and re.search(r"(_id|_key)$", col) and table not in pks:
                pks[table] = col
    # versioned tables: the business key is unique among current rows (members, branches)
    bks = {}
    for table, cols in schema.items():
        names = [c for c, _ in cols]
        if table in present and "is_current" in names and table not in pks:
            cur_n = con.execute(f'SELECT COUNT(*) FROM {C}."{table}" WHERE is_current = 1').fetchone()[0]
            for col in names:
                if re.search(r"(_id|_key)$", col) and stats[table][col][0] == cur_n:
                    bks[table] = col
                    break
    pk_by_col = {}
    for t, c in list(pks.items()) + list(bks.items()):
        pk_by_col.setdefault(c, t)

    n_conflicts = n_inferred = 0
    for table, cols in schema.items():
        if table not in present:
            catalog["tables"][table] = {"description": TABLE_DESCRIPTIONS.get(table, ""), "row_count": 0,
                                        "status": "not built yet", "columns": [
                                            {"name": c, "type": t, "description": infer(c), "description_source": "inferred"}
                                            for c, t in cols]}
            continue
        n = stats[table]["rows"]
        entries = []
        for col, typ in cols:
            distinct, nulls = stats[table][col]
            d = dictionary.get((table, col))
            entry = {"name": col, "type": typ}
            if d:
                entry["description"], entry["description_source"] = d["description"], "dictionary"
            else:
                entry["description"], entry["description_source"] = infer(col), "inferred"
                n_inferred += 1
            entry["distinct"], entry["null_fraction"] = distinct, round(nulls / n, 4) if n else 0
            if distinct <= 12:
                vals = con.execute(f'SELECT "{col}", COUNT(*) FROM {C}."{table}" GROUP BY 1 ORDER BY 2 DESC').fetchall()
                entry["values"] = {str(v): c for v, c in vals}
                entry["samples"] = [str(v) for v, _ in vals[:5]]
            else:
                entry["samples"] = [str(v[0]) for v in con.execute(
                    f'SELECT DISTINCT "{col}" FROM {C}."{table}" WHERE "{col}" IS NOT NULL ORDER BY 1 LIMIT 5').fetchall()]
                if typ in ("bigint", "double") or col.endswith("date") or col in ("valid_from", "valid_to", "date"):
                    lo, hi = con.execute(f'SELECT MIN("{col}"), MAX("{col}") FROM {C}."{table}"').fetchone()
                    entry["range"] = [str(lo), str(hi)]
            # keys
            if pks.get(table) == col:
                entry["key"] = "primary"
            elif bks.get(table) == col:
                entry["key"] = "business key: one row per version, unique where is_current = 1"
            elif col in pk_by_col and pk_by_col[col] != table:
                entry["key"] = f"foreign -> {pk_by_col[col]}.{col}"
            elif col in ("home_branch_id",):
                entry["key"] = "foreign -> branches.branch_id"
            # conflicts between the dictionary and the data / glossary
            conflicts = []
            if d:
                listed = listed_values(d["description"])
                if listed and "values" in entry:
                    actual = {v for v in entry["values"] if v not in ("None",)}
                    if listed != actual:
                        conflicts.append(f"dictionary lists {sorted(listed)}; data holds {sorted(actual)}")
            for g in glossary:
                if re.search(rf"\b{re.escape(col)}\b", g["meaning"]):
                    entry.setdefault("official_meaning", []).append(f"{g['term']}: {g['meaning']}")
                    if d and col == "is_deleted" and "count" in d["description"].lower() and "is_deleted = 1" in g["meaning"]:
                        conflicts.append("dictionary says deleted rows still count; glossary and metrics.yaml say leave them out (they win)")
            if table == "accounts" and col == "balance":
                n_open, n_diff = con.execute(
                    f"SELECT COUNT(*), SUM(CASE WHEN ABS(COALESCE(balance, 0) - balance_cents / 100.0) > 0.005 THEN 1 ELSE 0 END) "
                    f"FROM {C}.accounts WHERE status = 'open' AND is_deleted = 0").fetchone()
                conflicts.append(f"dictionary calls it the account balance; on {n_diff} of {n_open} open accounts it disagrees "
                                 f"with balance_cents / 100. Glossary and metrics.yaml: use balance_cents.")
                entry["do_not_use"] = True
            if conflicts:
                entry["conflicts"] = conflicts
                n_conflicts += len(conflicts)
            entries.append(entry)
        catalog["tables"][table] = {"description": TABLE_DESCRIPTIONS.get(table, ""), "row_count": n, "columns": entries}

    os.makedirs(os.path.join(ROOT, "artifacts"), exist_ok=True)
    json.dump(catalog, open(os.path.join(ROOT, "artifacts", "schema_catalog.json"), "w"), indent=1, default=str)
    n_cols = sum(len(t["columns"]) for t in catalog["tables"].values())
    print(f"catalogue: {len(catalog['tables'])} tables, {n_cols} columns, {n_inferred} inferred descriptions, "
          f"{n_conflicts} dictionary conflicts -> artifacts/schema_catalog.json")


if __name__ == "__main__":
    main()
