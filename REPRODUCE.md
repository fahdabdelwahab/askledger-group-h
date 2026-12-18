# Reproduce AskLedger Group H

Run commands from the repository root. Use a clean working copy so generated reports do not overwrite evidence you want to keep. The integrated code and saved models are in commit `839215a`.

## 1. Set up Python

```bash
python3.12 -m venv .venv
source .venv/bin/activate
python -m pip install -r gate/requirements.txt -r notes/requirements.txt
python -m pip install duckdb pandas pyarrow scikit-learn joblib cfn-lint
git rev-parse HEAD
```

## 2. Check the warehouse and SQL gate

```bash
python warehouse/check_quality.py
python warehouse/load_warehouse.py
python warehouse/profile_quality.py
```

The profile exits with a failure for two reversed historical assignment intervals. Check `artifacts/warehouse_quality_report.json` for the expected 88/89 result. Investigate any additional failures.

```bash
python scripts/check_sql_validator.py
bash -n scripts/deploy.sh
bash -n scripts/teardown.sh
cfn-lint infra/template.yaml
```

Expect 68 passing SQL checks. To regenerate Glue definitions after schema changes, run `python scripts/add_glue_tables.py` before linting and review the template diff.

## 3. Check the notes pipeline

This uses the saved sentiment and topic models without training. The cleaner also writes a report and ID map under `artifacts/`.

```bash
mkdir -p out/dev_notes
python notes/clean_notes.py --input group_H/notes/notes_dev.jsonl --setting minimal --out out/dev_notes/clean.jsonl
python notes/sentiment.py --input out/dev_notes/clean.jsonl --model artifacts/sentiment_model.joblib --out out/dev_notes/enriched.jsonl
python analyze_notes.py --notes group_H/notes/notes_dev.jsonl --cleaned out/dev_notes/enriched.jsonl --out out/dev_notes/
python Starter_Kit/score_notes.py --key group_H/gold/dev_note_labels.json --results out/dev_notes/notes_results.json
```

Check that both source fields in `notes_summary.json` point to the enriched file. Expect 5,100 output IDs and 600 scored labels. To rebuild models on development data only, run the following in a separate checkout. This replaces saved models.

```bash
for setting in minimal lowercase tokens; do
  python notes/clean_notes.py --setting "$setting"
done
python notes/sentiment.py --train
python analyze_notes.py --notes group_H/notes/notes_dev.jsonl --dev-labels group_H/gold/dev_note_labels.json --cleaned out/notes_with_sentiment.jsonl --out out_integration/
python evaluation/notes_study.py
```

## 4. Connect to the lab

Use an active AWS Learner Lab session and the AWS CLI. Skip deployment and publication when using the existing shared environment.

```bash
export AWS_PROFILE=askledger-lab AWS_DEFAULT_REGION=us-east-1
export ATHENA_WORKGROUP=askledger-e-dev
aws sts get-caller-identity
```

For an authorized stack update, check the account and existing role in the parameter file first. The script uploads the warehouse and Lambda package and updates the parameter file.

```bash
bash scripts/deploy.sh infra/params-learner-lab.json askledger-lab us-east-1
```

Refresh the private connection file from the current stack. Run without shell tracing.

```bash
python - <<'PY'
from pathlib import Path
import os
import boto3

session = boto3.Session(profile_name="askledger-lab", region_name="us-east-1")
stack = session.client("cloudformation").describe_stacks(
    StackName="askledger-e-dev"
)["Stacks"][0]
outputs = {row["OutputKey"]: row["OutputValue"] for row in stack["Outputs"]}
key = session.client("apigateway").get_api_key(
    apiKey=outputs["GateApiKeyId"], includeValue=True
)["value"]
path = Path("out/voke-connection.env")
path.parent.mkdir(exist_ok=True)
fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
with os.fdopen(fd, "w", encoding="utf-8") as file:
    file.write(f"GATE_URL={outputs['GateUrl']}\nGATE_API_KEY={key}\n")
os.chmod(path, 0o600)
print("Connection file refreshed; key not displayed.")
PY

git check-ignore out/voke-connection.env
set -a
source out/voke-connection.env
set +a
python scripts/demo_gate.py && python scripts/demo_audit.py
```

Expect zero rows and zero bytes scanned for the blocked teller request. Match the audit ID and decision in DynamoDB. HTTP 200 alone does not establish success.

## 5. Build the catalogue and views

```bash
python policy/build_role_views.py
python catalog/build_catalog.py
python catalog/metric_layer.py
```

