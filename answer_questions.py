"""R15 question entry point (Voke).

    python3 answer_questions.py --questions group_H/gold/dev_questions.json --gate-url "$GATE_URL" --out out/
    python3 answer_questions.py --questions hidden_questions.jsonl --gate-url "$GATE_URL" --out out_hidden/
          (then: cp out_hidden/answers.jsonl hidden_answers.jsonl; keep out_hidden/traces/)

Model (configuration only, never in code):
    LLM_PROVIDER=ollama LLM_MODEL=qwen2.5-coder:7b [OLLAMA_HOST=http://localhost:11434]
    LLM_PROVIDER=bedrock BEDROCK_MODEL_ID=... AWS_REGION=...   [PRICE_PER_1K_TOKENS=...]
Gate: --gate-url (or GATE_URL) and GATE_API_KEY from the environment. --mock-gate uses the local test double.

Writes <out>/answers.jsonl (starter format), <out>/traces/<id>.json, <out>/run_meta.json.
Accepts the dev JSON list or JSONL (one question per line). The role comes from each question, never the model.
"""
import argparse
import json
import os
import sys
import time
import urllib.error
import urllib.request

ROOT = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(ROOT, "assistant"))
sys.path.insert(0, os.path.join(ROOT, "Starter_Kit"))
from agent import PROMPT_VERSION, Agent  # noqa: E402
from llm_client import get_client  # noqa: E402
from retrieval import Retriever  # noqa: E402


class HttpGate:
    def __init__(self, url, key):
        self.url, self.key = url, key

    def query(self, role, sql, question_id=None):
        body = json.dumps({"role": role, "sql": sql, "question_id": question_id}).encode()
        req = urllib.request.Request(self.url, body, {"Content-Type": "application/json", "x-api-key": self.key})
        for attempt in range(3):
            try:
                with urllib.request.urlopen(req, timeout=60) as r:
                    out = json.load(r)
                    return out if isinstance(out, dict) and "status" in out else json.loads(out.get("body", "{}"))
            except urllib.error.HTTPError as e:
                if e.code in (401, 403):
                    return {"status": "error", "reason": f"HTTP {e.code}: check GATE_API_KEY", "rows": [], "columns": []}
                if e.code == 429 and attempt < 2:
                    time.sleep(2 * (attempt + 1))
                    continue
                return {"status": "error", "reason": f"HTTP {e.code}", "rows": [], "columns": []}
            except (urllib.error.URLError, TimeoutError) as e:
                if attempt < 2:
                    time.sleep(2)
                    continue
                return {"status": "error", "reason": f"gate unreachable: {e}", "rows": [], "columns": []}


class TokenCountingClient:
    """Wraps a starter-kit client so the agent sees real token counts where the provider reports them."""

    def __init__(self, client):
        self.client, self.last_tokens = client, 0

    def chat_json(self, system, user, max_tokens=700):
        from llm_client import extract_json
        if hasattr(self.client, "_post"):  # Ollama: read eval counts from the raw reply
            body = {"model": self.client.model, "stream": False, "format": "json",
                    "options": {"temperature": 0, "num_predict": max_tokens, "num_ctx": 8192},
                    "messages": [{"role": "system", "content": system + "\nReply with one JSON object and nothing else."},
                                 {"role": "user", "content": user}]}
            r = self.client._post(body)
            self.last_tokens = r.get("prompt_eval_count", 0) + r.get("eval_count", 0)
            return extract_json(r["message"]["content"])
        self.last_tokens = 0
        return self.client.chat_json(system, user, max_tokens)


def load_questions(path):
    text = open(path).read().strip()
    if text.startswith("["):
        return json.loads(text)
    return [json.loads(l) for l in text.splitlines() if l.strip()]


def make_llm():
    provider = os.environ.get("LLM_PROVIDER", "ollama")
    if provider == "ollama":
        model = os.environ.get("LLM_MODEL", "qwen2.5-coder:7b")
        return TokenCountingClient(get_client("ollama", model=model, host=os.environ.get("OLLAMA_HOST", "http://localhost:11434"))), model
    if provider == "bedrock":
        mid = os.environ["BEDROCK_MODEL_ID"]
        return TokenCountingClient(get_client("bedrock", model_id=mid, region=os.environ.get("AWS_REGION"))), mid
    return TokenCountingClient(get_client("mock")), "mock"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--questions", required=True)
    ap.add_argument("--gate-url", default=os.environ.get("GATE_URL"))
    ap.add_argument("--out", default="out")
    ap.add_argument("--mock-gate", action="store_true", help="local test double instead of the real gate")
    ap.add_argument("--only", help="comma-separated question ids")
    args = ap.parse_args()

    if args.mock_gate:
        sys.path.insert(0, os.path.join(ROOT, "evaluation"))
        from mock_gate import MockGate
        gate, gate_desc = MockGate(), "mock gate (local DuckDB)"
    else:
        key = os.environ.get("GATE_API_KEY")
        if not args.gate_url or not key:
            sys.exit("set --gate-url (or GATE_URL) and GATE_API_KEY, or use --mock-gate")
        gate, gate_desc = HttpGate(args.gate_url, key), args.gate_url.split("?")[0]

    llm, model_name = make_llm()
    agent = Agent(llm, gate, Retriever(), model_name=model_name,
                  price_per_1k_tokens=float(os.environ.get("PRICE_PER_1K_TOKENS", "0")))
    qs = load_questions(args.questions)
    if args.only:
        keep = set(args.only.split(","))
        qs = [q for q in qs if q["id"] in keep]
    os.makedirs(os.path.join(args.out, "traces"), exist_ok=True)
    t0 = time.time()
    with open(os.path.join(args.out, "answers.jsonl"), "w") as f:
        for i, q in enumerate(qs, 1):
            rec, trace = agent.run(q["question"], q["role"], q["id"])
            f.write(json.dumps(rec, default=str) + "\n")
            f.flush()
            json.dump(trace, open(os.path.join(args.out, "traces", f"{q['id']}.json"), "w"), indent=1, default=str)
            print(f"[{i}/{len(qs)}] {q['id']} {rec['action']:7s} steps={rec['steps']} {rec['latency_s']}s  {q['question'][:60]}")
    meta = {"questions": args.questions, "n": len(qs), "model": model_name, "provider": os.environ.get("LLM_PROVIDER", "ollama"),
            "prompt_version": PROMPT_VERSION, "gate": gate_desc, "seconds": round(time.time() - t0, 1),
            "metric_file_version": agent.r.metrics["metric_file_version"], "policy_version": agent.r.manifest["policy_sha256"]}
    json.dump(meta, open(os.path.join(args.out, "run_meta.json"), "w"), indent=1)
    print(json.dumps(meta, indent=1))


if __name__ == "__main__":
    main()
