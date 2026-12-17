# Voke's components: how to build, run and check them (paste into README.md / REPRODUCE.md after merging main)

All commands run from the repo root. Python 3.9+; `pip install duckdb sqlglot scikit-learn pandas pyarrow pyyaml boto3`.

## 1. Policy, catalogue, metric layer (R2, R3) — one rebuild

```bash
python3 policy/build_role_views.py            # -> artifacts/role_manifest.json (to Fahd's gate) + artifacts/role_views.sql
python3 catalog/build_catalog.py              # -> artifacts/schema_catalog.json (to Fahd; read by retrieval)
python3 catalog/metric_layer.py               # -> artifacts/metric_layer.json
# on AWS, after Fahd's stack is up (creates/updates the 30 views in askledger_e_teller / _analyst / _compliance):
ATHENA_WORKGROUP=askledger-e-dev python3 policy/build_role_views.py --athena
```
Tables and columns come from `artifacts/warehouse_manifest.json` (Fahd) when merged, else from the CSV headers
(`catalog/schema_source.py`). Live change: edit roles.yaml / metrics.yaml / glossary.csv / data_dictionary.csv,
rerun the three commands (+ `--athena`); the next answer uses the new files (versions are in every trace).

## 2. Notes: topics, signals, note_insights (R12-R14) and analyze_notes.py (R15)

```bash
# dev: fits and saves the topic and interim sentiment models, publishes note_insights + topic_terms
python3 analyze_notes.py --notes group_H/notes/notes_dev.jsonl --dev-labels group_H/gold/dev_note_labels.json --out out/ --publish
python3 Starter_Kit/score_notes.py --key group_H/gold/dev_note_labels.json --results out/notes_results.json
# publish to AWS (Glue tables in askledger_e_curated), then rebuild the views so analyst/compliance see note_insights
python3 analyze_notes.py --notes group_H/notes/notes_dev.jsonl --dev-labels group_H/gold/dev_note_labels.json \
        --out out/ --publish --bucket "$ASKLEDGER_BUCKET" --athena
ATHENA_WORKGROUP=askledger-e-dev python3 policy/build_role_views.py --athena
# hidden notes (no labels; uses the saved models; never fits on hidden notes)
python3 analyze_notes.py --notes hidden_notes.jsonl --out out_hidden/ && cp out_hidden/notes_results.json hidden_notes_results.json
# topic K comparison + three preprocessing settings (evidence for the report)
python3 evaluation/notes_study.py             # -> evaluation/results/notes_study.md
```
Cleaning and sentiment are Fahd's: when `artifacts/notes_cleaned.jsonl` (or `--cleaned FILE`) covers the notes,
its `text_clean`, `canonical_note_id` and `sentiment` are used; until then the interim modules
`notes/interim_clean.py` and `notes/interim_sentiment.py` run.

## 3. Assistant (R4, R7, R8) and answer_questions.py (R15)

Model, from configuration only:
```bash
export LLM_PROVIDER=ollama LLM_MODEL=qwen2.5-coder:7b        # or llama3.2:3b on a small laptop
# or: export LLM_PROVIDER=bedrock BEDROCK_MODEL_ID=... AWS_REGION=... PRICE_PER_1K_TOKENS=...
```
```bash
# local first: mock gate over DuckDB (no AWS needed)
python3 answer_questions.py --questions group_H/gold/dev_questions.json --mock-gate --out out_local/ --only q003,q010,q005
# real run through Fahd's gate
export GATE_URL=... GATE_API_KEY=...                         # from Fahd after each redeploy; never commit them
python3 answer_questions.py --questions group_H/gold/dev_questions.json --gate-url "$GATE_URL" --out out/
python3 Starter_Kit/score_sql.py --questions group_H/gold/dev_questions.json --answers out/answers.jsonl --traces out/traces
python3 evaluation/evaluate_dev.py --out out/                # -> evaluation/results/dev_evaluation.md (+ .json)
# hidden questions: same runner, then rename
python3 answer_questions.py --questions hidden_questions.jsonl --gate-url "$GATE_URL" --out out_hidden/
cp out_hidden/answers.jsonl hidden_answers.jsonl            # keep out_hidden/traces/
```

## 4. Checks that need no model

```bash
python3 evaluation/check_gold_data.py        # gold SQL inside each role's views (local DuckDB): 33/33 match
python3 evaluation/plumbing_test.py          # whole pipeline + unchanged scorer with a gold-replay stand-in model (test only)
GATE_API_KEY=dev python3 evaluation/mock_gate.py --port 8787   # mock gate over HTTP, same contract as Fahd's
```

## Files (ownership per INTERFACE_CONTRACT.md)

| File | What |
|---|---|
| policy/build_role_views.py | views + role_manifest.json from roles.yaml |
| catalog/schema_source.py | table/column source (warehouse manifest or CSV headers) |
| catalog/build_catalog.py, catalog/metric_layer.py, catalog/metric_synonyms.yaml | catalogue, metric layer |
| catalog/not_in_warehouse.yaml | documented data gaps (used to refuse unanswerable questions) |
| assistant/retrieval.py, assistant/policy_checks.py, assistant/agent.py | retrieval, pre-SQL checks, bounded loop |
| notes/topics.py, notes/topic_names.yaml, notes/signals.py, notes/publish_insights.py | topics, signals, publishing |
| notes/interim_clean.py, notes/interim_sentiment.py | interim until Fahd's clean_notes.py / sentiment.py |
| answer_questions.py, analyze_notes.py | the two required runners |
| evaluation/evaluate_dev.py, evaluation/notes_study.py, evaluation/check_gold_data.py | evaluation |
| evaluation/local_warehouse.py, evaluation/mock_gate.py, evaluation/mock_gate_validator.py, evaluation/plumbing_test.py | local test doubles |

## Integration with Fahd's main (Group H, AWS names askledger_e_*)

1. `git pull origin main` on your branch, then unzip voke_files_groupH.zip at the repo root (only Voke-owned files).
2. Rebuild against Fahd's `artifacts/warehouse_manifest.json`: `python3 policy/build_role_views.py && python3 catalog/build_catalog.py && python3 catalog/metric_layer.py`
3. Give Fahd `artifacts/role_manifest.json` (gate policy) and, while his Learner Lab is active, deploy the views:
   `ATHENA_WORKGROUP=askledger-e-dev python3 policy/build_role_views.py --athena`
4. Notes with Fahd's cleaning + sentiment (artifacts/notes_cleaned.jsonl is picked up automatically):
   `python3 analyze_notes.py --notes group_H/notes/notes_dev.jsonl --dev-labels group_H/gold/dev_note_labels.json --out out/ --publish --bucket <bucket> --athena`
   then rerun step 3 so analyst/compliance see note_insights.
5. Real run: `GATE_URL=... GATE_API_KEY=... python3 answer_questions.py --questions group_H/gold/dev_questions.json --gate-url "$GATE_URL" --out out/`
