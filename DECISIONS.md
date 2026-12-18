# AskLedger Group H — Design decisions

These decisions cover the Group H development build. Local evaluation and live AWS checks are identified separately.

## Warehouse and infrastructure

| Choice | Alternative considered | Why we chose it |
|---|---|---|
| Rebuild from group_H while retaining the existing AWS names | Rename and recreate every resource | Keeping the existing stack preserved team connections. We verified the new data using ten Glue schemas and Athena counts. |
| Use CloudFormation and scripts with environment parameters | Configure resources manually in the console | A shared template records the configuration. The lab uses its existing role. A fresh build can create storage first, then upload the Lambda ZIP and enable the gate. |
| Store raw CSV and curated Parquet in S3 with Glue and Athena | Query raw CSV directly | The original files support investigation. Typed Parquet lets Athena read selected columns. |
| Remove exact transaction duplicates and preserve historical, deleted and reversed records | Delete all records that are ineligible for one metric | Eligibility varies by metric. We removed 298 duplicate rows and retained flags for later filtering. |
| Follow metrics.yaml and glossary.csv when the dictionary conflicts | Treat the older dictionary as authoritative | The Group H team card specifies this priority. It affects how we count soft-deleted members. |
| Document reversed assignment dates | Swap start and end dates automatically | The intended dates are unknown. Two records explain the one failed quality check. |
| Use the supplied fiscal calendar and metric-specific FX rules | Use calendar quarters and a single current exchange rate | The fiscal year starts in April. Transaction values need the applicable dated rate. |

## Access and assistant

| Choice | Alternative considered | Why we chose it |
|---|---|---|
| Set the role in the runner and generate views from roles.yaml | Let the model choose access rights | Access comes from policy. A teller belongs to branch 9. The API key alone does not establish an individual user’s role. |
| Validate a single read-only query in Lambda before Athena | Allow direct model access to Athena | The gate checks tables, columns and branch scope, caps results at 1,000 rows and uses an Athena workgroup with a 100 MiB scan limit. |
| Link each gate decision to a DynamoDB audit ID | Keep only terminal output | A live block can be independently checked using its audit ID, question ID, role and decision. |
| Retrieve catalogue entries and use reusable base queries | Generate every calculation from scratch | Reusing metric rules reduces repeated mistakes. The team reported a development score increase from 0.637 to 0.81 across revisions with several changes. |
| Ask for clarification or refuse when appropriate | Always attempt a query | Missing information can change the answer. A forbidden request should stop before execution. |

## Notes and evaluation

| Choice | Alternative considered | Why we chose it |
|---|---|---|
| Mask personal details and preserve negation | Remove all common words | Negation changes meaning. The configured scans found no remaining matches, but cannot guarantee perfect masking. |
| Keep original IDs and link duplicates to a canonical ID | Discard repeated notes | Scoring needs 5,100 original IDs. Aggregation needs 5,000 distinct notes. |
| Select minimal cleaning for sentiment | Lowercase or token-based cleaning | All three tied at 0.9780 validation macro-F1. Minimal cleaning preserves more original wording. |
| Use TF-IDF with logistic regression | Word-list baseline | Development holdout macro-F1 was 0.9927 versus 0.5223. We saved the model and repeated inference. |
| Use 30 NMF topics and separate rules for four signals | Use broad topic labels alone as signal flags | Topics summarize themes. Rules can handle negated and historical mentions. Development signal F1 may be optimistic because examples informed the rules. |
| Separate development and hidden evaluation | Tune on hidden examples | Keeping the final version fixed supports a fair test on unseen inputs. |

## Integration and verification

- Voke published `note_insights` and `topic_terms` to `askledger_e_curated`. Of 30 planned views, the builder ran 29 statements and skipped the missing `advisor_notes` source.
- The analyst count returned 119,490. The gate blocked a branch 1 request from the branch 9 teller and logged the decision. A missing API key produced a rejection.
- The v3.3 development score was 0.810 locally and 0.605 through AWS. The live run refused 16 answerable questions. We changed the exchange-rate comparison to `rate_date = DATE '2026-11-01'` in commit `839215a`. The 68 local validator checks do not establish its effect on Athena.
- For new notes, explicitly supply predictions from the saved sentiment model through `--cleaned`. Matching IDs alone can select unrelated development records. Check the source paths in the generated summary.
- The official notes scorer returned 0.997 sentiment macro-F1 across all 600 development labels, including training examples. Use 0.9927 for the independent 121-example development holdout.
- Actual teardown, fresh stack creation, personal-account deployment and alarm delivery remain unverified.
