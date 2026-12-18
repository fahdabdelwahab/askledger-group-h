import json
import boto3
from pathlib import Path

test = json.loads(
    Path("out/latest_gate_test.json").read_text()
)

session = boto3.Session(
    profile_name="askledger-lab",
    region_name="us-east-1",
)

table = session.resource("dynamodb").Table(
    "askledger-e-audit-dev"
)

item = table.get_item(
    Key={"audit_id": test["audit_id"]},
    ConsistentRead=True,
)["Item"]

print("=== ASKLEDGER GROUP H | DYNAMODB AUDIT ===")
print("Table:", table.name)
print("Audit ID:", item["audit_id"])
print("Question ID:", item["question_id"])
print("Role:", item["role"])
print("Decision:", item["decision"])

assert item["audit_id"] == test["audit_id"]
assert item["question_id"] == test["question_id"]
assert item["role"] == "teller"
assert item["decision"] == "block"

print("\nMatching audit record: PASS")
print("DYNAMODB VERIFICATION: PASS")