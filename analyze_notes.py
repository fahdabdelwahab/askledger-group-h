"""R15 notes entry point (Voke): clean, de-duplicate, topics, sentiment, signals; publish.

Dev run (fits and saves the models, publishes note_insights + topic_terms):
    python3 analyze_notes.py --notes group_H/notes/notes_dev.jsonl --dev-labels group_H/gold/dev_note_labels.json --out out/ --publish
Hidden run (no labels: uses the saved models, never fits on hidden notes, does not publish):
    python3 analyze_notes.py --notes hidden_notes.jsonl --out out_hidden/
    cp out_hidden/notes_results.json hidden_notes_results.json

Writes <out>/notes_results.json in the starter format: {original note_id: {text_clean, sentiment, topic, signals}}
plus <out>/notes_meta.json and <out>/notes_summary.json.

Cleaning and sentiment are Fahd's (INTERFACE_CONTRACT.md). Their output is used when present:
    --cleaned FILE, or artifacts/notes_cleaned.jsonl when it covers every input note
    (fields note_id, canonical_note_id, text_clean, sentiment, ...).
Otherwise the interim cleaner (notes/interim_clean.py) and sentiment model (notes/interim_sentiment.py) run.
Topics (notes/topics.py, NMF K=30 on content sentences, note topic = first content sentence, residual topic 30)
and signals (notes/signals.py, rules with negation and past-tense cancels) are Voke's.
"""
import argparse
import collections
import hashlib
import json
import os
import pickle
import random
import sys

import numpy as np
import yaml

ROOT = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(ROOT, "notes"))
sys.path.insert(0, os.path.join(ROOT, "catalog"))
import schema_source as S  # noqa: E402
import topics as T  # noqa: E402
from interim_clean import NoteCleaner, dedupe_key, is_hostile, language  # noqa: E402
from interim_sentiment import LearnedSentiment  # noqa: E402
from publish_insights import publish  # noqa: E402
from signals import SIGNALS, note_signals  # noqa: E402

K = 30
RESIDUAL_THRESHOLD = 0.02
SETTING = 2
DEV_NOTES = os.path.join(S.PACK, "notes", "notes_dev.jsonl")
MODELS = os.path.join(ROOT, "artifacts", "models")


def load_jsonl(path):
    return [json.loads(l) for l in open(path, encoding="utf-8") if l.strip()]


def repaired(nc, s):
    return " ".join(nc._repair(w) for w in s.split(" "))


def holdout_ids(labels, n=150, seed=42):
    path = os.path.join(ROOT, "notes", "holdout_ids.json")
    if os.path.exists(path):
        return set(json.load(open(path)))
    ids = sorted(labels)
    random.Random(seed).shuffle(ids)
    json.dump(sorted(ids[:n]), open(path, "w"), indent=0)
    return set(ids[:n])


def cleaner():
    nc = NoteCleaner.from_warehouse(S.PACK)
    nc.fit_vocab([n["text"] for n in load_jsonl(DEV_NOTES)])  # vocabulary from dev notes only
    return nc


def topic_model(nc, fit=False):
    path = os.path.join(MODELS, "topic_model.pkl")
    if os.path.exists(path) and not fit:
        return pickle.load(open(path, "rb"))
    if not fit:
        raise SystemExit("no saved topic model: run the dev command (with --dev-labels) first")
    seen, sents = set(), []
    for n in load_jsonl(DEV_NOTES):
        key = dedupe_key(n)
        if key not in seen:
            seen.add(key)
            sents += nc.sentences(n["text"])
    f = T.fit(sents, K, seed=0)
    saved = {"vec": f["vec"], "model": f["model"], "terms": f["terms"],
             "fitted_on": hashlib.sha256(open(DEV_NOTES, "rb").read()).hexdigest()[:12]}
    os.makedirs(MODELS, exist_ok=True)
    pickle.dump(saved, open(path, "wb"))
    return saved


def topic_names(model):
    """Names from notes/topic_names.yaml, matched by top term (not by number), so a refit that reorders the
    topics keeps the right name; an unmatched topic gets an automatic name from its top terms."""
    spec = yaml.safe_load(open(os.path.join(ROOT, "notes", "topic_names.yaml"))) or {}
    entries = list(spec.values()) if isinstance(spec, dict) else []
    H = model["model"].components_
    names, used = {}, set()
    for k in range(H.shape[0]):
        top = list(model["terms"][np.argsort(-H[k])[:3]])
        match = next((e for i, e in enumerate(entries) if i not in used and e.get("top_term") == top[0]), None) or \
            next((e for i, e in enumerate(entries) if i not in used and e.get("top_term") in top), None)
        if match:
            used.add(entries.index(match))
            names[k] = match["name"]
        else:
            names[k] = "auto: " + " / ".join(top)
    names[K] = "other / unclear (residual)"
    return names


def sentiment_model(nc, labels, fit=False):
    path = os.path.join(MODELS, "sentiment_interim.pkl")
    if os.path.exists(path) and not fit:
        return pickle.load(open(path, "rb"))
    if not fit:
        raise SystemExit("no saved sentiment model: run the dev command first")
    hold = holdout_ids(labels)
    dev = {n["note_id"]: n for n in load_jsonl(DEV_NOTES)}
    train = [i for i in labels if i not in hold and i in dev]
    m = LearnedSentiment().fit([repaired(nc, nc.normalise(dev[i]["text"], SETTING)) for i in train],
                               [labels[i]["sentiment"] for i in train])
    os.makedirs(MODELS, exist_ok=True)
    pickle.dump(m, open(path, "wb"))
    return m


