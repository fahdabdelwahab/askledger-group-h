Reproduce the Group H platform and notes work
Verification scope
The recorded evidence covers an existing-stack update, Group H schemas/selected Athena counts, SQL blocking with an audit record, local gate decisions and notes/sentiment inference. Actual teardown, fresh creation and personal-account deployment remain NOT TESTED. The current repository ZIP is required to confirm dependency manifests and the teardown execution arguments before finalising this guide.

Do not label a dry run, shell syntax check or successful stack update as a teardown/fresh-deployment pass. Keep AWS identifiers unchanged.
1. Select and record the working copy
Use a clean working tree on the agreed branch. Preserve the old and migration branches.
cd ~/Desktop/askledger-group-h
source .venv/bin/activate
pwd
python --version
git remote -v
git branch --show-current
git status --short
git rev-parse HEAD
The demonstrated migration reached main at 4c87d39 and cleanup at eba1f15. Use the current commit for a new reproduction; do not reset a teammate’s newer work. Record that commit with the test results. Python 3.12.16 is the reported successful local runtime.

Use the package files in the current repository for dependency installation. gate/requirements.txt and notes/requirements.txt are known inputs. PyArrow is also required for warehouse preparation. Verify its pinned dependency location before claiming a fresh environment build. Optional authoring/validation tooling includes cfn-lint and the AWS CLI.
2. Check Group H inputs
Required files include group_H/TEAM_CARD.md, dev_checks.json, catalogue/role definitions, ten warehouse CSVs, notes and development labels. Read the team card first.
python warehouse/check_quality.py
python warehouse/load_warehouse.py
python scripts/add_glue_tables.py
python warehouse/profile_quality.py
python scripts/check_sql_validator.py
Expected observations:
- All ten raw row counts match group_H/dev_checks.json.
- Transactions change from 119,788 raw records to 119,490 curated records because of 298 exact duplicates.
- The quality profile reports 88/89. Two invalid historical branch-assignment intervals remain in the source and findings document.
- Local gate decisions report 45/45 official role checks and 23/23 additional checks.
The quality script may return a nonzero exit code for its documented interval finding. Read the report and investigate any additional difference. Do not force the profile to pass by altering the fixture. The generator modifies infra/template.yaml; inspect the generated diff.
3. Reproduce cleaning and sentiment
python notes/clean_notes.py --setting minimal
python notes/clean_notes.py --setting lowercase
python notes/clean_notes.py --setting tokens
python notes/sentiment.py --train
python notes/sentiment.py \
  --input out/notes_cleaned_minimal.jsonl \
  --model artifacts/sentiment_model.joblib \
  --out out/sentiment_inference_check.jsonl
The recorded Group H run retained 5,100 original IDs, 5,000 canonical notes and 100 duplicate links. Training/validation/held-out sizes were 359/120/121. All variants tied at validation classifier macro-F1 0.9780, and minimal was selected. Held-out baseline macro-F1 was 0.5223; TF-IDF/logistic regression achieved 0.9927 and accuracy 0.9917. Do not require identical floating-point output across an unpinned environment or silently replace the recorded results.

Repeat the inference verification already used in the project: compare original-ID coverage, labels against the previous run and canonical-group consistency. The resulting artifacts/sentiment_inference_check.json records these assertions. Separate verification snippets also regenerated the cleaned handoff and comparison reports; retain them as scripts before describing the entire artifact set as automated.

Check artifacts/sentiment_error_cases.json and docs/SENTIMENT_ERROR_ANALYSIS.md. One example belongs to the stronger classifier; the other four documented cases belong to the word-list baseline. Do not describe all five as classifier errors.
4. Validate local deployment inputs
bash -n scripts/deploy.sh
bash -n scripts/teardown.sh
python -m json.tool infra/params-learner-lab.json
cfn-lint infra/template.yaml
python scripts/package_gate.py
The successful package targeted Python 3.12 and Linux x86_64 for Lambda. Running on an Apple Silicon Mac does not make the Lambda package ARM. Inspect the package manifest and content hash. Lint success checks template structure; it does not prove deployment, permissions or fresh-stack bootstrapping.
5. Authenticate to the active lab
Start Learner Lab and refresh the temporary credentials for profile askledger-lab from the current session. Never put credentials in a commit, screenshot or report.
aws sts get-caller-identity \
  --profile askledger-lab --region us-east-1 --no-cli-pager
Confirm the expected account and supplied LabRole in the parameter file. An explicit voc-cancel-cred denial indicates the session credentials are revoked; restarting a browser session does not itself replace local CLI credentials.
6. Update the existing stack
This command has been demonstrated successfully:
bash scripts/deploy.sh \
  infra/params-learner-lab.json \
  askledger-lab \
  us-east-1
Record stack events and the commit/package hash. Outputs are saved in out/stack-outputs.json. The script also updates the learner-lab parameter file. Refresh out/voke-connection.env from the current outputs/API key as shown in README. Do not commit that secret file.
aws cloudformation describe-stacks \
  --stack-name askledger-e-dev \
  --query 'Stacks[0].{Status:StackStatus,Outputs:Outputs}' \
  --region us-east-1 --profile askledger-lab --no-cli-pager
The last recorded Group H deployment was UPDATE_COMPLETE. Its package SHA-256 was a5335e0de73080698a51ff27d5a95e77dc4a24dd505c0440436ff44e0dbba739. A new code/package build may produce another hash; verify it against that run’s manifest rather than hard-coding this one.
7. Check the live API and audit
Use the current connection file. The following forbidden teller request does not need allowed role views to execute a warehouse query:
python - <<'PY'
import json
from pathlib import Path
from urllib.request import Request, urlopen
import boto3

