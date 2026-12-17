AskLedger Group H
AskLedger is a natural-language-to-SQL project for the fictional Fenwick-Alder Credit Union. The assistant proposes SQL, and a keyed gate checks policy before Athena executes it. A separate notes pipeline prepares sentiment, topics and signals for permitted insight queries.

Current evidence: Fahd’s Group H warehouse, gate blocking/audit and sentiment handoff are verified. Allowed queries through generated role views and full assistant integration still require Voke’s components. Actual teardown and fresh creation have not been verified. This README covers the available platform/notes commands; add Voke’s tested runner and model setup before final team delivery.

Repository: https://github.com/fahdabdelwahab/askledger-group-h
Project names
Item	Name
Local project folder	~/Desktop/askledger-group-h
Shared branch	main
Fahd working branch	fahd/platform-gate-notes
Earlier work, preserved	fahd/platform-gate-notes-old
Migration record, preserved	fahd/group-h-migration
Voke working branch	voke/assistant-policy-insights
Active source data	group_H/
The repository and data now use Group H. Existing AWS names remain unchanged. Do not replace askledger-e or askledger_e across the project.
AWS resource	Retained name
CloudFormation stack / Athena workgroup	askledger-e-dev
Data bucket	askledger-e-dev-<account-id>-<region>
Curated Glue database	askledger_e_curated
Role databases	askledger_e_teller, askledger_e_analyst, askledger_e_compliance
Gate Lambda	askledger-e-sql-gate-dev
API Gateway	askledger-e-api-dev
DynamoDB audit table	askledger-e-audit-dev
Responsibilities and interfaces
Fahd owns warehouse loading/quality, infrastructure, SQL gate/audit, note cleaning and sentiment. Voke owns generated role views, catalogue/metrics, retrieval/assistant, topics/signals/publication, runners and full evaluation. Both review the system and complete integration tests.

Read INTERFACE_CONTRACT.md and docs/VOKE_START_HERE.md before changing a shared interface. All assistant data-query tools, including value sampling, must use the gate. The model cannot choose broader privileges.

The gate accepts POST JSON with role, sql and question_id. Send Content-Type: application/json and x-api-key. Read status, reason, columns, rows, bytes_scanned and audit_id from the response. A valid keyed request can return HTTP 200 with application status blocked or error; check the body as well as HTTP status.
Group H rules
- Teller is branch 9, Fairmont. Explicit requests for another branch must be refused.
- group_H/catalog/metrics.yaml and glossary.csv override the older dictionary.
- The as-of date is 2026-11-01. The last complete fiscal quarter is Q2 FY2027, July–September 2026. The fiscal year starts April 1.
- Money uses integer minor units. Group H has no accounts.balance column. Apply the metric’s conversion and FX-date rules.
- Preserve historical, deleted and reversed records in storage. Apply the metric’s eligibility filters when querying.
- Current measured findings include 832 deleted accounts, 188 deleted current members, three renamed branches and two invalid historical branch-assignment intervals. See docs/WAREHOUSE_QUALITY_FINDINGS.md.
Local setup and verified component commands
Use Python 3.12. The successful local environment reported Python 3.12.16. Run from the repository root. A fresh clone is optional when a working copy already exists.
cd ~/Desktop/askledger-group-h
python3.12 -m venv .venv
source .venv/bin/activate
python -m pip install -r gate/requirements.txt -r notes/requirements.txt
Warehouse commands also require PyArrow. Confirm the installed version and use the version recorded in the current environment/load evidence when recreating it. The current repository ZIP is needed to confirm whether warehouse dependencies have their own requirements file; do not claim an independently rebuilt environment until that dependency manifest is checked.
python warehouse/check_quality.py
python warehouse/load_warehouse.py
python scripts/add_glue_tables.py
python warehouse/profile_quality.py
python scripts/check_sql_validator.py
The profile currently reports 88/89, with the invalid historical branch-assignment interval check failing. That finding is documented and retained. Do not change the test or source data merely to make the count green. The Glue generator modifies the local CloudFormation template; review the diff before deploying.
python notes/clean_notes.py --setting minimal
python notes/clean_notes.py --setting lowercase
python notes/clean_notes.py --setting tokens
python notes/sentiment.py --train
python notes/sentiment.py \
  --input out/notes_cleaned_minimal.jsonl \
  --model artifacts/sentiment_model.joblib \
  --out out/sentiment_inference_check.jsonl
