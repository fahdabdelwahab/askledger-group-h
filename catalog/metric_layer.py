"""R3 part 2 (Voke): load metrics.yaml and glossary.csv into the metric layer.

    python3 catalog/metric_layer.py          -> artifacts/metric_layer.json

Per metric: name, description, unit, grain, rules (verbatim from metrics.yaml), the common
rules, synonyms, the tables and columns its rules mention, required filters pulled out of the
rules (e.g. "is_deleted = 0", "txn_type = 'deposit'"), date thresholds, and the version hash of
metrics.yaml. The assistant's lookup_metric tool returns this entry; it builds SQL from the
rules it is given at question time, so a changed metrics.yaml changes the next answer after
`rebuild_all.sh`, with no code change. The hash goes into every trace.
"""
import argparse
import csv
import hashlib
import json
import os
import re
import sys

import yaml

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.join(HERE, "..")
sys.path.insert(0, HERE)
import schema_source as S  # noqa: E402

TABLES = S.tables()
COL_TO_TABLES = {}
for _t, _cols in TABLES.items():
    for _c, _ in _cols:
        COL_TO_TABLES.setdefault(_c, []).append(_t)

AMBIGUOUS_WORDS = {"date", "year", "month", "quarter", "rate", "status"}  # ordinary English, not column mentions
FILTER_RE = re.compile(r"\b([a-z_]+)\s*(=|<>|!=|>=|<=|<|>)\s*('[^']*'|\d+(?:\.\d+)?)")
IN_RE = re.compile(r"\b([a-z_]+)\s+IN\s*\(([^)]*)\)", re.I)
DATE_RE = re.compile(r"(on or after|before|after|from|until)\s+(\d{4}-\d{2}-\d{2})")
STATUS_WORDS_RE = re.compile(r"status '([a-z_]+)' or '([a-z_]+)'")


def tables_for(text):
    found = set()
    for col, tables in COL_TO_TABLES.items():
        if col in AMBIGUOUS_WORDS:
            continue
        if re.search(rf"\b{re.escape(col)}\b", text):
            if len(tables) == 1:
                found.add(tables[0])
    for t in TABLES:
        if re.search(rf"\b{t}\b", text, re.I) or re.search(rf"\b{t[:-1]}\b", text, re.I):
            found.add(t)
    return sorted(found)


def extract(rules):
    text = " ".join(rules)
    filters = sorted({f"{c} {op} {v}" for c, op, v in FILTER_RE.findall(text) if c in COL_TO_TABLES})
    filters += [f"{c} IN ({v})" for c, v in IN_RE.findall(text) if c in COL_TO_TABLES]
    for a, b in STATUS_WORDS_RE.findall(text):
        filters.append(f"status IN ('{a}', '{b}')")
    dates = [{"cue": cue, "date": d} for cue, d in DATE_RE.findall(text)]
    cols = sorted({c for c in COL_TO_TABLES if re.search(rf"\b{re.escape(c)}\b", text)})
    return filters, dates, cols


def auto_synonyms(name):
    words = [w for w in name.split("_") if w not in ("cad",)]
    return [" ".join(words)] + ([words[-1]] if len(words) > 1 else [])


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--pack", default=S.PACK)
    args = ap.parse_args()
    mpath = os.path.join(args.pack, "catalog", "metrics.yaml")
    raw = open(mpath, "rb").read()
    spec = yaml.safe_load(raw)
    version = hashlib.sha256(raw).hexdigest()[:12]
    syn = yaml.safe_load(open(os.path.join(os.path.dirname(__file__), "metric_synonyms.yaml"))) or {}

    layer = {
        "metric_file_version": version,
        "as_of": str(spec.get("as_of")),
        "reporting_currency": spec.get("reporting_currency"),
        "fiscal_year_starts": str(spec.get("fiscal_year_starts")),
        "common_rules": spec.get("common_rules", []),
        "metrics": {},
        "glossary": [],
    }
    for m in spec["metrics"]:
        rules = [str(r) for r in m.get("rules", [])]
        filters, dates, cols = extract(rules)
        layer["metrics"][m["name"]] = {
            "name": m["name"],
            "description": m.get("description", ""),
            "unit": m.get("unit"),
            "grain": m.get("grain"),
            "rules": rules,
            "synonyms": sorted(set(auto_synonyms(m["name"]) + syn.get(m["name"], []))),
            "tables": tables_for(" ".join(rules) + " " + m.get("description", "")),
            "columns": cols,
            "required_filters": filters,
            "date_thresholds": dates,
        }
    for g in csv.DictReader(open(os.path.join(args.pack, "catalog", "glossary.csv"))):
        layer["glossary"].append({"term": g["term"], "meaning": g["meaning"]})
    layer["glossary_version"] = hashlib.sha256(open(os.path.join(args.pack, "catalog", "glossary.csv"), "rb").read()).hexdigest()[:12]

    os.makedirs(os.path.join(ROOT, "artifacts"), exist_ok=True)
    json.dump(layer, open(os.path.join(ROOT, "artifacts", "metric_layer.json"), "w"), indent=1)
    print(f"metric layer {version}: {len(layer['metrics'])} metrics, {len(layer['glossary'])} glossary terms -> artifacts/metric_layer.json")


if __name__ == "__main__":
    main()
