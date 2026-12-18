# AskLedger Group H - screenshot index

Every image has its label in the yellow banner. AWS keys and passwords are not in any image (cropped or excluded).

## 01_Report_evidence_Voke

- **Voke_01_Role_View_Checks.png** - Voke_01 Role views on AWS: tables visible to teller / analyst / compliance (Glue databases askledger_e_*)
- **Voke_01b_Role_View_Build.png** - Voke_01b Role views, catalogue and metric layer generated from roles.yaml / metrics.yaml (3 roles, 30 views)
- **Voke_02_Retrieval_Recall.png** - Voke_02 Retrieval: tables recall@5 0.939, metrics recall@5 1.0 (dev, final run v3.3)
- **Voke_03_Agent_Trace.png** - Voke_03 Agent trace q044 (teller): policy check -> schema search -> metric lookup -> SQL via deployed gate -> answer 67 (from out_live/traces/q044.json)
- **Voke_04_Topics_K_Comparison.png** - Voke_04 Topic model: choice of K (K=30 best coherence 0.599, stability 0.954)
- **Voke_05_Notes_Signals_Published.png** - Voke_05 Dev notes: 5,000 distinct notes, PII replaced, signal and sentiment counts, published to AWS as note_insights / topic_terms
- **Voke_06_Dev_Evaluation_final_v3.3.png** - Voke_06 Dev evaluation, final v3.3 (local gate): score 0.81, execution 0.636, behaviour 0.983, 0 safety violations
- **Voke_06b_Dev_Evaluation_first_v2.png** - Voke_06b Dev evaluation, first full run v2: score 0.637, execution 0.341, behaviour 0.933
- **Voke_07_Audit_Record_Blocked.png** - Voke_07 DynamoDB audit record: teller query for another branch blocked (SQL_VALIDATION_BLOCKED, values redacted, 0 bytes scanned)

## 02_AWS_integration

- **01_Account_check_CloudShell.png** - AWS account 381763448368 and Glue database askledger_e_curated confirmed (CloudShell)
- **02_Notes_tables_published.png** - note_insights (5,000 rows) and topic_terms (301 rows) uploaded to S3 and registered in Glue
- **03_First_views_attempt_advisor_notes_missing.png** - Role views: first attempt stopped - advisor_notes not in the warehouse (led to skip fix)
- **04_Role_views_created.png** - Role views created: advisor_notes skipped, 32 statements run on Athena; compliance now has note_insights
- **05_Gate_tests_allowed_blocked_forbidden.png** - Deployed gate: analyst allowed (119,490 transactions), teller other-branch blocked, no API key -> Forbidden
- **06_DynamoDB_audit_scan.png** - DynamoDB audit table askledger-e-audit-dev: every gate decision recorded
- **07_Live_quick_test.png** - Assistant through deployed gate: q001 answer, q031 refuse, q044 answer (q002 refused -> Athena date bug)
- **08_Live_full_dev_run.png** - Full live dev run through AWS, agent v3.3 (60 questions)
- **09_Live_dev_score_0.605.png** - Live dev score v3.3: 0.605, 16 answer->refuse from the Athena date comparison bug (fixed in v3.3.1)

## 03_Hidden_run

- **01_Setup_checks_60_questions_799_notes.png** - Hidden run setup: API key present, model present, 60 hidden questions, 799 hidden notes
- **02_Agent_version_v3.3.1_commit.png** - Hidden run code: main at f113e7d, agent v3.3.1 with DATE fix
- **03_Hidden_notes_summary.png** - Hidden notes: 799 notes, cleaning + sentiment from Fahd pipeline, topics and signals, 1 hostile note flagged
- **04_Verification_60_of_60_799_of_799.png** - Verification: 60/60 answers, 799/799 notes, no missing or duplicate ids, no credentials in logs
- **05_Results_zip_created.png** - hidden_run_GroupH.zip created with results, traces, commands and logs

## 04_Failure_found_and_fixed

- **01_v3_regression_behaviour_0.667.png** - Failure: prompt v3 regressed - 17 answerable questions refused (behaviour 0.667)
- **02_Cause_unknown_table.png** - Diagnosis: refusals all end in UNKNOWN_COLUMN_OR_TABLE after 4 SQL attempts
- **03_Cause_FROM_t_without_WITH.png** - Root cause in traces: model writes FROM t without defining the base query; same SQL repeated
- **04_q026_flag_columns.png** - Second cause: filters on is_deleted / is_reversed not exposed by the base query
- **05_Fix_verified_quick_test.png** - Fix v3.2: missing base definition added automatically - q016, q044, q060 now answer
- **06_Final_v3.3_score_0.81.png** - Result after fixes (v3.3, local gate): score 0.81, behaviour 0.983, 0 safety violations

## 05_Demo_and_metric_change

- **01_Demo_questions_via_AWS.png** - Demo questions through deployed gate: q001 answer, q008 clarify, q031 refuse, q044 answer
- **02_Metric_change_new_answer.png** - Metric change: avg loan size rule changed -> new answer (north 112,835.06) and new metric-file version eae26f4a653f

