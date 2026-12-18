# Hidden run (once), Group H
Commands exactly as run, from the repository root:
1. answer_questions.py --questions hidden/hidden_questions.jsonl --gate-url $GATE_URL --out out_hidden
2. notes/clean_notes.py --input hidden/hidden_notes.jsonl --setting minimal --out out_hidden_notes/hidden_cleaned.jsonl
3. notes/sentiment.py --input out_hidden_notes/hidden_cleaned.jsonl --out out_hidden_notes/hidden_cleaned_sentiment.jsonl
4. analyze_notes.py --notes hidden/hidden_notes.jsonl --cleaned out_hidden_notes/hidden_cleaned_sentiment.jsonl --out out_hidden_notes
Model: qwen2.5-coder:7b via Ollama. Gate: deployed askledger-e-api-dev (POST /sql).
Logs: logs/hidden_questions.log, logs/hidden_notes.log. Traces: out_hidden/traces/.
Agent: PROMPT_VERSION = "v3.3.1-2026-12-17-athena-date"
Commit: f113e7d
c5296e5bfce212a564884f02e9756bad152d5240f92706584cf31ecdacc0e99f  hidden_answers.jsonl
6c338bc3b8baf94f05ac7086c406326645a8902ed6a2d48556f59bfb11d93a34  hidden_notes_results.json
questions 60 | answers 60 | missing [] | duplicates 0
notes 799 | results 799 | missing []
