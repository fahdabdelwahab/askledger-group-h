# AskLedger Group H — AI usage log

We used Claude and ChatGPT to help plan the project, write and debug code, and prepare the report and demonstration. The tables below describe what we used and how we checked it.

## Voke Akatugba

| Date | Tool | Purpose | Output used | How we checked it |
|---|---|---|---|---|
| 2026-11-28 | Claude | Review the brief and divide the work | Initial project plan | Compared the plan with the brief and later team guides. |
| 2026-12-17 | Claude | Build role views and business definitions | Scripts in `policy/` and `catalog/` | Checked the generated views. The live build executed 32 SQL statements in Athena and skipped the missing `advisor_notes` source. |
| 2026-12-17 | Claude | Build retrieval, policy checks, the assistant and evaluation scripts | `assistant/`, `answer_questions.py` and `evaluation/` | All 16 policy checks passed. Recall at five was 0.939 for tables and 1.0 for metrics. Local development scores rose from 0.637 to 0.810 across revisions. |
| 2026-12-17 | Claude | Analyse notes and publish insights | Topic, signal and publication scripts | Compared topic settings and checked the notes scorer. Each signal scored 1.00 F1 on development examples that also informed the rules. |
| 2026-12-17 | Claude | Draft the technical report | Report text and figures | Compared the figures with generated results and reviewed the report as a team. |

## Fahd Ibrahim Abdelwahab

| Date | Tool | Purpose | Output used | How we checked it |
|---|---|---|---|---|
| 2026-12-11 | ChatGPT | Plan responsibilities and shared inputs | Task guides and interface agreement | Checked the handoff fields against the notes pipeline. |
| 2026-12-16 | ChatGPT | Load and check warehouse tables | CSV checks, Parquet conversion and Glue definitions | Repeated the checks on Group H. All ten source counts matched. |
| 2026-12-17 | ChatGPT | Switch to Group H and investigate data quality | Input paths, profiling code and findings | Checked Glue schemas and Athena counts. Two reversed intervals explained the failed quality check. |
| 2026-12-17 | ChatGPT | Restrict SQL access | Validator, test runner and extra cases | All 68 local cases passed. |
| 2026-12-17 | ChatGPT | Build and troubleshoot the live gate | Lambda, Athena, API and audit code | Matched the blocked teller request to its DynamoDB record. |
| 2026-12-17 | ChatGPT | Automate deployment and monitoring | CloudFormation, parameters, packaging, deployment, teardown and alarm checks | Linted the template, updated the stack, tested the teardown preview and checked two SNS alarm actions. Delivery was untested. |
| 2026-12-17 | ChatGPT | Clean and link notes | Masking rules, duplicate mapping and three cleaning settings | Checked all 5,100 IDs and 5,000 distinct notes. We measured 450 notes with phone redactions against a supplied count of 424. |
| 2026-12-17 | ChatGPT | Train and compare sentiment models | Baseline, classifier, split and error review | The classifier got 120 of 121 holdout examples right. Reloading the model reproduced all 5,100 predictions. |
| 2026-12-17 | ChatGPT | Prepare the notes handoff | Export code, interface contract and team guide | Checked field types, labels and agreement across duplicates. |
| 2026-12-17 | ChatGPT | Explain the system and record evidence | Report sections, diagram, slides 1–3, demo scripts and screenshot commands | Checked development figures and matched the question and audit IDs in the live demo. |
| 2026-12-17 | ChatGPT | Integrate both branches | Git checks and notes scoring commands | Checked merge `8fa3e73`. All 600 development labels were scored, with no detected contact or name leaks. |
| 2026-12-17 | ChatGPT | Correct the Athena date comparison | Exchange-rate filter in `assistant/agent.py` | Compiled the file and ran 68 local SQL checks. Those checks do not measure the live score. |
| 2026-12-17 | ChatGPT | Document setup and plan evaluation | README, reproduction guide, AI log and design decisions | Compared the drafts with the terminal output and team runbook. |
| 2026-12-18 | ChatGPT | Review the demonstration and submission evidence | Speaking notes, command examples and ZIP checks | Checked the recorded run metadata, 60 matching traces, 799 note results and both output checksums. |
| 2026-12-18 | ChatGPT | Revise project documentation | Four shared Markdown files and warehouse findings | Cross-checked counts and execution details against the saved reports, terminal output and Voke’s run record. |
