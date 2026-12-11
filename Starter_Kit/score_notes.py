"""Score the advisor-notes analytics: sentiment, topics, signals and personal data.

  python3 score_notes.py --key gold/dev_note_labels.json --results out/notes_results.json
  python3 score_notes.py --key hidden_key.json --results hidden_notes_results.json --strict          (instructor, marking mode)

notes_results.json (written by your analyze_notes.py), a dict keyed by note id or {"notes": {...}}:
  {"n000123": {"text_clean": "...personal data removed...", "sentiment": "negative", "topic": 4, "signals": ["fee_dispute"]}, ...}

key (dev_note_labels.json): {"n000123": {"sentiment": "negative", "signals": ["fee_dispute"], "channel": "phone"}, ...}
  The hidden key also holds "topic" and, for notes with personal data, "pii" lists.

What is scored (only parts present in both files; --strict scores a missing part as 0):
  sentiment   macro-F1 over negative / neutral / positive, per-class results, and a breakdown by channel
  topics      NMI between your topic numbers and the key's topics (the numbers themselves do not matter)
  signals     precision / recall / F1 for fee_dispute, fraud_concern, financial_hardship, attrition_risk
  composite   mean(sentiment macro-F1, topic NMI, mean F1 of fee_dispute and attrition_risk)   <- the number the marking bands use
  personal_data  notes whose text_clean still holds an e-mail address, a phone number, or a string the key lists
"""
import argparse
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import textmetrics as M

SIGNALS = ("fee_dispute", "fraud_concern", "financial_hardship", "attrition_risk")
COMPOSITE = ("fee_dispute", "attrition_risk")


def notes_of(res):
    if isinstance(res, dict) and isinstance(res.get("notes"), dict):
        return res["notes"]
    if isinstance(res, list):
        return {r["note_id"]: r for r in res}
    return res


def score(key, results, strict=False):
    return M.score_items(key, notes_of(results), SIGNALS, COMPOSITE, "channel", strict)


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--key", required=True)
    ap.add_argument("--results", required=True)
    ap.add_argument("--strict", action="store_true")
    a = ap.parse_args(argv)
    try:
        key = M.load_keyed(a.key, ("note_id", "id"))
        with open(a.results, encoding="utf-8") as fh:
            res = json.load(fh)
        out = score(key, res, a.strict)
    except (ValueError, KeyError, OSError) as e:
        print("cannot read the files: %s" % e, file=sys.stderr)
        return 2
    print(json.dumps(out, indent=1))
    return 0


if __name__ == "__main__":
    sys.exit(main())