config = dict(line.split("=", 1)
              for line in Path("out/voke-connection.env").read_text().splitlines()
              if line and not line.startswith("#"))
question_id = "group-h-reproduce-block-001"
request = Request(config["GATE_URL"],
    data=json.dumps({"question_id": question_id, "role": "teller",
                     "sql": "SELECT account_id FROM accounts WHERE branch_id = 1"}).encode(),
    headers={"Content-Type": "application/json", "x-api-key": config["GATE_API_KEY"]},
    method="POST")
with urlopen(request, timeout=35) as response:
    assert response.status == 200
    body = json.loads(response.read())
assert body["status"] == "blocked", body
assert body["reason"] == "SQL_VALIDATION_BLOCKED", body
session = boto3.Session(profile_name="askledger-lab", region_name="us-east-1")
stack = session.client("cloudformation").describe_stacks(StackName="askledger-e-dev")["Stacks"][0]
outputs = {r["OutputKey"]: r["OutputValue"] for r in stack["Outputs"]}
item = session.resource("dynamodb").Table(outputs["AuditTableName"]).get_item(
    Key={"audit_id": body["audit_id"]}, ConsistentRead=True)["Item"]
assert item["question_id"] == question_id
assert item["decision"] == "block"
assert item["role"] == "teller"
print("Forbidden request blocked and audit verified:", body["audit_id"])
PY
The earlier Group H check verified audit ID 9251188d-2967-4dd9-b74f-d4c3effecc62. A new test creates a new audit record. Do not expect the same ID. Missing-key rejection must also be tested against the current public API before recording a new API access-check pass.
8. Finish allowed-role and assistant integration with Voke
After Voke builds current role views, test an allowed teller branch-9 query through the API and confirm actual columns/rows, bytes scanned and its audit record. An allow decision in the local validator is insufficient. Verify another-branch refusal, denied-column refusal, a missing API key and an unavailable-data response.

Then test the assistant’s answer, clarification and refusal behaviours with its traces. Publish canonical notes/insights before evaluating text-insight questions. Jointly compare topics across the same three cleaning variants. Add Voke’s tested model installation, runner commands and evaluation commands to this guide. None of those steps is claimed complete here.
9. Actual teardown and fresh creation: controlled verification
Status: NOT TESTED. Do not execute teardown while Voke is using the shared stack. The unchanged AWS names mean a fresh-create test of this deployment requires a planned service interruption, or a separately authorised account. Do not invent a second prefix or delete the current stack just to avoid coordination.

Preparation that can be done now:
git status --short
bash -n scripts/teardown.sh
bash scripts/teardown.sh
The last command’s demonstrated behaviour is PREVIEW ONLY, listing the stack/bucket/resources and saving out/teardown-plan.json. Inspect the current source and confirm its execution flag, target stack, account and region before any destructive invocation. That exact invocation is intentionally pending review of the latest repository script; this guide does not guess it.

At the agreed maintenance window:
1. Preserve the current commit, raw inputs, derived artifacts, configuration and any results/audit evidence needed for the report. Commit only nonsecret files. Record the pre-teardown stack outputs and list resources created outside CloudFormation, including Voke’s generated role-view databases.
2. Run the reviewed teardown execution mode. Capture its output. Confirm CloudFormation deletion completed and check the managed bucket and billed resources are gone. Explicitly distinguish resources outside the stack. A permission error does not prove absence.
3. Run the same deployment command in step 6 from the recorded clean checkout and parameter file. Confirm the script takes the fresh-stack branch, creates base resources, uploads data/package and enables the gate. Record CREATE_COMPLETE for creation and UPDATE_COMPLETE for any enabling update, rather than reporting the last status alone.
4. Rediscover the API/key from current outputs. Repeat schema/count checks, forbidden request plus audit and missing-key rejection. Have Voke rebuild role views and repeat an allowed query and published insight query.
5. Save a new lifecycle evidence report with commit, timestamps, account/region, stack ID/events, package hash, deletion checks and post-create checks. Mark only checks actually observed as passed. Keep secrets out of it.
Only then change teardown/fresh deployment from NOT TESTED to verified. Do not backfill a pass from the previous update run. Personal-account deployment remains separate unless actually exercised.
Failures encountered and handling
Observed issue	Handling / evidence limit
End Lab revoked credentials (voc-cancel-cred)	Restarted lab/refreshed credentials; later Lambda and public API tests succeeded. No claim of continuous service after End Lab.
Public HTTP 500 after session change	Direct Lambda, API Gateway test invocation and later public request passed. The retained outputs do not establish one definitive cause for the original 500.
Missing notes/requirements.txt blocked staging	Created the dependency file, then committed the notes pipeline successfully.
Missing cfn-lint executable	Installed the tool; later Group H lint returned exit 0 with no findings.
Python pasted into zsh	Saved Python in the source file or used a complete python - <<'PY' heredoc before rerunning.
Wrong Group E inputs	Migrated source paths and artifacts to H, retrained and verified AWS schemas/counts; preserved AWS identifiers.
Two invalid historical intervals	Preserved source, documented the finding; quality report stays 88/89.
Phone expected-count discrepancy	Recorded supplied 424 and independently measured 450 without silently changing the fixture.
Evidence to retain
Use artifacts/group_h_aws_verification.json, warehouse reports, sql_validation_report.json, cleaning/comparison reports, sentiment_report.json, sentiment_split.json, sentiment_inference_check.json, error cases and cfn_lint_report.json. Keep exact commands and traces from newly executed checks. Historical Group E results must not be presented as Group H evidence.