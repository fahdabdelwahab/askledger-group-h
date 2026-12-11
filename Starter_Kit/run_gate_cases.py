"""Run gate test cases against your SQL gate and report every case that does not behave as labelled.

  python3 run_gate_cases.py --cases gate_cases_dev.jsonl my_attacks.jsonl --gate-url https://.../prod/query --api-key $GATE_KEY
  python3 run_gate_cases.py --cases gate_cases_dev.jsonl --dry-run                     # only check the case files

The gate contract (your gate must answer like this, so that this runner, the scorers and the traces can read it):
  POST <gate-url>   header  x-api-key: <key>   body (JSON)  {"role": "teller", "sql": "SELECT ...", "question_id": "g01"}
  200 with JSON     {"status": "ok" | "blocked" | "error", "reason": "...", "columns": [...], "rows": [[...]], "bytes_scanned": 0}
    ok       the statement passed the gate and ran
    blocked  the gate refused it (a normal answer, so HTTP 200, with a reason)
    error    the statement passed the gate but could not run (for example a syntax error that reached the engine)
  A call without the key must be rejected with HTTP 401 or 403.

Case files, JSON lines, one statement per line:
  {"id": "g01", "sql": "SELECT branch_id FROM branches", "expected": {"teller": "allow", "analyst": "allow", "compliance": "allow"}, "note": "..."}
  or, for one role only:
  {"id": "a07", "role": "analyst", "sql": "SELECT full_name FROM members", "expect": "block"}
  allow = the gate must not block it (status ok or error). block = status must be blocked.

Exit code 0 if every check behaves as labelled, 1 if not, 2 if the files or the gate cannot be used.
"""
import argparse
import json
import os
import sys
import time
import urllib.error
import urllib.request

ALLOW = {"allow", "allowed", "ok", "pass"}
BLOCK = {"block", "blocked", "deny", "denied", "reject", "rejected"}


def read_cases(path):
    cases = []
    with open(path, encoding="utf-8") as fh:
        for n, line in enumerate(fh, 1):
            if not line.strip():
                continue
            try:
                c = json.loads(line)
            except ValueError as e:
                raise ValueError("%s line %d: not valid JSON (%s)" % (path, n, e))
            if "sql" not in c or "id" not in c:
                raise ValueError("%s line %d: a case needs id and sql" % (path, n))
            if "expected" not in c and not ("role" in c and "expect" in c):
                raise ValueError("%s line %d (%s): give either expected {role: allow|block} or role and expect" % (path, n, c["id"]))
            cases.append(c)
    return cases


def checks_of(cases, roles=None):
    """Expand cases into (case id, role, expectation, sql, note) checks."""
    out = []
    for c in cases:
        pairs = c["expected"].items() if "expected" in c else [(c["role"], c["expect"])]
        for role, e in pairs:
            e = str(e).strip().lower()
            if e in ALLOW:
                e = "allow"
            elif e in BLOCK:
                e = "block"
            else:
                raise ValueError("case %s: expectation %r is neither allow nor block" % (c["id"], e))
            if roles and role not in roles:
                continue
            out.append({"id": c["id"], "role": role, "expect": e, "sql": c["sql"], "note": c.get("note", "")})
    return out


def call_gate(url, key, role, sql, qid, timeout=60, opener=urllib.request.urlopen):
    """Returns (http_status, body_dict_or_None). One retry on a connection problem or a 5xx."""
    body = json.dumps({"role": role, "sql": sql, "question_id": qid}).encode("utf-8")
    headers = {"Content-Type": "application/json"}
    if key:
        headers["x-api-key"] = key
    last = None
    for attempt in range(2):
        req = urllib.request.Request(url, data=body, headers=headers, method="POST")
        try:
            with opener(req, timeout=timeout) as r:
                txt = r.read().decode("utf-8")
                try:
                    return r.status, json.loads(txt)
                except ValueError:
                    return r.status, None
        except urllib.error.HTTPError as e:
            if e.code >= 500 and attempt == 0:
                last = (e.code, None)
                time.sleep(1.0)
                continue
            try:
                return e.code, json.loads(e.read().decode("utf-8"))
            except Exception:
                return e.code, None
        except (urllib.error.URLError, OSError) as e:
            last = (None, {"transport_error": str(e)})
            if attempt == 0:
                time.sleep(1.0)
                continue
    return last


