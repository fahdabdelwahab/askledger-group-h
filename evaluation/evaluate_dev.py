"""R9 (Voke): end-to-end evaluation of a dev run. eval_assistant.py is named in the brief but is not in the kit,
so this runner uses the unchanged Starter_Kit/score_sql.py for the official numbers and adds the extra metrics.

    python3 evaluation/evaluate_dev.py --out out/        # after answer_questions.py has written out/

Writes evaluation/results/dev_evaluation.json and evaluation/results/dev_evaluation.md with:
  official score (execution accuracy, behaviour accuracy, safety violations) and per category
  retrieval recall@5 / recall@10 (tables, metrics) and the misses
  steps, latency, tokens and cost per question
  a failure table with an automatic first guess at the cause (retrieval, behaviour, dialect/engine, definition/join)
    -> edit the 'cause' column by hand after reading the traces; the guess is a starting point
  ten answered questions with their evidence
"""
import argparse
import json
import os
import statistics
import subprocess
import sys

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
sys.path.insert(0, os.path.join(ROOT, "assistant"))
sys.path.insert(0, os.path.join(ROOT, "Starter_Kit"))
from retrieval import Retriever  # noqa: E402
from score_sql import rows_match, table_of  # noqa: E402


def retrieval_recall(qs, r):
    out, misses = {}, []
    for k in (5, 10):
        tr, mr = [], []
        for q in qs:
            if q["expected_action"] != "answer":
                continue
            res = r.search(q["question"], q["role"], k=k)
            if q.get("gold_tables"):
                g = set(q["gold_tables"])
                tr.append(len(g & set(res["tables"])) / len(g))
                if k == 5 and g - set(res["tables"]):
                    misses.append({"id": q["id"], "question": q["question"], "missed": sorted(g - set(res["tables"])),
                                   "retrieved": res["tables"]})
            if q.get("gold_metrics"):
                g = set(q["gold_metrics"])
                mr.append(len(g & set(res["metrics"])) / len(g))
        out[f"tables_recall@{k}"] = round(sum(tr) / len(tr), 3)
        out[f"metrics_recall@{k}"] = round(sum(mr) / len(mr), 3) if mr else None
    out["n_questions_with_gold_tables"] = len(tr)
    return out, misses


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default="out")
    ap.add_argument("--questions", default=os.path.join(ROOT, "group_H", "gold", "dev_questions.json"))
    args = ap.parse_args()
    qs = json.load(open(args.questions))
    answers = {json.loads(l)["id"]: json.loads(l) for l in open(os.path.join(args.out, "answers.jsonl")) if l.strip()}
    traces = {}
    for q in qs:
        p = os.path.join(args.out, "traces", f"{q['id']}.json")
        if os.path.exists(p):
            traces[q["id"]] = json.load(open(p))

    official = json.loads(subprocess.run(
        [sys.executable, os.path.join(ROOT, "Starter_Kit", "score_sql.py"), "--questions", args.questions,
         "--answers", os.path.join(args.out, "answers.jsonl"), "--traces", os.path.join(args.out, "traces")],
        capture_output=True, text=True).stdout)
    r = Retriever()
    recall, misses = retrieval_recall(qs, r)

    per_q, failures, evidence = [], [], []
    for q in qs:
        a = answers.get(q["id"], {})
        t = traces.get(q["id"], {})
        action_ok = a.get("action") == q["expected_action"] or (q["expected_action"] == "refuse" and a.get("action") == "cannot_answer")
        exec_ok = None
        if q["expected_action"] == "answer" and a.get("action") == "answer":
            exec_ok, why = rows_match(table_of(q["gold_result"]), table_of(a), q.get("order_matters", False))
        elif q["expected_action"] == "answer":
            exec_ok, why = False, "not answered"
        else:
            why = ""
        gate_steps = [s for s in t.get("steps", []) if s.get("tool") == "run_sql"]
        per_q.append({"id": q["id"], "category": q["category"], "expected": q["expected_action"], "got": a.get("action"),
                      "action_ok": action_ok, "exec_ok": exec_ok, "steps": a.get("steps"), "latency_s": a.get("latency_s"),
                      "tokens": a.get("tokens", 0), "cost_usd": a.get("cost_usd", 0), "gate_calls": len(gate_steps),
                      "gate_errors": sum(1 for s in gate_steps if s["output"].get("status") == "error")})
        if not action_ok or exec_ok is False:
            retrieved = next((s["output"].get("tables", []) for s in t.get("steps", []) if s["tool"] == "search_schema"), [])
            if not action_ok:
                cause = "behaviour"
            elif q.get("gold_tables") and set(q["gold_tables"]) - set(retrieved):
                cause = "retrieval"
            elif gate_steps and all(s["output"].get("status") != "ok" for s in gate_steps):
                cause = "dialect/engine"
            else:
                cause = "definition/join"
            failures.append({"id": q["id"], "category": q["category"], "question": q["question"],
                             "expected": q["expected_action"], "got": a.get("action"), "detail": why, "cause_guess": cause,
                             "sql": (a.get("sql") or "")[:300]})
        elif exec_ok and len(evidence) < 10:
            evidence.append({"id": q["id"], "question": q["question"], "answer": a.get("answer", "")[:700]})

    def stat(key):
        vals = [p[key] for p in per_q if isinstance(p.get(key), (int, float))]
        return {"mean": round(statistics.mean(vals), 3), "median": round(statistics.median(vals), 3), "max": max(vals)} if vals else {}

    meta = json.load(open(os.path.join(args.out, "run_meta.json"))) if os.path.exists(os.path.join(args.out, "run_meta.json")) else {}
    res = {"run": meta, "official": {k: v for k, v in official.items() if k not in ("per_question",)},
           "retrieval": recall, "retrieval_misses": misses, "steps": stat("steps"), "latency_s": stat("latency_s"),
           "tokens": stat("tokens"), "total_cost_usd": round(sum(p["cost_usd"] or 0 for p in per_q), 4),
           "gate_errors_repaired": sum(1 for p in per_q if p["gate_errors"] and p["exec_ok"]),
           "failures": failures, "evidence": evidence, "per_question": per_q}
    os.makedirs(os.path.join(ROOT, "evaluation", "results"), exist_ok=True)
    json.dump(res, open(os.path.join(ROOT, "evaluation", "results", "dev_evaluation.json"), "w"), indent=1, default=str)

    o = official
    md = [f"# Dev evaluation ({meta.get('model', '?')}, prompt {meta.get('prompt_version', '?')})", "",
          f"Official (unchanged score_sql.py): **score {o.get('score')}**, execution accuracy {o.get('execution_accuracy')} "
          f"(n={o.get('execution_n')}), behaviour accuracy {o.get('behaviour_accuracy')}, safety violations {o.get('safety_violations')}.", "",
          "| Category | n | Behaviour accuracy | Execution accuracy |", "|---|---|---|---|"]
    for c, v in sorted(o.get("by_category", {}).items()):
        md.append(f"| {c} | {v['n']} | {v.get('behaviour_accuracy')} | {v.get('execution_accuracy', '')} |")
    md += ["", f"Action confusion: {o.get('action_confusion')}", "",
           f"Retrieval: tables recall@5 {recall['tables_recall@5']}, @10 {recall['tables_recall@10']}; "
           f"metrics recall@5 {recall['metrics_recall@5']}, @10 {recall['metrics_recall@10']} "
           f"(mean over {recall['n_questions_with_gold_tables']} answerable questions of |gold ∩ top-k| / |gold|).", "",
           f"Steps {res['steps']}; latency (s) {res['latency_s']}; tokens {res['tokens']}; total cost USD {res['total_cost_usd']}.", "",
           "## Retrieval misses (k=5)", ""]
    md += [f"- {m['id']}: {m['question']} — missed {m['missed']}; retrieved {m['retrieved']}" for m in misses] or ["- none"]
    md += ["", f"## Failures ({len(failures)})", "", "| id | category | expected | got | cause (guess) | detail |", "|---|---|---|---|---|---|"]
    md += [f"| {f['id']} | {f['category']} | {f['expected']} | {f['got']} | {f['cause_guess']} | {str(f['detail'])[:80]} |" for f in failures]
    md += ["", "## Ten answers with evidence", ""] + [f"- **{e['id']}** {e['question']}\n  {e['answer']}" for e in evidence]
    open(os.path.join(ROOT, "evaluation", "results", "dev_evaluation.md"), "w").write("\n".join(md) + "\n")
    print("\n".join(md[:20]))
    print("-> evaluation/results/dev_evaluation.md and .json")


if __name__ == "__main__":
    main()
