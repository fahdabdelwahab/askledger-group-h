# AskLedger • Group H

AskLedger answers banking questions for the fictional Fenwick-Alder Credit Union. A teller at Fairmont can ask about branch 9. If the teller requests accounts at branch 1, the SQL gate blocks the request and records the decision in DynamoDB.

## How it works

1. The warehouse pipeline converts ten Group H CSV tables into Parquet for S3, Glue and Athena. It removes exact transaction duplicates and preserves history, reversals and soft deletes.
2. The runner supplies the role. The assistant retrieves business rules and can clarify or refuse a request. SQL goes through API Gateway and Lambda before Athena queries role views.
3. The notes pipeline masks personal details, links duplicates and predicts sentiment. It adds topics and four signals for queries about customer concerns.

Fahd Ibrahim Abdelwahab built the warehouse, infrastructure, SQL gate, audit checks, cleaning and sentiment pipeline. Voke Akatugba built the role views, catalogue, assistant, topics, signals, publication and evaluation runners.

## Development results

| Check | Result |
|---|---|
| Transactions | 119,788 raw rows, 119,490 after removing 298 duplicates |
| Warehouse quality | 88/89 checks passed. Two historical branch assignments have reversed dates. |
| Local SQL validation | 45 official and 23 additional cases passed |
| Live gate | Analyst count returned 119,490. Cross-branch access was blocked and logged. A request without a key was rejected. |
| Assistant v3.3, 60 development questions | 0.810 locally and 0.605 through AWS, with zero reported safety violations in both runs |
| Notes | 5,100 IDs, 5,000 distinct notes |
| Sentiment macro-F1 | 0.9927 on 121 held-out examples. The score across all 600 development labels was 0.997 and includes training examples. |
| Four signals | Each scored 1.00 F1 on development data. Development examples informed the rules. |
| Privacy checks | No contact or name leaks detected in 600 scored notes |

The live score predates the date correction in commit `839215a`. A new live score has yet to be confirmed. These results cover development data only.

## Start here

- [Reproduction guide](REPRODUCE.md) covers setup, deployment, development checks and submission outputs.
- [Design decisions](DECISIONS.md) explains the business rules and known limitations.
- [AI usage log](AI_USE_LOG.md) records both contributors’ use of AI.
- [Warehouse findings](docs/WAREHOUSE_QUALITY_FINDINGS.md) and [screenshots](docs/screenshots/) document the checks.

Use `group_H/` for all inputs. The existing AWS identifiers retain `askledger-e` and `askledger_e` so the shared connections keep working. Keep credentials, API keys and private connection files out of Git and the submission ZIP.
