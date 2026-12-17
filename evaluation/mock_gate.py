"""Mock gate (Voke, INTERFACE_CONTRACT.md section 9: "Voke can use mock gate responses").

Same request/response contract as the real gate: {"role", "sql", "question_id"} ->
{"status": ok|blocked|error, "reason", "columns", "rows", "bytes_scanned"}; queries run on the local DuckDB
stand-in inside the role's own schema. In-process (MockGate) or over HTTP:

    GATE_API_KEY=dev python3 evaluation/mock_gate.py --port 8787    # GATE_URL=http://localhost:8787/query
"""
import argparse
import json
import os
import sys
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from local_warehouse import connect  # noqa: E402
from mock_gate_validator import validate  # noqa: E402

MANIFEST = os.path.join(HERE, "..", "artifacts", "role_manifest.json")


class MockGate:
    def __init__(self):
        self.policy = json.load(open(MANIFEST))
        self.con = connect()
        self.audit = []

    def query(self, role, sql, question_id=None):
        d = validate(sql, role, self.policy)
        if d["decision"] != "allow":
            out = {"status": "blocked" if d["decision"] == "block" else "error", "reason": d["reason"],
                   "detail": d.get("detail", ""), "columns": [], "rows": [], "bytes_scanned": 0}
        else:
            try:
                cur = self.con.cursor()
                cur.execute(f"SET schema = '{self.policy['roles'][role]['database']}'")
                cur.execute(d["sql"])
                cols = [c[0] for c in cur.description]
                rows = [[v if isinstance(v, (int, float, str)) or v is None else str(v) for v in r]
                        for r in cur.fetchmany(self.policy["max_rows"])]
                out = {"status": "ok", "reason": "allowed", "columns": cols, "rows": rows, "bytes_scanned": 0}
            except Exception as e:  # noqa: BLE001
                out = {"status": "error", "reason": "ENGINE_ERROR", "detail": str(e).splitlines()[0][:300],
                       "columns": [], "rows": [], "bytes_scanned": 0}
        self.audit.append({"question_id": question_id, "role": role, "status": out["status"], "reason": out["reason"]})
        return out


def serve(port):
    gate = MockGate()
    key = os.environ.get("GATE_API_KEY") or sys.exit("set GATE_API_KEY")

    class H(BaseHTTPRequestHandler):
        def do_POST(self):
            if self.headers.get("x-api-key") != key:
                self.send_response(403)
                self.end_headers()
                return
            body = json.loads(self.rfile.read(int(self.headers.get("Content-Length", 0))) or b"{}")
            data = json.dumps(gate.query(body.get("role"), body.get("sql"), body.get("question_id"))).encode()
            self.send_response(200)
            self.send_header("Content-Type", "application/json")
            self.end_headers()
            self.wfile.write(data)

        def log_message(self, *a):
            pass

    print(f"mock gate on http://localhost:{port}/query")
    ThreadingHTTPServer(("127.0.0.1", port), H).serve_forever()


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--port", type=int, default=8787)
    serve(ap.parse_args().port)
