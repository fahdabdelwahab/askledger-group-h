# AI-use log entries (Voke) — append to AI_USE_LOG.md / Appendix A

| Date | Who | Tool | What we asked | What we kept | How we checked it |
|---|---|---|---|---|---|
| 2026-11-28 | Voke | Claude | Summarise the brief; plan and split the work | Task plan (later replaced by Fahd's task guide) | Read against the brief |
| 2026-12-17 | Voke | Claude | Port the role-view, catalogue and metric-layer builders to Group E and the contract layout | policy/, catalog/ | 30 views; gold SQL in each role's views 33/33 match (evaluation/check_gold_data.py) |
| 2026-12-17 | Voke | Claude | Topics, signals, note_insights publishing, analyze_notes.py | notes/*, analyze_notes.py | score_notes.py: 0 leaks, signals P=R=1.00 on dev (optimistic), sentiment 0.995 (interim model); K study in evaluation/results/notes_study.md |
| 2026-12-17 | Voke | Claude | Retrieval, pre-SQL policy checks, bounded agent loop, answer_questions.py, evaluation runner | assistant/*, answer_questions.py, evaluation/* | recall@5 0.959 tables / 1.0 metrics; policy checks 16/16 with 0 false stops on dev; plumbing test with the unchanged scorer: 0 safety violations. Model run: *(fill in model, date, score)* |