def load_cleaned(path_arg, notes):
    for path in [path_arg, os.path.join(ROOT, "artifacts", "notes_cleaned.jsonl")]:
        if path and os.path.exists(path):
            recs = {r["note_id"]: r for r in load_jsonl(path)}
            if all(n["note_id"] in recs for n in notes):
                return recs, path
    return None, None


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--notes", required=True)
    ap.add_argument("--dev-labels", help="dev labels: fit and save the models (omit for the hidden run)")
    ap.add_argument("--out", default="out")
    ap.add_argument("--cleaned", help="Fahd's notes_cleaned.jsonl for these notes")
    ap.add_argument("--publish", action="store_true", help="write note_insights + topic_terms (dev notes only)")
    ap.add_argument("--bucket", default=os.environ.get("ASKLEDGER_BUCKET"))
    ap.add_argument("--athena", action="store_true", help="with --publish --bucket: create the Glue tables")
    ap.add_argument("--workgroup", default=os.environ.get("ATHENA_WORKGROUP", "askledger-e-dev"))
    args = ap.parse_args()

    notes = load_jsonl(args.notes)
    fit = bool(args.dev_labels)
    labels = json.load(open(args.dev_labels)) if fit else {}
    nc = cleaner()
    cleaned, cleaned_from = load_cleaned(args.cleaned, notes)

    # 1. clean, de-duplicate, flags
    canon, first_by_key = {}, {}
    pii = collections.Counter()
    for n in notes:
        if cleaned:
            r = cleaned[n["note_id"]]
            n["_clean"] = r["text_clean"]
            canon[n["note_id"]] = r.get("canonical_note_id") or n["note_id"]
        else:
            n["_clean"] = nc.clean(n["text"])
            key = dedupe_key(n)
            canon[n["note_id"]] = first_by_key.setdefault(key, n["note_id"])
        for tag in ("EMAIL", "PHONE", "ACCOUNT", "NAME"):
            pii[tag] += n["_clean"].count(f"[{tag}]")
        n["_sents"] = [repaired(nc, s) for s in nc.sentences(n["_clean"])]
        n["_text2"] = repaired(nc, nc.normalise(n["_clean"], SETTING))

    # 2. topics (model fitted on dev notes only)
    tm = topic_model(nc, fit=fit)
    names = topic_names(tm)
    firsts = [n["_sents"][0] if n["_sents"] else "" for n in notes]
    W = tm["model"].transform(tm["vec"].transform(firsts))
    for n, w, f in zip(notes, W, firsts):
        n["_topic"] = int(w.argmax()) if f and w.max() >= RESIDUAL_THRESHOLD else K

    # 3. sentiment: Fahd's when provided, else the interim model (trained on dev labels minus the hold-out)
    if cleaned and all(cleaned[n["note_id"]].get("sentiment") for n in notes):
        preds = [cleaned[n["note_id"]]["sentiment"] for n in notes]
        sentiment_from = cleaned_from
    else:
        sm = sentiment_model(nc, labels, fit=fit)
        preds = list(sm.predict([n["_text2"] for n in notes]))
        sentiment_from = "notes/interim_sentiment.py"

    # 4. signals + results; a repeated note gets exactly the answer of its canonical note
    results, meta = {}, {}
    for n, p in zip(notes, preds):
        results[n["note_id"]] = {"text_clean": n["_clean"], "sentiment": str(p), "topic": n["_topic"],
                                 "signals": note_signals(n["_sents"])}
        meta[n["note_id"]] = {"canonical_note_id": canon[n["note_id"]], "language": language(n["text"]),
                              "hostile": is_hostile(n["text"]), "topic_name": names[n["_topic"]],
                              "first_sentence": n["_sents"][0] if n["_sents"] else ""}
    for i, c in canon.items():
        if c != i and c in results:
            results[i] = dict(results[c], text_clean=results[i]["text_clean"])

    os.makedirs(args.out, exist_ok=True)
    json.dump(results, open(os.path.join(args.out, "notes_results.json"), "w"), indent=0)
    json.dump(meta, open(os.path.join(args.out, "notes_meta.json"), "w"), indent=0)
    distinct = [n for n in notes if canon[n["note_id"]] == n["note_id"]]
    summary = {
        "notes": len(notes), "distinct_notes": len(distinct), "repeated_under_new_id": len(notes) - len(distinct),
        "cleaning_from": cleaned_from or "notes/interim_clean.py", "sentiment_from": sentiment_from,
        "personal_data_replaced": dict(pii), "languages": dict(collections.Counter(m["language"] for m in meta.values())),
        "hostile_notes": sorted(i for i, m in meta.items() if m["hostile"]),
        "residual_topic_notes": sum(1 for n in distinct if results[n["note_id"]]["topic"] == K),
        "signals": dict(collections.Counter(s for n in distinct for s in results[n["note_id"]]["signals"])),
        "sentiment": dict(collections.Counter(results[n["note_id"]]["sentiment"] for n in distinct)),
    }
    json.dump(summary, open(os.path.join(args.out, "notes_summary.json"), "w"), indent=1)
    print(json.dumps(summary, indent=1))

    if args.publish:
        rows = [[n["note_id"], n["member_key"], int(n["branch_id"]), n.get("date") or n.get("note_date"), n["channel"],
                 results[n["note_id"]]["sentiment"],
                 *[int(s in results[n["note_id"]]["signals"]) for s in SIGNALS],
                 results[n["note_id"]]["topic"], names[results[n["note_id"]]["topic"]]] for n in distinct]
        H = tm["model"].components_
        terms = [[k, names[k], r, tm["terms"][j], float(H[k, j])]
                 for k in range(H.shape[0]) for r, j in enumerate(np.argsort(-H[k])[:10], 1)]
        terms.append([K, names[K], 1, "(residual)", 0.0])
        publish(rows, terms, bucket=args.bucket, athena=args.athena, workgroup=args.workgroup)


if __name__ == "__main__":
    main()
