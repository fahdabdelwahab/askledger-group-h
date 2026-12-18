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

## Verification limits

The live AWS test confirmed a blocked cross-branch request and its audit record. An allowed request through deployed role views, fresh stack creation, actual teardown, personal-account deployment and alarm delivery still need separate evidence.
