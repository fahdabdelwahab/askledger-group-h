# AskLedger Group H — Design decisions

## Warehouse and AWS

| Decision | Alternative | Reason |
|---|---|---|
| Keep the existing AWS names | Recreate the stack under new names | We kept the team’s connections working and checked the Group H data against ten Glue schemas and selected Athena counts. |
| Use CloudFormation and parameter files | Configure services manually | The template records the setup. The lab uses its existing execution role. |
| Keep the original CSVs and query Parquet | Query CSV files directly | We can trace a result back to the source while Athena reads only the columns it needs. |
| Remove exact transaction duplicates | Drop every row excluded by any metric | We removed 298 duplicate rows. We kept history, reversals and deletion flags because each metric has its own rules. |
| Keep two invalid historical assignments for review | Swap the dates automatically | We could see the dates were reversed but could not determine the intended dates. |

When definitions conflict, we follow `metrics.yaml` and `glossary.csv` as directed by the Group H team card. The fiscal year starts in April. We use the transaction date for transaction exchange rates and the reporting date for balances when the metric requires it.

## Access and assistant

| Decision | Alternative | Reason |
|---|---|---|
| Set the role in the runner and build views from `roles.yaml` | Let the model choose permissions | The application supplies the role. The API key alone cannot identify a user’s role. |
| Check each query in Lambda | Let the model query Athena directly | The gate checks read-only SQL, tables, columns and branch access. Results are capped at 1,000 rows and the workgroup has a 100 MiB scan limit. |
| Save decisions in DynamoDB | Keep only terminal output | We can match the audit ID, question ID, role and decision after a request. |
| Retrieve business rules and reuse base queries | Generate every calculation from scratch | This keeps common rules in one place. The assistant can ask for clarification or refuse a request before querying. |

We published `note_insights` and `topic_terms` to `askledger_e_curated`. The role-view builder generated 30 planned views and executed 32 SQL statements in Athena. It skipped the planned view for `advisor_notes` because the source table was missing.

An analyst query returned 119,490 transactions. The gate blocked a teller’s cross-branch request and rejected a request without an API key.

## Notes and evaluation

| Decision | Alternative | Reason |
|---|---|---|
| Mask personal details and keep negation | Remove common words indiscriminately | Removing “no” can reverse the meaning of a fraud concern. |
| Keep every original ID and link duplicates | Delete repeated notes | We needed 5,100 development IDs for scoring and 5,000 distinct notes for aggregation. |
| Use minimal cleaning | Lowercase or tokenize the text | All three settings scored 0.9780 validation macro-F1. Minimal cleaning kept more of the original wording. |
| Use TF-IDF with logistic regression | Use a word list | On the development holdout, macro-F1 was 0.9927 versus 0.5223 for the word list. |
| Use 30 NMF topics and four separate signal rules | Infer every signal from a topic | A note can discuss a concern while denying it or describing a past event. |

The sentiment score across all 600 development labels was 0.997. That set included training examples, so we use the 121-note holdout to report model performance. Each signal scored 1.00 F1 on development data. Those examples helped shape the rules, so performance on new wording may differ.

## What changed before the hidden run

The live v3.3 development run refused 16 answerable questions. Its traces showed that Athena rejected a comparison between a date and text. We changed the exchange-rate filter to `rate_date = DATE '2026-11-01'` and labelled the agent v3.3.1. The earlier live score of 0.605 belongs to v3.3.

We used the saved models and commit `f113e7d` for the one-time hidden evaluation. We kept the commands, logs and traces with the results.

## Limits

The privacy checks cover the patterns tested. We verified the teardown preview only. Full deletion, fresh stack creation, personal-account deployment and alarm delivery remain unverified.
