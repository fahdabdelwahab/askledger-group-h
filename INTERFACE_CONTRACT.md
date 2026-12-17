# AskLedger Group H — Interface Contract

> Group H migration: use group_H/ as the supplied data pack. Existing repository and AWS names containing askledger-e or askledger_e are retained. Teller scope is branch 9, Fairmont. Group E evaluation results are historical, not Group H evidence.

Status: Proposed shared agreement. Both members review changes.

## 1. Repository and branches

Repository: https://github.com/fahdabdelwahab/askledger-group-e

- Shared integration branch: main
- Fahd: fahd/platform-gate-notes
- Voke: voke/assistant-policy-insights

Keep the supplied group_H/ and Starter_Kit/ files unchanged.
Both members review this contract before connecting components.

## 2. File ownership

### Fahd

- infra/template.yaml
- infra/params-learner-lab.json
- infra/params-personal.json
- scripts/deploy.sh
- scripts/teardown.sh
- warehouse/load_warehouse.py
- warehouse/check_quality.py
- gate/handler.py
- gate/validate_sql.py
- gate/athena_client.py
- gate/audit.py
- notes/clean_notes.py
- notes/sentiment.py
- tests/my_attacks.jsonl

### Voke

- policy/build_role_views.py
- catalog/build_catalog.py
- catalog/metric_layer.py
- assistant/retrieval.py
- assistant/agent.py
- notes/topics.py
- notes/signals.py
- notes/publish_insights.py
- answer_questions.py
- analyze_notes.py
- evaluation/evaluate_dev.py

Voke owns both entry-point scripts.
Fahd provides cleaning and sentiment modules for analyze_notes.py.
Coordinate changes to shared files before editing.

## 3. Deployment names

- CloudFormation stack: askledger-e-dev
- S3 bucket: askledger-e-dev-<account-id>-<region>
- Curated database: askledger_e_curated
- Teller database: askledger_e_teller
- Analyst database: askledger_e_analyst
- Compliance database: askledger_e_compliance
- Athena workgroup: askledger-e-dev
- Gate Lambda: askledger-e-sql-gate-dev
- API Gateway: askledger-e-api-dev
- Audit table: askledger-e-audit-dev

Generate account and region values during deployment.
Use the supplied LabRole in Learner Lab.

## 4. Gate API

The professor's Starter_Kit/README_STARTER.md defines the API.

Method: POST to the configured GATE_URL
Header: x-api-key containing the configured GATE_API_KEY

Request example:

```json
{
  "role": "teller",
  "sql": "SELECT branch_id, branch_name FROM branches WHERE is_current = 1",
  "question_id": "q001"
}
```

Response example, showing format only:

```json
{
  "status": "ok",
  "reason": "allowed",
  "columns": ["branch_id", "branch_name"],
  "rows": [],
  "bytes_scanned": 0
}
```

Real execution must return actual results and scan counts.

Statuses:

- ok: validation passed and execution succeeded.
- blocked: the gate refused the SQL.
- error: validation passed but execution failed.

For these statuses, use HTTP 200.
A missing API key returns HTTP 401 or 403.

Record every allowed or blocked gate call in the audit log.
All data-query tools, including sampling, must use the gate.

## 5. Configuration and permissions

Environment variable names:

- GATE_URL
- GATE_API_KEY

Never put actual API keys or AWS credentials in this file or Git.
Refresh configuration after redeployment.

Use group_H/catalog/roles.yaml as the permission source.
Default deny; maximum 1,000 returned rows.

- Teller is branch 9, Fairmont.
- Teller cannot read transactions or note_insights.
- Analyst cannot read denied member PII or staff names/pay.
- Compliance can access the listed advisor-notes table.
- The model cannot widen the configured role or branch scope.

## 6. Warehouse and business definitions

Keep supplied warehouse table names unchanged.

Use metrics.yaml and glossary.csv as authoritative definitions
when they disagree with the older data dictionary.

- As-of date: 2026-11-01.
- Fiscal year starts April 1.
- Last complete fiscal quarter: July–September 2026, Q2 FY2027.
- Apply the specified CAD conversion rules.
- accounts.balance is a stale legacy dollar column.
- Use balance_cents / 100 for the official balance definition,
  with currency conversion where required.

Do not use gold answers as runtime answer lookups.

## 7. Handoff files

### Fahd → Voke

artifacts/warehouse_manifest.json

Contains the actual Glue database, table names, column names/types
and S3 locations.

artifacts/notes_cleaned.jsonl

One JSON object per original input note, using these fields:

- note_id: string
- canonical_note_id: string identifying its deduplicated note
- member_key: string
- branch_id: integer
- note_date: ISO date string, YYYY-MM-DD
- channel: string
- author_role: string
- text_clean: string with personal data removed
- sentiment: negative, neutral or positive

Preserve original IDs for scorer coverage.
Publish one note_insights row per canonical note.
Agree any missing-value handling before integration.

### Voke → Fahd

artifacts/role_manifest.json

Contains role database names and generated permissions derived
from roles.yaml.

artifacts/schema_catalog.json

Contains the generated schema catalogue used by retrieval.

Exchange a small sample and agree the JSON structure of each
manifest before implementing its producer and consumer.

## 8. Notes tables and outputs

Required tables:

advisor_notes(
  note_id, member_key, branch_id, note_date,
  channel, author_role, note_text
)

note_insights(
  note_id, member_key, branch_id, note_date, channel,
  sentiment, fee_dispute, fraud_concern,
  financial_hardship, attrition_risk
)

Map input date to note_date and input text to note_text.
The four Athena signal columns use 0 or 1.
Add topic information as needed without removing required columns.
Publish topic_terms; expose tables only as permitted by policy.
Do not include raw note text in note_insights.

Required runner outputs:

- out/answers.jsonl
- out/traces/<question_id>.json
- out/notes_results.json

Use the starter example formats exactly.
Answer actions: answer, clarify or refuse.
Unanswerable requests use refuse.
Trace every gate call with tool run_sql and its returned status.

notes_results.json is keyed by original note ID.
Each entry contains text_clean, sentiment, numeric topic
and a signals list.

## 9. First integration meeting

Fahd brings:

- A small loaded warehouse and warehouse manifest.
- A deployed gate and privately shared connection details.
- One working query and its audit record.

Voke brings:

- Generated role views and role manifest.
- A small schema catalogue.
- An assistant that can call the agreed gate API.

Together:

1. Run one question through assistant → gate → Athena → answer.
2. Check returned rows, trace and audit record.
3. Test one forbidden query.
4. Test a request without the API key.
5. Record agreed interface changes in this file.

Until integration, Voke can use mock gate responses.
Fahd can test the gate directly with the supplied runner.