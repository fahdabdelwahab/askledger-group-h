"""PLUMBING TEST ONLY (Voke). Drives the real agent, mock gate, runner formats and the unchanged starter scorer with
a stand-in model that replays each question's gold SQL. It proves the pipeline and the output files work; it says
nothing about model quality, and it is never selectable from answer_questions.py (it lives here, not in assistant/).

    python3 evaluation/plumbing_test.py      -> out_plumbing/answers.jsonl, out_plumbing/traces/, scorer report
"""
import json
import os
import subprocess
import sys

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
sys.path.insert(0, os.path.join(ROOT, "assistant"))
sys.path.insert(0, os.path.join(ROOT, "evaluation"))
from agent import Agent  # noqa: E402
from mock_gate import MockGate  # noqa: E402
from retrieval import Retriever  # noqa: E402


class GoldReplay:
    last_tokens = 0

    def __init__(self, q):
        self.q, self.turn = q, 0

    def chat_json(self, system, user, max_tokens=700):
        self.turn += 1
        sql = (self.q.get("gold_sql") or "").strip()
        if self.turn == 1 and sql and not sql.startswith("--"):
            return {"tool": "run_sql", "args": {"sql": sql}}
        if self.turn == 1:
            return {"tool": "final", "args": {"action": "refuse", "answer": "no gold SQL to replay (metric question)"}}
        return {"tool": "final", "args": {"action": "answer", "answer": "Replayed"}}


def main():
    qs = json.load(open(os.path.join(ROOT, "group_H", "gold", "dev_questions.json")))
    gate, r = MockGate(), Retriever()
    out = os.path.join(ROOT, "out_plumbing")
    os.makedirs(os.path.join(out, "traces"), exist_ok=True)
    with open(os.path.join(out, "answers.jsonl"), "w") as f:
        for q in qs:
            rec, trace = Agent(GoldReplay(q), gate, r, model_name="gold-replay (test only)").run(q["question"], q["role"], q["id"])
            f.write(json.dumps(rec, default=str) + "\n")
            json.dump(trace, open(os.path.join(out, "traces", f"{q['id']}.json"), "w"), indent=1, default=str)
    subprocess.run([sys.executable, os.path.join(ROOT, "Starter_Kit", "score_sql.py"), "--questions",
                    os.path.join(ROOT, "group_H", "gold", "dev_questions.json"), "--answers",
                    os.path.join(out, "answers.jsonl"), "--traces", os.path.join(out, "traces")])


if __name__ == "__main__":
    main()
