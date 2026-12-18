import json
import uuid
from pathlib import Path
from urllib.request import Request, urlopen

config = dict(
    line.split("=", 1)
    for line in Path("out/voke-connection.env").read_text().splitlines()
    if line and not line.startswith("#")
)

payload = {
    "question_id": f"group-h-demo-{uuid.uuid4().hex[:8]}",
    "role": "teller",
    "sql": "SELECT account_id FROM accounts WHERE branch_id = 1",
}

request = Request(
    config["GATE_URL"],
    data=json.dumps(payload).encode(),
    headers={
        "Content-Type": "application/json",
        "x-api-key": config["GATE_API_KEY"],
    },
    method="POST",
)

print("=== ASKLEDGER GROUP H | LIVE SECURITY TEST ===")
print("Role: Teller")
print("Authorized branch: 9")
print("Requested branch: 1")
print("SQL:", payload["sql"])

with urlopen(request, timeout=35) as response:
    result = json.loads(response.read())
    print("\nHTTP Status:", response.status)

print("Decision:", result["status"])
print("Reason:", result["reason"])
print("Rows returned:", len(result["rows"]))
print("Bytes scanned:", result["bytes_scanned"])
print("Audit ID:", result["audit_id"])

assert result["status"] == "blocked"
assert result["reason"] == "SQL_VALIDATION_BLOCKED"
assert result["rows"] == []
assert result["bytes_scanned"] == 0
assert result["audit_id"]

Path("out/latest_gate_test.json").write_text(
    json.dumps({**payload, **result}, indent=2)
)

print("\nSECURITY TEST: PASS")