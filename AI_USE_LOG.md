# AskLedger Group H — AI usage log

| Date | Tool | Purpose | Output used | Validation method |
|---|---|---|---|---|
| 2026-11-28 | Claude | Voke — Summarise the brief. plan the work | Plan, later replaced by the team guides | Read against the brief |
| 2026-12-17 | Claude | Voke — Role views, catalogue, metric layer builders | policy/, catalog/ | 30 planned views. Voke reported 29 deployed statements and one skipped source. Earlier gold-check counts differ across documents. |
| 2026-12-17 | Claude | Voke — Retrieval, policy checks, agent, runners, evaluation | assistant/, answer_questions.py, evaluation/ | recall@5 0.939/1.0. 16/16 policy checks. dev runs v2 0.637 and v3.3 0.81, 0 violations |
| 2026-12-17 | Claude | Voke — Topics, signals, publication, notes study | notes/topics.py, signals.py, publish_insights.py | score_notes: 0 leaks, signals F1 1.00 (optimistic). K study. topic quality of Fahd's settings |
| 2026-12-17 | Claude | Voke — Draft the technical report on the template | Report text and figures | Every number traced to a generated file. reviewed by the team |
| 2026-12-11 | ChatGPT | Fahd — plan responsibilities and integration | Team task guides and interface agreement | Compared the handoff fields with the notes pipeline and revised paths after the Group H correction. |
| 2026-12-16 | ChatGPT | Fahd — build warehouse checks and conversion scripts | Python code for CSV counts, Parquet conversion and Glue definitions | Reran on Group H. All ten source counts matched. Transactions went from 119,788 to 119,490. |
| 2026-12-17 | ChatGPT | Fahd — correct the data pack and profile quality | Source path changes, quality checks and findings | Verified ten Glue schemas and selected Athena counts. Recorded 88/89 checks and two invalid assignment intervals. |
| 2026-12-17 | ChatGPT | Fahd — implement SQL restrictions | Validator, test runner and extra test cases | Matched 45 official role decisions and 23 additional cases locally. |
| 2026-12-17 | ChatGPT | Fahd — implement and troubleshoot the deployed gate | Lambda handler, Athena client, audit code and API checks | Invoked Lambda and API Gateway. The live Group H teller test returned no rows and a matching DynamoDB block record. |
| 2026-12-17 | ChatGPT | Fahd — automate infrastructure | CloudFormation, parameters, packaging, deployment and teardown scripts | Checked shell syntax, linted the template and updated the lab stack. Tested teardown preview only. |
| 2026-12-17 | ChatGPT | Fahd — configure monitoring | Alarm and notification configuration and verification commands | Checked two alarms and their SNS actions. Delivery was untested. |
| 2026-12-17 | ChatGPT | Fahd — clean and link notes | Redaction, duplicate mapping and three preprocessing settings | Checked all 5,100 IDs, 5,000 canonical notes, residual patterns and negation. Recorded the 450 versus 424 phone-count discrepancy. |
| 2026-12-17 | ChatGPT | Fahd — train and evaluate sentiment | Word-list baseline, TF-IDF classifier, saved split and error analysis | Checked 120/121 correct on the development holdout. Reloaded the model and reproduced all 5,100 predictions. |
| 2026-12-17 | ChatGPT | Fahd — prepare Voke’s handoff | Export code, interface contract and handoff guide | Checked required fields, key types, valid labels and duplicate consistency. |
| 2026-12-17 | ChatGPT | Fahd — document setup and reproduction | README.md and REPRODUCE.md drafts | Compared with terminal runs and checked Git changes. Full clean deployment remains unverified. |
| 2026-12-17 | ChatGPT | Fahd — explain the platform and results | Report sections, architecture diagram and slides 1–3 | Compared figures with Group H results and distinguished local tests from live AWS checks. |
| 2026-12-17 | ChatGPT | Fahd — capture evidence | Terminal commands for screenshots 01–08 | Matched the same question ID and audit ID across the live response and database record. Screenshots committed in ea91548. |
| 2026-12-17 | ChatGPT | Fahd — consolidate project records | AI_USE_LOG.md and DECISIONS.md drafts | Compared with the brief, team Appendix A and terminal results. Team review of dates and coverage pending. |
| 2026-12-17 | ChatGPT | Fahd — integrate both branches and verify notes | Merge checks and development scoring commands | Merge 8fa3e73. All 600 labels scored, sentiment macro-F1 0.997, zero detected contact or name leaks. |
| 2026-12-17 | ChatGPT | Fahd — correct the Athena exchange-rate date literal | assistant/agent.py and commit 839215a | Python compilation and 68 local SQL checks passed. The live blocked request matched its audit record. A successful live date comparison still needs confirmation. |
| 2026-12-17 | ChatGPT | Fahd — update the shared documentation and plan execution | Four Markdown files and proposed one-time procedure | Checked against terminal output and Voke’s runbook. The proposed hidden procedure has not been verified end to end. |