Only when refreshing the shared AWS tables, set `ASKLEDGER_BUCKET` to the deployed data bucket. These commands publish the development insights and update the role views.

```bash
python analyze_notes.py --notes group_H/notes/notes_dev.jsonl --cleaned artifacts/notes_cleaned.jsonl --out out/publish/ --publish --bucket "${ASKLEDGER_BUCKET:?Set the deployed bucket}" --athena
python policy/build_role_views.py --athena
```

The team reported 29 statements executed. The builder skipped `advisor_notes` because that source table was absent.

## 6. Evaluate development questions

Start Ollama with `qwen2.5-coder:7b` available. Use the environment from step 4 for live execution.

```bash
export LLM_PROVIDER=ollama LLM_MODEL=qwen2.5-coder:7b
python answer_questions.py --questions group_H/gold/dev_questions.json --mock-gate --out out/local/ --only q003,q010,q005
python answer_questions.py --questions group_H/gold/dev_questions.json --gate-url "$GATE_URL" --out out/live/
python Starter_Kit/score_sql.py --questions group_H/gold/dev_questions.json --answers out/live/answers.jsonl --traces out/live/traces
```

The local command is a three-question smoke test. Full previous reports are in `evaluation/results/`. Inspect the new live traces for account and loan queries using the corrected date.

## 7. Hidden-set evaluation

Use the submitted scripts and saved models for one Group H run without retraining or tuning. If either input has already been processed, preserve the existing results and do not repeat that run.

The submission includes both result files and the evidence from the same run.

- `hidden_answers.jsonl`
- `hidden_notes_results.json`
- Question traces
- Execution commands and log

### One-time procedure

Use a separate clean working copy. Keep `hidden/` and `out_hidden/` out of Git. Place the two Blackboard inputs in `hidden/`. Load the gate settings from step 4 and the model settings from step 6. Verify the setup with development data first.

Save the entire block below as `run_group_h.sh` in the repository root. Run it with `bash run_group_h.sh` only for the authorized one-time execution. The script copies itself to preserve the commands. Keep the original execution evidence if the actual procedure differs.

```bash
set -euo pipefail
: "${GATE_URL:?Load the connection file}" "${GATE_API_KEY:?Load the connection file}"
for f in hidden/hidden_questions.jsonl hidden/hidden_notes.jsonl artifacts/models/topic_model.pkl artifacts/sentiment_model.joblib; do
  test -s "$f" || { echo "Missing $f"; exit 1; }
done
mkdir out_hidden
mkdir -p out
cp "$0" out_hidden/commands.sh
exec > >(tee out_hidden/execution.log) 2>&1
git rev-parse HEAD 2>/dev/null || echo "Record the source revision from the submission package"
date -u
python answer_questions.py --questions hidden/hidden_questions.jsonl --gate-url "$GATE_URL" --out out_hidden/questions/
cp out_hidden/questions/answers.jsonl out_hidden/hidden_answers.jsonl
python notes/clean_notes.py --input hidden/hidden_notes.jsonl --setting minimal --out out/clean.jsonl
python notes/sentiment.py --input out/clean.jsonl --model artifacts/sentiment_model.joblib --out out/enriched.jsonl
python analyze_notes.py --notes hidden/hidden_notes.jsonl --cleaned out/enriched.jsonl --out out_hidden/notes/
cp out_hidden/notes/notes_results.json out_hidden/hidden_notes_results.json
python - <<'PY'
import json
from pathlib import Path
p = Path("out_hidden")
s = json.loads((p/"notes/notes_summary.json").read_text())
assert s["cleaning_from"] == s["sentiment_from"] == "out/enriched.jsonl"
ids = [json.loads(x)["note_id"] for x in Path("hidden/hidden_notes.jsonl").read_text().splitlines() if x.strip()]
assert len(ids) == len(set(ids))
assert set(ids) == set(json.loads((p/"hidden_notes_results.json").read_text()))
answers = [json.loads(x) for x in (p/"hidden_answers.jsonl").read_text().splitlines() if x.strip()]
assert len(answers) == 60
assert len(list((p/"questions/traces").glob("*.json"))) == 60
print("Output counts and notes coverage verified")
PY
date -u
```

Keep both named results, the matching question traces, commands and log. Check for secrets before packaging. If execution stops, preserve the partial evidence and coordinate before any further action. Never tune on hidden data.

## 8. Infrastructure teardown

Preview the resources scheduled for removal.

```bash
bash scripts/teardown.sh
```

The verified preview writes `out/teardown-plan.json` without changing AWS resources. Full deletion, fresh deployment, personal-account deployment and alarm delivery remain unverified.
