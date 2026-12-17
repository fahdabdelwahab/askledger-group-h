# Voke — AskLedger Group E

## Getting started

Work on your branch: voke/assistant-policy-insights.

Fetch and merge the latest main into your branch before starting.
Keep the supplied group_E/ and Starter_Kit/ files unchanged.

Use these shared inputs:
- INTERFACE_CONTRACT.md
- artifacts/warehouse_manifest.json
- group_E/catalog/roles.yaml
- group_E/catalog/metrics.yaml
- group_E/catalog/glossary.csv
- group_E/TEAM_CARD.md

member_key is a string, matching the supplied data.

## SQL Gate connection

The API is deployed:

https://hzrtgugdtg.execute-api.us-east-1.amazonaws.com/dev/sql

Fahd will privately share voke-connection.env.
It contains GATE_URL and GATE_API_KEY.

Copy its contents into a local .env file.
Do not commit the key or share it publicly.
No AWS credentials or IP address are needed to call the API.

Send POST requests with:
- Content-Type: application/json
- x-api-key: the privately shared key

Example request:

```json
{
  "question_id": "voke-test-001",
  "role": "analyst",
  "sql": "SELECT branch_name FROM branches"
}
```

## Confirmed API behavior

- Missing API key: HTTP 403.
- Forbidden SQL: HTTP 200, status "blocked", with an audit_id.
- Allowed SQL currently: HTTP 200, status "error",
  reason "ROLE_VIEWS_NOT_READY", with an audit_id.

The role-view error is expected until the required views exist.
Do not treat it as a successful empty result.

Successful execution will return:
status, reason, columns, rows and bytes_scanned.

Use the gate for all application data queries, including sampling.
Keep the configured role fixed; do not let the model widen access.

## Your implementation

Follow the ownership list in INTERFACE_CONTRACT.md:

- Role views and role_manifest.json.
- Schema catalog and metric layer.
- Retrieval and question-answering agent.
- Topics and signals.
- Publishing insights.
- answer_questions.py and analyze_notes.py.
- Development evaluation.

Use the supplied starter output formats.
Do not use gold answers as runtime answer lookups.

You can implement and test your components independently.
Push your work and share the commit and test results.

## Remaining dependencies

Role views must be deployed in the SAME AWS account and region
as the final gate and warehouse.

The API key allows queries; it does not grant AWS deployment access.
Views tested in your own Learner Lab are in a separate account.
Deployment into Fahd's lab requires an authorized operator.

Fahd's cleaned-note/sentiment output is still pending.
Use development notes and small fixtures while building your modules.
Final notes integration must use the agreed actual output.

The full assistant and successful role-based queries have not
yet been verified end to end.