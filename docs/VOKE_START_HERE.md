# Voke — Group H Integration Handoff

## Correct source pack

Use group_H/. Do not use group_E/ for runtime data, labels or answers.
Keep the supplied Group H files unchanged.

The repository folder/name still contains group-e.
Existing AWS names containing askledger-e or askledger_e are retained.
These names do not identify the current dataset.

## Group H rules

- Teller branch: 9, Fairmont.
- Main twist: soft deletes and three historically renamed branches.
- metrics.yaml and glossary.csv override the older data dictionary.
- Apply metric-specific deleted/current/reversed filters.
- accounts.balance does not exist.
- Use balance_cents / 100 and the required CAD conversion rules.
- As-of date: 2026-11-01.
- Last complete fiscal quarter: July–September 2026, Q2 FY2027.

## Warehouse and role databases

- Curated database: askledger_e_curated.
- Teller database: askledger_e_teller.
- Analyst database: askledger_e_analyst.
- Compliance database: askledger_e_compliance.
- Athena workgroup: askledger-e-dev.

Use these existing names when generating the role views.
Do not independently rename or replace Fahd-owned AWS resources.

Group H warehouse data is deployed.
Curated transaction count: 119,490.
The ten warehouse schemas have been checked against Glue.

See artifacts/warehouse_manifest.json for column types and S3 locations.
See artifacts/group_h_aws_verification.json for deployment evidence.

## Gate connection

Use the deployed GateUrl and the privately shared API key.
The CloudFormation stack is askledger-e-dev.

Configuration variables:
- GATE_URL
- GATE_API_KEY

Send POST requests to GATE_URL.
Use Content-Type: application/json and x-api-key: GATE_API_KEY.

Request fields:
- question_id
- role
- sql

Response statuses:
- ok: execution succeeded.
- blocked: SQL validation refused the query.
- error: execution or readiness failed.

These application statuses use HTTP 200.
Requests without a valid API key are rejected separately.

Never commit the secret API key or AWS credentials.
After resource recreation, refresh the URL and key privately.

The deployed Group H gate blocks teller queries for branch 1.
Successful role-view execution remains a separate integration test.
Coordinate live AWS testing while the Learner Lab is active.

## Notes handoff

artifacts/notes_cleaned.jsonl contains Group H cleaned notes and sentiment:
5,100 original IDs mapped to 5,000 canonical notes.

Fields:
note_id, canonical_note_id, member_key, branch_id, note_date,
channel, author_role, text_clean, sentiment.

member_key is a string.
Preserve all original IDs for scorer coverage.
Publish one note_insights row per canonical note.

Group H sentiment model:
artifacts/sentiment_model.joblib.

Dependencies:
notes/requirements.txt.

Group H held-out classifier macro-F1: 0.9927.
This development holdout result is not a hidden-set score.

## Integration work

Voke owns role views, catalog/metrics, retrieval/assistant,
topics/signals/publication, runners and evaluation.

Fahd owns warehouse, infrastructure, SQL gate/audit,
notes cleaning and sentiment.

Compare topic quality across the three preprocessing settings together.
The assistant's data-query tools must use the gate.

Test one allowed question, one forbidden query, a missing API key,
returned rows, trace and audit record after role views are ready.

## Evidence limitations

The source warehouse contains two invalid historical branch-assignment
intervals. See docs/WAREHOUSE_QUALITY_FINDINGS.md.

Group E reports and screenshots are historical and must not be
presented as Group H results.
Actual teardown, fresh deployment and personal-account deployment
have not yet been verified.
