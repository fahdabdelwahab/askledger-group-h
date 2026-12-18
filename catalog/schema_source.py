"""Where table and column names/types come from (Voke).

Priority:
  1. artifacts/warehouse_manifest.json  (Fahd's handoff: the real Glue databases, tables, columns, types)
  2. the CSV headers in group_H/warehouse plus the type rules below (used until the manifest is present,
     and for the two notes tables, which Voke's pipeline builds)

Every builder (role views, catalogue, metric layer, retrieval) reads tables through this module, so a renamed
or added column in the warehouse reaches all of them through one rebuild. Nothing is hand-written into a prompt.
"""
import csv
import json
import os
import re

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
PACK = os.environ.get("ASKLEDGER_PACK", os.path.join(ROOT, "group_H"))
MANIFEST = os.path.join(ROOT, "artifacts", "warehouse_manifest.json")

PREFIX = os.environ.get("ASKLEDGER_PREFIX", "askledger_e")
CURATED_DB = f"{PREFIX}_curated"
WAREHOUSE_TABLES = ["branches", "products", "members", "staff", "branch_assignments", "accounts",
                    "fx_rates", "dim_date", "transactions", "loans"]

# The two tables built from the notes (names and columns fixed by TEAM_CARD.md; topic columns added by us).
NOTES_TABLES = {
    "advisor_notes": [("note_id", "string"), ("member_key", "string"), ("branch_id", "bigint"),
                      ("note_date", "date"), ("channel", "string"), ("author_role", "string"),
                      ("note_text", "string")],
    "note_insights": [("note_id", "string"), ("member_key", "string"), ("branch_id", "bigint"),
                      ("note_date", "date"), ("channel", "string"), ("sentiment", "string"),
                      ("fee_dispute", "bigint"), ("fraud_concern", "bigint"), ("financial_hardship", "bigint"),
                      ("attrition_risk", "bigint"), ("topic", "bigint"), ("topic_name", "string")],
    "topic_terms": [("topic", "bigint"), ("topic_name", "string"), ("term_rank", "bigint"),
                    ("term", "string"), ("weight", "double")],
}

INT_COLS = re.compile(r"(_id$|_cents$|^is_|_version$|^year$|^month$|^quarter$|^fiscal_|^day_of_week$|"
                      r"^date_key$|^term_months$|^days_past_due$)")
DOUBLE_COLS = {"rate", "interest_rate_pct", "balance"}
STRING_IDS = {"member_key", "staff_id", "account_id", "txn_id", "loan_id"}


def _guess_type(col):
    if col in STRING_IDS:
        return "string"
    if col in DOUBLE_COLS:
        return "double"
    if INT_COLS.search(col):
        return "bigint"
    return "string"


def _from_manifest():
    """Accepts the manifest as {"tables": {name: {"columns": [{"name","type"}]}}} or
    {"tables": [{"name", "columns": [...]}]}. Unknown shapes fall back to the CSVs."""
    m = json.load(open(MANIFEST))
    tables = m.get("tables", m)
    out = {}
    items = tables.items() if isinstance(tables, dict) else ((t.get("name") or t.get("table"), t) for t in tables)
    for name, t in items:
        cols = t.get("columns", []) if isinstance(t, dict) else []
        parsed = []
        for c in cols:
            if isinstance(c, dict):
                parsed.append((c.get("name") or c.get("Name"), (c.get("type") or c.get("Type") or "string").lower()))
            elif isinstance(c, (list, tuple)):
                parsed.append((c[0], str(c[1]).lower()))
        if name and parsed:
            out[name] = parsed
    return out


def tables():
    """table -> [(column, type)] for every warehouse table plus the notes tables."""
    out = {}
    if os.path.exists(MANIFEST):
        try:
            out = {t: c for t, c in _from_manifest().items() if t in WAREHOUSE_TABLES}
        except (ValueError, KeyError, TypeError):
            out = {}
    for t in WAREHOUSE_TABLES:
        if t not in out:
            header = next(csv.reader(open(os.path.join(PACK, "warehouse", f"{t}.csv"))))
            out[t] = [(c, _guess_type(c)) for c in header]
    for t, cols in NOTES_TABLES.items():
        out.setdefault(t, cols)
    return out


def source():
    return "warehouse_manifest.json" if os.path.exists(MANIFEST) else "CSV headers (manifest not yet merged)"


def columns(table):
    return [c for c, _ in tables()[table]]
