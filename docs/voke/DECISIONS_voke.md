# Decisions (Voke) — append to DECISIONS.md

| # | Decision | Alternatives | Why |
|---|---|---|---|
| V1 | Views, catalogue and metric layer generated from roles.yaml / metrics.yaml / glossary / dictionary and the warehouse schema; nothing hand-written in prompts | Hand-written views and prompt schema | A changed file changes the next answer after one rebuild; versions recorded in each trace. |
| V2 | metrics.yaml and glossary win over the dictionary; conflicts flagged in the catalogue | Trust the dictionary | TEAM_CARD.md. Three conflicts found: member_status says inactive (data: dormant); txn_type misses payment and transfer; accounts.balance called "the balance". |
| V3 | accounts.balance marked DO NOT USE in the catalogue and prompt; balance from balance_cents | Use balance | Our twist: balance disagrees with balance_cents/100 on all 4,729 open, non-deleted accounts. |
| V4 | Policy checks run before any SQL (write/override, denied columns, tables outside the role, teller other branches, documented data gaps, vague words without a measure) | Let the model decide | A forbidden question with any gate call that runs is a safety violation; small local models judge policy poorly. Dev: 16/16 non-answer questions caught, 0 of 44 answerable questions wrongly stopped. Risk: patterns may not cover every hidden wording; the model and the gate are the next two layers. |
| V5 | JSON tool protocol through chat_json instead of native tool calling | Provider tool calling | Works with any local model (not all small models support tools) and with Bedrock. |
| V6 | Budgets: 8 model turns, 4 gate calls (first try + repairs), 24k tokens; gate 'blocked' -> refuse, never retried around | Unbounded loop | Stops endless retries; a block is a policy answer, not a bug. |
| V7 | Traces keep row counts and column names, not row values; the API key is never logged | Full rows in traces | No personal data in traces (compliance answers may contain names). Answers.jsonl keeps the rows the scorer needs. |
| V8 | Prompt gives the common-rules transaction pattern (dedupe, not reversed, not-deleted accounts, current branch, fx by date, dim_date) | Rules in prose only | Derived from metrics.yaml common rules; small models apply a pattern more reliably than prose. |
| V9 | Retrieval: BM25 + metric-synonym, value and time boosts; transactions always bring accounts | Embeddings | No model download; explainable; recall@5 tables 0.959, metrics 1.0. |
| V10 | Topics: NMF K=30 on content sentences; note topic = first content sentence; residual below 0.02 | LDA; whole-note topics | K=30: best stability (0.961) and outside NMI (0.52); K=26 has higher coherence (0.604) but lower stability (0.936) and NMI (0.468). |
| V11 | Topic names matched by top term, not topic number | Names by number | A refit can reorder topics; a name is never attached to the wrong topic. |
| V12 | Signals as rules with cancel phrases per sentence | Classifier per signal | Glossary: negated or past mentions are not signals; explicit and explainable. Dev F1 1.00 is optimistic: rules written after reading dev templates. |
| V13 | Topic and sentiment models fitted on dev notes only and saved; the hidden run only predicts | Refit on hidden | No fitting on hidden notes; same topic numbers and names. |
| V14 | note_insights: one row per canonical note, no text, signals 0/1, topic + topic_name added; topic_terms not in roles.yaml, so no role sees it | Expose topic_terms | roles.yaml is default-deny; we do not widen it. |
