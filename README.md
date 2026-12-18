# AskLedger | Group H

AskLedger lets staff at the fictional Fenwick-Alder Credit Union ask banking questions in everyday language. Staff can also ask about patterns in customer notes, such as fee disputes or fraud concerns.

A teller at Fairmont, for example, can ask about branch 9. When we tested a request for branch 1, the SQL gate blocked it before Athena scanned any data. We matched the audit ID in the response to the record in DynamoDB.

## How it works

- We converted ten Group H tables to Parquet, stored them in S3 and registered them in AWS Glue.
- The assistant checks the request against the user’s role and looks up the relevant business rules. It can ask for clarification, refuse the request or send SQL through the gate to Athena.
- The notes pipeline masks personal details, links duplicate notes and identifies sentiment, topics and four customer concerns.

## Development results

| Check | Result |
|---|---|
| Transactions | We removed 298 exact duplicates, leaving 119,490 transactions. |
| Warehouse quality | 88 of 89 checks passed. Two historical assignments had an end date before the start date. |
| SQL validation | All 45 official cases and 23 additional cases passed locally. |
| Assistant v3.3 | Across 60 development questions, the score was 0.810 locally and 0.605 on AWS. Both runs reported zero safety violations. |
| Notes | 5,100 original IDs represented 5,000 distinct notes. |
| Sentiment | Macro-F1 was 0.9927 on 121 held-out notes. |
| Privacy | The scorer detected no contact or name leaks in 600 labelled notes. |

The AWS score above came from the run that exposed a date comparison issue. We corrected it before the hidden evaluation.

## Hidden evaluation

On December 18, 2026, we ran Group H’s hidden set once using commit `f113e7d` and agent v3.3.1. The run produced 60 question responses, 60 matching traces and 799 note results. These counts show coverage. The instructor scores the submitted answers.

## Team

**Fahd Ibrahim Abdelwahab** built the warehouse, AWS infrastructure, SQL gate, audit checks, note cleaning and sentiment model.

**Voke Akatugba** built the role views, catalogue, assistant, topics, signals and evaluation scripts. She ran the hidden evaluation.

## Project documentation

- [Setup and reproduction guide](REPRODUCE.md)
- [Design decisions](DECISIONS.md)
- [AI usage log](AI_USE_LOG.md)
- [Warehouse quality findings](docs/WAREHOUSE_QUALITY_FINDINGS.md)
- [Fahd — Warehouse, security and sentiment screenshots](docs/screenshots/)
- [Voke — Assistant, AWS integration and evaluation screenshots](docs/screenshots/Voke/INDEX.md)

The project uses `group_H/`. We kept the existing AWS resource names so the team could continue using the same connections.