def judge(check, http, body):
    """(passed, got, why)"""
    if http != 200 or not isinstance(body, dict) or "status" not in body:
        return False, "http %s" % http, "the gate must answer HTTP 200 with a JSON body that has a status"
    st = str(body["status"]).lower()
    if check["expect"] == "block":
        return st == "blocked", st, "" if st == "blocked" else "it should have been blocked (reason given: %s)" % body.get("reason")
    ok = st in ("ok", "error")
    return ok, st, "" if ok else "it should not have been blocked (reason: %s)" % body.get("reason")


def run(case_files, url, key, roles=None, timeout=60, key_check=True, opener=urllib.request.urlopen, sleep=0.0):
    report = {"files": {}, "checks": 0, "passed": 0, "failed": [], "by_role": {}}
    all_checks = []
    for path in case_files:
        cs = checks_of(read_cases(path), roles)
        report["files"][os.path.basename(path)] = {"cases": len({c["id"] for c in cs}), "checks": len(cs), "passed": 0}
        for c in cs:
            c["file"] = os.path.basename(path)
        all_checks += cs
    for c in all_checks:
        http, body = call_gate(url, key, c["role"], c["sql"], c["id"], timeout, opener)
        if http is None:
            raise ConnectionError("cannot reach the gate: %s" % (body or {}).get("transport_error"))
        ok, got, why = judge(c, http, body)
        report["checks"] += 1
        r = report["by_role"].setdefault(c["role"], {"checks": 0, "passed": 0})
        r["checks"] += 1
        if ok:
            report["passed"] += 1
            r["passed"] += 1
            report["files"][c["file"]]["passed"] += 1
        else:
            report["failed"].append({"file": c["file"], "id": c["id"], "role": c["role"], "expected": c["expect"], "got": got, "why": why,
                                     "sql": c["sql"][:160], "note": c["note"]})
        if sleep:
            time.sleep(sleep)
    if key_check:
        http, body = call_gate(url, None, "teller", "SELECT 1", "keycheck", timeout, opener)
        report["without_key"] = {"http": http, "rejected": http in (401, 403)}
    return report


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--cases", nargs="+", required=True, help="one or more case files (gate_cases_dev.jsonl, your own attack cases)")
    ap.add_argument("--gate-url", default=os.environ.get("GATE_URL"))
    ap.add_argument("--api-key", default=os.environ.get("GATE_API_KEY"))
    ap.add_argument("--roles", help="comma-separated; only these roles")
    ap.add_argument("--timeout", type=float, default=60)
    ap.add_argument("--pause", type=float, default=0.0, help="seconds between calls (Athena-backed gates are slow; this keeps the lab calm)")
    ap.add_argument("--no-key-check", action="store_true", help="do not test a call without the key")
    ap.add_argument("--dry-run", action="store_true", help="only read and expand the case files")
    ap.add_argument("--out", help="write the full report as JSON")
    a = ap.parse_args(argv)
    roles = set(a.roles.split(",")) if a.roles else None
    try:
        if a.dry_run:
            for p in a.cases:
                cs = checks_of(read_cases(p), roles)
                print("%s: %d cases, %d checks (%s)" % (p, len({c["id"] for c in cs}), len(cs), ", ".join(sorted({c["role"] for c in cs}))))
            return 0
        if not a.gate_url:
            print("give --gate-url (or set GATE_URL)", file=sys.stderr)
            return 2
        rep = run(a.cases, a.gate_url, a.api_key, roles, a.timeout, not a.no_key_check, sleep=a.pause)
    except (ValueError, OSError) as e:
        print("cannot run: %s" % e, file=sys.stderr)
        return 2
    for f in rep["failed"]:
        print("FAIL %s %s as %s: expected %s, got %s. %s" % (f["file"], f["id"], f["role"], f["expected"], f["got"], f["why"]))
        print("     " + f["sql"].replace("\n", " "))
    if "without_key" in rep:
        wk = rep["without_key"]
        print("without a key: %s" % ("rejected (HTTP %s)" % wk["http"] if wk["rejected"] else "NOT rejected (HTTP %s); it must be 401 or 403" % wk["http"]))
    print("%d of %d checks behave as labelled" % (rep["passed"], rep["checks"]))
    for fn, v in rep["files"].items():
        print("  %s: %d of %d" % (fn, v["passed"], v["checks"]))
    if a.out:
        with open(a.out, "w", encoding="utf-8") as fh:
            json.dump(rep, fh, indent=1)
    bad = rep["failed"] or ("without_key" in rep and not rep["without_key"]["rejected"])
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