Train on development labels only. Use the saved selected cleaning setting for inference. Do not fit or tune on hidden labels. Some comparison/handoff reports were generated with separate verification snippets; check or retain those scripts before claiming one command regenerates every committed artifact.
Deploy the existing platform
Start the Learner Lab and refresh the local askledger-lab credentials using the current lab session. Use its existing LabRole. Lab access has previously returned an explicit voc-cancel-cred deny after End Lab; an active-looking console alone does not validate local CLI credentials.
aws sts get-caller-identity --profile askledger-lab --region us-east-1
bash -n scripts/deploy.sh
cfn-lint infra/template.yaml
bash scripts/deploy.sh \
  infra/params-learner-lab.json \
  askledger-lab \
  us-east-1
The demonstrated deployment updates askledger-e-dev, uploads Group H warehouse files and the Lambda package, saves out/stack-outputs.json, and updates the learner-lab parameter file. Review the account and role before deployment. A successful update is not a fresh-create test.

The template’s fresh-create design provisions the base resources with the gate disabled, uploads the Lambda package, then enables the gate. This path still needs a real fresh-create test. Review the latest deploy script before treating this description as executed evidence.
Discover the API after deployment
Do not hard-code an old URL/key in the assistant. Discover GateUrl and GateApiKeyId from current stack outputs, then obtain the API key through an authorised AWS session. Keep credentials private. The following writes the existing integration file without printing the key.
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
If the last command does not report that path, add the connection file to .gitignore before staging files. Share the URL/key privately with Voke. Refresh them after a redeployment that changes the API/key. Voke’s assistant runs on her laptop or permitted personal model endpoint; it still depends on the lab API being operational. Ending the lab previously interrupted this project’s service access.
Notes handoff
artifacts/notes_cleaned.jsonl contains 5,100 original records mapped to 5,000 canonical notes. Fields:
note_id, canonical_note_id, member_key, branch_id, note_date,
channel, author_role, text_clean, sentiment
member_key is a string, branch_id is an integer and note_date is ISO text. Sentiment is negative, neutral or positive. Preserve every original ID for scorer coverage. Publish one note_insights row per canonical note. Add topics/signals without publishing personal data or raw note text to analyst outputs.
Measured development results
Check	Result
Raw warehouse row counts	All ten matched Group H inputs
Curated transactions	119,490, after removing 298 exact duplicates
Quality profile	88/89; two invalid intervals documented
Local gate decisions	45/45 official role checks, 23/23 additional
AWS migration	Ten Glue schemas and selected counts verified
Public forbidden query	Blocked with matching DynamoDB audit record
Cleaning variants	5,100 records, 5,000 canonical notes for each
Validation classifier macro-F1	0.9780 for all three cleaning variants
Held-out baseline macro-F1 / accuracy	0.5223 / 0.5041
Held-out stronger model macro-F1 / accuracy	0.9927 / 0.9917 on 121 notes
Saved-model inference	All 5,100 predictions reproduced
These are development/component results, not hidden-set or full assistant scores. Zero configured residual-PII matches does not establish absence of every possible PII form. The cleaning comparison records the supplied phone count of 424 versus the measured pattern count of 450.
Lifecycle and remaining checks
Read REPRODUCE.md for evidence and remaining verification. bash scripts/teardown.sh was demonstrated in preview-only mode, with no resource changes. Do not delete the shared stack while Voke is using it. Before any actual teardown, preserve code/artifacts and agree a maintenance window. Confirm the current script’s execution flags from the latest source before issuing a destructive command.

Pending: allowed query returning rows through Voke’s role views, joint topic-quality comparison, published insights and full assistant tests, alarm delivery, actual teardown, fresh creation, personal-account deployment, final hidden run and demo. infra/params-personal.json is an unverified alternative deployment path.
Submission
Use the official report template and place the architecture in section 2.1. Add development evidence only to the technical report. Keep setup commands here and in REPRODUCE.md. Maintain AI_USE_LOG.md and DECISIONS.md; AI assistance used in these documents must be logged. The revised report deadline is December 17, 2026 at 4:00 p.m. Toronto time. Final code, at most six slides, at most six minutes of recorded demo and hidden-set outputs remain due December 18, subject to the Blackboard cutoff.