#!/usr/bin/env bash
set -euo pipefail

PROJECT_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$PROJECT_ROOT"

PARAMS_FILE="${1:-infra/params-learner-lab.json}"
DEPLOY_PROFILE="${2:-askledger-lab}"
DEPLOY_REGION="${3:-us-east-1}"

mkdir -p out

AWS=(aws --region "$DEPLOY_REGION" --no-cli-pager)

# Use "-" for credentials supplied by the environment or CloudShell.
if [[ "$DEPLOY_PROFILE" != "-" ]]; then
  AWS+=(--profile "$DEPLOY_PROFILE")
fi

if [[ ! -f "$PARAMS_FILE" ]]; then
  echo "Missing parameter file: $PARAMS_FILE"
  exit 1
fi

python - "$PARAMS_FILE" <<'PY'
import json
import re
import sys
from pathlib import Path

rows = json.loads(Path(sys.argv[1]).read_text())
assert isinstance(rows, list), "Parameters must be a JSON list."

values = {}
for row in rows:
    key = row["ParameterKey"]
    assert key not in values, f"Duplicate parameter: {key}"
    assert isinstance(row["ParameterValue"], str)
    values[key] = row["ParameterValue"]

for key in ("ProjectPrefix", "EnvironmentName"):
    assert values.get(key), f"Missing parameter: {key}"

assert re.fullmatch(
    r"[a-z][a-z0-9-]{1,18}[a-z0-9]",
    values["ProjectPrefix"],
), "Invalid project prefix."

assert values["EnvironmentName"] in {"dev", "test", "prod"}
print("Parameter file: PASS")
PY

PROJECT_PREFIX="$(python -c \
  'import json,sys; print(dict((r["ParameterKey"],r["ParameterValue"]) for r in json.load(open(sys.argv[1])))["ProjectPrefix"])' \
  "$PARAMS_FILE")"

DEPLOY_ENV="$(python -c \
  'import json,sys; print(dict((r["ParameterKey"],r["ParameterValue"]) for r in json.load(open(sys.argv[1])))["EnvironmentName"])' \
  "$PARAMS_FILE")"

STACK_NAME="${PROJECT_PREFIX}-${DEPLOY_ENV}"

ACCOUNT_ID="$("${AWS[@]}" sts get-caller-identity \
  --query Account --output text)"

BUCKET_NAME="${PROJECT_PREFIX}-${DEPLOY_ENV}-${ACCOUNT_ID}-${DEPLOY_REGION}"

# Validate an existing role, or allow role creation outside Learner Lab.
python - "$PARAMS_FILE" "$ACCOUNT_ID" "$DEPLOY_PROFILE" <<'PY'
import json
import sys
from pathlib import Path

path = Path(sys.argv[1])
values = {
    row["ParameterKey"]: row["ParameterValue"]
    for row in json.loads(path.read_text())
}
arn = values.get("ExistingRoleArn", "")

if arn:
    parts = arn.split(":")
    assert len(parts) == 6 and parts[2] == "iam", "Invalid role ARN."
    assert parts[4] == sys.argv[2], "Role ARN belongs to another account."
    assert parts[5].startswith("role/"), "An execution role ARN is required."
    print("AWS account and existing execution role: PASS")
else:
    assert path.name != "params-learner-lab.json", (
        "Learner Lab requires the supplied LabRole ARN."
    )
    assert sys.argv[3] != "askledger-lab", (
        "Do not create IAM roles using the Learner Lab profile."
    )
    print("Execution role will be created by CloudFormation.")
PY

"${AWS[@]}" cloudformation validate-template \
  --template-body file://infra/template.yaml \
  > out/template-validation.json

python warehouse/load_warehouse.py
python scripts/package_gate.py

# Prepare actual deployment parameters using this build's package key.
python - "$PARAMS_FILE" <<'PY'
import json
import sys
from pathlib import Path

rows = json.loads(Path(sys.argv[1]).read_text())
values = {row["ParameterKey"]: row["ParameterValue"] for row in rows}

manifest = json.loads(
    Path("out/gate-package-manifest.json").read_text()
)

values.setdefault("ExistingRoleArn", "")
values["EnableGate"] = "true"
values["GateCodeS3Key"] = manifest["s3_key"]

def save(path, parameters):
    Path(path).write_text(
        json.dumps([
            {"ParameterKey": key, "ParameterValue": value}
            for key, value in parameters.items()
        ], indent=2) + "\n",
        encoding="utf-8",
    )

save("out/deploy-parameters.json", values)

bootstrap = dict(values)
bootstrap["EnableGate"] = "false"
save("out/bootstrap-parameters.json", bootstrap)
PY

# Only bootstrap when the stack explicitly does not exist.
if "${AWS[@]}" cloudformation describe-stacks \
  --stack-name "$STACK_NAME" \
  > out/stack-before-deploy.json \
  2> out/stack-check-error.txt; then

  STACK_STATUS="$(python -c \
    'import json; print(json.load(open("out/stack-before-deploy.json"))["Stacks"][0]["StackStatus"])')"

  case "$STACK_STATUS" in
    CREATE_COMPLETE|UPDATE_COMPLETE|UPDATE_ROLLBACK_COMPLETE)
      echo "Updating existing stack: $STACK_NAME"
      ;;
    *)
      echo "Stack needs attention before deployment: $STACK_STATUS"
      exit 1
      ;;
  esac
else
  if grep -q "does not exist" out/stack-check-error.txt; then
    echo "Creating warehouse infrastructure: $STACK_NAME"

    "${AWS[@]}" cloudformation deploy \
      --template-file infra/template.yaml \
      --stack-name "$STACK_NAME" \
      --parameter-overrides file://out/bootstrap-parameters.json \
      --capabilities CAPABILITY_IAM \
      --no-fail-on-empty-changeset
  else
    cat out/stack-check-error.txt >&2
    exit 1
  fi
fi

GATE_CODE_KEY="$(python -c \
  'import json; print(json.load(open("out/gate-package-manifest.json"))["s3_key"])')"

"${AWS[@]}" s3 cp out/gate-lambda.zip \
  "s3://${BUCKET_NAME}/${GATE_CODE_KEY}"

"${AWS[@]}" s3 sync group_H/warehouse/ \
  "s3://${BUCKET_NAME}/raw/warehouse/" \
  --exclude "*" \
  --include "*.csv"

"${AWS[@]}" s3 sync out/warehouse/ \
  "s3://${BUCKET_NAME}/curated/" \
  --exclude "*" \
  --include "*.parquet"

"${AWS[@]}" cloudformation deploy \
  --template-file infra/template.yaml \
  --stack-name "$STACK_NAME" \
  --parameter-overrides file://out/deploy-parameters.json \
  --capabilities CAPABILITY_IAM \
  --no-fail-on-empty-changeset

"${AWS[@]}" cloudformation describe-stacks \
  --stack-name "$STACK_NAME" \
  --query 'Stacks[0].Outputs' \
  --output json \
  > out/stack-outputs.json

# Record the parameter values used by the successful deployment.
python - "$PARAMS_FILE" <<'PY'
import sys
from pathlib import Path

Path(sys.argv[1]).write_text(
    Path("out/deploy-parameters.json").read_text(),
    encoding="utf-8",
)
PY

echo "Deployment complete: $STACK_NAME"
echo "Outputs saved: out/stack-outputs.json"
echo "Parameter file updated: $PARAMS_FILE"
echo "Role views and assistant integration are separate steps."