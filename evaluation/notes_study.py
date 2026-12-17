"""R12 evidence (Voke, with Fahd for the cleaning settings): (a) three text-processing settings compared on sentiment and topic quality,
(b) the choice of K. Writes evaluation/results/notes_study.md and .json.

    python notes/text_study.py

Settings (notes/clean.py SETTINGS):
    1 raw         lower-case only (personal data, prefixes and admin sentences left in)
    2 clean       personal data -> placeholders, prefixes and administrative sentences removed, abbreviations expanded
    3 clean+      setting 2 + typo repair + light stemming
Sentiment: tf-idf + LR (balanced) and the word list, trained on 450 labelled notes, scored on the fixed
150-note hold-out (notes/holdout_ids.json). Topics: NMF K=30 on sentences; coherence (NPMI), stability
across seeds, and an outside check: NMI of each labelled note's topic against its (signal, sentiment) label.
"""
import json
import os
import re
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.join(HERE, "..")
sys.path.insert(0, os.path.join(ROOT, "notes"))
sys.path.insert(0, os.path.join(ROOT, "Starter_Kit"))
from interim_clean import SETTINGS, NoteCleaner, _stem, dedupe_key  # noqa: E402
from interim_sentiment import LearnedSentiment, WordListSentiment  # noqa: E402
from textmetrics import nmi_purity, sentiment_report  # noqa: E402
import topics as T  # noqa: E402

PACK = os.path.join(ROOT, "group_H")


def main():
    notes = [json.loads(l) for l in open(os.path.join(PACK, "notes/notes_dev.jsonl"))]
    by_id = {n["note_id"]: n for n in notes}
    labels = json.load(open(os.path.join(PACK, "gold/dev_note_labels.json")))
    hold = set(json.load(open(os.path.join(ROOT, "notes", "holdout_ids.json"))))
    train = [i for i in labels if i not in hold]
    test = sorted(hold)
    nc = NoteCleaner.from_warehouse(PACK)
    nc.fit_vocab([n["text"] for n in notes])
    seen, distinct = set(), []
    for n in notes:
        k = dedupe_key(n)
        if k not in seen:
            seen.add(k)
            distinct.append(n)

    def sentences(text, level):
        if level == 1:
            return [s.strip() for s in re.split(r"(?<=[.!?])\s+", text.lower()) if len(s.strip()) > 3]
        sents = nc.sentences(text)
        if level == 3:
            sents = [" ".join(_stem(nc._repair(w)) for w in re.findall(r"\[[a-z]+\]|[a-z']+", s)) for s in sents]
        return sents

    rows = []
    for level in (1, 2, 3):
        t0 = time.time()
        row = {"setting": level, "description": SETTINGS[level]}
        X_tr = [nc.normalise(by_id[i]["text"], level) for i in train]
        X_te = [nc.normalise(by_id[i]["text"], level) for i in test]
        y_tr = [labels[i]["sentiment"] for i in train]
        y_te = [labels[i]["sentiment"] for i in test]
        for M, key in ((LearnedSentiment(), "sentiment_lr_macro_f1"), (WordListSentiment(), "sentiment_wordlist_macro_f1")):
            row[key] = sentiment_report(y_te, list(M.fit(X_tr, y_tr).predict(X_te)))["macro_f1"]
        S = [s for n in distinct for s in sentences(n["text"], level)]
        f = T.fit(S, 30)
        row["topic_coherence_k30"] = round(T.npmi_coherence(T.top_terms(f), S)[0], 3)
        row["topic_stability_k30"] = round(T.stability(S, 30), 3)
        L = [i for i in labels if sentences(by_id[i]["text"], level)]
        pred, _ = T.assign(f, [sentences(by_id[i]["text"], level)[0] for i in L], 0)
        truth = [(labels[i]["signals"][0] if labels[i]["signals"] else "none") + "|" + labels[i]["sentiment"] for i in L]
        row["topic_outside_nmi"] = nmi_purity(truth, list(pred))["nmi"]
        row["vocabulary"] = len(f["terms"])
        row["seconds"] = round(time.time() - t0, 1)
        rows.append(row)
        print(row)

    # K choice on the chosen setting (2)
    S2 = [s for n in distinct for s in sentences(n["text"], 2)]
    L = [i for i in labels if sentences(by_id[i]["text"], 2)]
    truth = [(labels[i]["signals"][0] if labels[i]["signals"] else "none") + "|" + labels[i]["sentiment"] for i in L]
    krows = []
    for k in (10, 14, 18, 22, 26, 28, 30, 32, 34, 38):
        f = T.fit(S2, k)
        pred, _ = T.assign(f, [sentences(by_id[i]["text"], 2)[0] for i in L], 0)
        krows.append({"k": k, "coherence": round(T.npmi_coherence(T.top_terms(f), S2)[0], 3),
                      "stability": round(T.stability(S2, k), 3), "outside_nmi": nmi_purity(truth, list(pred))["nmi"],
                      "reconstruction_error": round(float(f["model"].reconstruction_err_), 2)})
        print(krows[-1])

    os.makedirs(os.path.join(ROOT, "evaluation", "results"), exist_ok=True)
    json.dump({"settings": rows, "k_choice": krows}, open(os.path.join(ROOT, "evaluation/results/notes_study.json"), "w"), indent=1)
    md = ["# Notes text study (R10) and choice of K (R12)", "",
          "Sentiment is scored on the fixed 150-note hold-out; models trained on the other 450 labelled notes.",
          "Topics: NMF on content sentences of the 5,000 distinct notes.", "",
          "## Three text-processing settings", "",
          "| Setting | Sentiment macro-F1 (LR) | Sentiment macro-F1 (word list) | Topic coherence (NPMI, K=30) | Topic stability | Topic outside NMI | Vocabulary |",
          "|---|---|---|---|---|---|---|"]
    for r in rows:
        md.append(f"| {r['setting']}: {r['description']} | {r['sentiment_lr_macro_f1']} | {r['sentiment_wordlist_macro_f1']} | "
                  f"{r['topic_coherence_k30']} | {r['topic_stability_k30']} | {r['topic_outside_nmi']} | {r['vocabulary']} |")
    md += ["", "## Choice of K (setting 2)", "",
           "| K | Coherence (NPMI) | Stability | Outside NMI | Reconstruction error |", "|---|---|---|---|---|"]
    for r in krows:
        md.append(f"| {r['k']} | {r['coherence']} | {r['stability']} | {r['outside_nmi']} | {r['reconstruction_error']} |")
    open(os.path.join(ROOT, "evaluation/results/notes_study.md"), "w").write("\n".join(md) + "\n")
    print("wrote evaluation/results/notes_study.md")


if __name__ == "__main__":
    main()
