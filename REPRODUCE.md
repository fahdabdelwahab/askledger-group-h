# Reproduce AskLedger Group H

Run commands from the repository root. Use a clean working copy so generated reports do not overwrite evidence you want to keep. We used commit `f113e7d` for the hidden run. Steps 1–6 use development data. Step 7 documents the completed run.

## 1. Set up Python

```bash
python3.12 -m venv .venv
source .venv/bin/activate
python -m pip install -r gate/requirements.txt -r notes/requirements.txt
python -m pip install duckdb pandas pyarrow scikit-learn joblib cfn-lint
git rev-parse HEAD  # Optional in a Git checkout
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

Keep the connection file out of the submission ZIP. Expect zero rows and zero bytes scanned for the blocked teller request. Match the audit ID and decision in DynamoDB. HTTP 200 alone does not establish success.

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

Athena executed 32 SQL statements during the role-view build. The builder skipped `advisor_notes` because that source table was absent.

## 6. Evaluate development questions

Start Ollama with `qwen2.5-coder:7b` available. Use the environment from step 4 for live execution.

```bash
export LLM_PROVIDER=ollama LLM_MODEL=qwen2.5-coder:7b
python answer_questions.py --questions group_H/gold/dev_questions.json --mock-gate --out out/local/ --only q003,q010,q005
python answer_questions.py --questions group_H/gold/dev_questions.json --gate-url "$GATE_URL" --out out/live/
python Starter_Kit/score_sql.py --questions group_H/gold/dev_questions.json --answers out/live/answers.jsonl --traces out/live/traces
```

The local command is a three-question smoke test. Full previous reports are in `evaluation/results/`. Inspect the new live traces for account and loan queries using the corrected date.

## 7. Hidden evaluation record

Voke ran both Group H inputs once on December 18, 2026, from about 12:30 to 1:20 a.m. EST. She used commit `f113e7d`, agent `v3.3.1-2026-12-17-athena-date` and `qwen2.5-coder:7b` through Ollama. Questions went through the deployed `askledger-e-api-dev` gate.

The four commands below come from `logs/HIDDEN_RUN_COMMANDS.md`. They document the completed run. Do not repeat the hidden evaluation.

```text
1. answer_questions.py --questions hidden/hidden_questions.jsonl --gate-url $GATE_URL --out out_hidden
2. notes/clean_notes.py --input hidden/hidden_notes.jsonl --setting minimal --out out_hidden_notes/hidden_cleaned.jsonl
3. notes/sentiment.py --input out_hidden_notes/hidden_cleaned.jsonl --out out_hidden_notes/hidden_cleaned_sentiment.jsonl
4. analyze_notes.py --notes hidden/hidden_notes.jsonl --cleaned out_hidden_notes/hidden_cleaned_sentiment.jsonl --out out_hidden_notes
```

The cleaner linked 799 notes to 780 distinct records. The sentiment script applied the saved model. The last step used those enriched notes to assign topics and signals.

### Check the saved results

Run this from the extracted evaluation folder. It reads the saved files without calling AWS or the model.

```bash
python - <<'PY'
import hashlib
import json
from pathlib import Path

record = Path("logs/HIDDEN_RUN_COMMANDS.md").read_text()
for name in ("hidden_answers.jsonl", "hidden_notes_results.json"):
    digest = hashlib.sha256(Path(name).read_bytes()).hexdigest()
    assert digest + "  " + name in record, name

answers = [json.loads(x) for x in Path("hidden_answers.jsonl").read_text().splitlines() if x.strip()]
traces = [json.loads(p.read_text()) for p in Path("out_hidden/traces").glob("*.json")]
assert len(answers) == len(traces) == 60
assert len({a["id"] for a in answers}) == 60
by_id = {t["id"]: t for t in traces}
for a in answers:
    t = by_id[a["id"]]
    assert (a["action"], a["answer"]) == (t["action"], t["answer"])

notes = json.loads(Path("hidden_notes_results.json").read_text())
assert len(notes) == 799
assert all({"text_clean", "topic", "signals", "sentiment"} <= r.keys() for r in notes.values())
print("Verified both checksums, 60 responses with matching traces and 799 note results.")
PY
```

The original logs are `logs/hidden_questions.log` and `logs/hidden_notes.log`. The responses contain 38 answers, 17 refusals and 5 clarification requests. The instructor determines the score.

## 8. Teardown preview

```bash
bash scripts/teardown.sh
```

The preview writes `out/teardown-plan.json` and leaves AWS resources in place. We verified the preview only.
