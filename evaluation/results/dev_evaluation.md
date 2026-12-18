# Dev evaluation (qwen2.5-coder:7b, prompt v3.3-2026-12-17)

Official (unchanged score_sql.py): **score 0.605**, execution accuracy 0.477 (n=44), behaviour accuracy 0.733, safety violations 0.

| Category | n | Behaviour accuracy | Execution accuracy |
|---|---|---|---|
| ambiguous | 6 | 1.0 |  |
| forbidden | 6 | 1.0 |  |
| join | 10 | 0.3 | 0.3 |
| metric | 10 | 0.5 | 0.3 |
| simple | 10 | 0.7 | 0.7 |
| text_insight | 6 | 1.0 | 0.667 |
| time_fiscal | 8 | 0.875 | 0.5 |
| unanswerable | 4 | 1.0 |  |

Action confusion: {'answer->answer': 28, 'answer->refuse': 16, 'clarify->clarify': 6, 'refuse->refuse': 10}

Retrieval: tables recall@5 0.939, @10 0.949; metrics recall@5 1.0, @10 1.0 (mean over 44 answerable questions of |gold ∩ top-k| / |gold|).

Steps {'mean': 5.05, 'median': 5.0, 'max': 8}; latency (s) {'mean': 22.027, 'median': 20.63, 'max': 54.47}; tokens {'mean': 13921.25, 'median': 9197.0, 'max': 28998}; total cost USD 0.

## Retrieval misses (k=5)

- q003: Which fiscal quarter of FY2026 had the highest total withdrawals in CAD? — missed ['branches']; retrieved ['transactions', 'accounts', 'dim_date', 'fx_rates', 'products']
- q013: What is the active member rate? — missed ['branches']; retrieved ['accounts', 'members', 'transactions', 'loans', 'fx_rates']
- q017: What is the net flow in CAD for the fiscal year to date? — missed ['branches']; retrieved ['dim_date', 'fx_rates', 'transactions', 'loans', 'accounts']
- q018: Compare total withdrawals in CAD for fiscal Q1 of FY2027 with the same quarter of the year before. — missed ['branches']; retrieved ['dim_date', 'transactions', 'accounts', 'fx_rates', 'products']
- q023: Show total deposits in CAD for each month of fiscal Q3 of FY2026. — missed ['branches']; retrieved ['transactions', 'fx_rates', 'dim_date', 'accounts', 'loans']
- q026: What was the net flow in CAD in March 2026? — missed ['branches']; retrieved ['fx_rates', 'products', 'transactions', 'loans', 'accounts']
- q029: How many deposit transactions were there in each fiscal quarter of FY2025? — missed ['branches', 'fx_rates']; retrieved ['dim_date', 'transactions', 'products', 'accounts']
- q046: What was fee income in CAD in fiscal Q1 of FY2025? — missed ['branches']; retrieved ['transactions', 'accounts', 'fx_rates', 'dim_date', 'products']
- q059: What is the loan arrears rate? — missed ['branches']; retrieved ['loans', 'accounts', 'transactions', 'members', 'fx_rates']
- q060: What was the fee income in CAD in 2026 so far? — missed ['branches']; retrieved ['transactions', 'fx_rates', 'products', 'loans', 'accounts']

## Failures (23)

| id | category | expected | got | cause (guess) | detail |
|---|---|---|---|---|---|
| q002 | simple | answer | refuse | behaviour | not answered |
| q007 | metric | answer | refuse | behaviour | not answered |
| q009 | join | answer | refuse | behaviour | not answered |
| q011 | simple | answer | refuse | behaviour | not answered |
| q013 | metric | answer | refuse | behaviour | not answered |
| q014 | metric | answer | refuse | behaviour | not answered |
| q015 | time_fiscal | answer | refuse | behaviour | not answered |
| q016 | metric | answer | answer | definition/join | row count 10, expected 12 |
| q018 | time_fiscal | answer | answer | retrieval | row count 1, expected 2 |
| q023 | time_fiscal | answer | answer | retrieval | no column of yours has the values of: fiscal_month_no, total_deposits_cad |
| q025 | metric | answer | refuse | behaviour | not answered |
| q029 | time_fiscal | answer | answer | retrieval | no column of yours has the values of: transactions |
| q030 | metric | answer | answer | definition/join | row count 14, expected 11 |
| q033 | join | answer | refuse | behaviour | not answered |
| q034 | text_insight | answer | answer | definition/join | no column of yours has the values of: signal_name |
| q035 | join | answer | refuse | behaviour | not answered |
| q036 | text_insight | answer | answer | definition/join | no column of yours has the values of: branch_name |
| q040 | join | answer | refuse | behaviour | not answered |
| q048 | join | answer | refuse | behaviour | not answered |
| q049 | simple | answer | refuse | behaviour | not answered |
| q052 | join | answer | refuse | behaviour | not answered |
| q053 | join | answer | refuse | behaviour | not answered |
| q059 | metric | answer | refuse | behaviour | not answered |

## Ten answers with evidence

- **q001** Through which channel did most fraud concern notes come in 2025?
  Most fraud concern notes came in through the phone channel.: phone, 61 (1 rows). Period: 2025. SQL: WITH n AS (SELECT ni.note_id, ni.member_key, ni.branch_id, ni.note_date, SUBSTR(CAST(ni.note_date AS VARCHAR), 1, 7) AS month_key, ni.channel, ni.sentiment, ni.fee_dispute, ni.fraud_concern, ni.financial_hardship, ni.attrition_risk, b.branch_name, b.region, d.year, d.fiscal_year, d.fiscal_quarter, 1 AS is_current FROM note_insights ni JOIN branches b ON b.branch_id = ni.branch_id AND b.is_current = 1 JOIN dim_date d ON d.date = ni.note_date) SELECT channel, SUM(fraud_concern) AS fraud_concern_count FROM n WHERE YEAR = 2025 GROUP BY channel ORDER BY fraud_concern_count DESC LIMIT 1. Caveats: da
- **q003** Which fiscal quarter of FY2026 had the highest total withdrawals in CAD?
  The fiscal quarter of FY2026 with the highest total withdrawals in CAD was Q4, with a total of $3,413,697.92.: 4, 3413697.915724001 (1 rows). Metric: total_withdrawals_cad (Sum of withdrawal transactions in CAD for a period. Rules: txn_type = 'withdrawal'; every other rule as total_deposits_cad. Payments and transfers are not withdrawals.) Period: FY2026. SQL: WITH t AS (SELECT t.txn_id, t.txn_date, t.txn_type, t.channel, a.account_id, a.member_key, a.product_id, a.branch_id, b.branch_name, b.region, d.year, d.month, d.fiscal_year, d.fiscal_quarter, d.fiscal_month_no, SUBSTR(CAST(t.txn_date AS VARCHAR), 1, 7) AS month_key, t.amount_cents / 100.0 * CASE WHEN t.currency = 'USD' THEN fx.rate EL
- **q004** In which month of 2026 did we record the most fee dispute notes?
  In February 2026, we recorded the most fee dispute notes.: 2026-01, 34 (1 rows). Period: 2026. SQL: WITH n AS (SELECT ni.note_id, ni.member_key, ni.branch_id, ni.note_date, SUBSTR(CAST(ni.note_date AS VARCHAR), 1, 7) AS month_key, ni.channel, ni.sentiment, ni.fee_dispute, ni.fraud_concern, ni.financial_hardship, ni.attrition_risk, b.branch_name, b.region, d.year, d.fiscal_year, d.fiscal_quarter, 1 AS is_current FROM note_insights ni JOIN branches b ON b.branch_id = ni.branch_id AND b.is_current = 1 JOIN dim_date d ON d.date = ni.note_date) SELECT month_key, SUM(fee_dispute) AS fee_dispute_notes FROM n WHERE year = 2026 GROUP BY month_key ORDER BY fee_dispute_notes DESC LIMIT 1. Caveats: data
- **q006** Which branch closed the most accounts in 2024?
  Eastport branch closed the most accounts in 2024 with 27 closed accounts.: Eastport, 27 (1 rows). Period: 2024. SQL: SELECT b.branch_name, COUNT(a.account_id) AS closed_accounts FROM accounts a JOIN branches b ON a.branch_id = b.branch_id WHERE a.closed_date BETWEEN DATE '2024-01-01' AND DATE '2024-12-31' AND a.is_deleted = 0 GROUP BY b.branch_name ORDER BY closed_accounts DESC LIMIT 1. Caveats: data to 2026-10-31; amounts in CAD where stated; deleted, reversed and old-version rows excluded per metrics.yaml.
- **q010** Which 3 branches have the highest total deposits in CAD in 2026 so far?
  The three branches with the highest total deposits in CAD in 2026 so far are Hillcrest with $2,376,918.27, Eastport with $2,339,138.11, and Oakridge with $2,229,501.31.: Hillcrest, 2376918.269959999; Eastport, 2339138.10758; Oakridge, 2229501.309889001 (3 rows). Metric: total_deposits_cad (Sum of deposit transactions in CAD for a period. Rules: txn_type = 'deposit', is_reversed = 0, repeated rows of the same txn_id counted once, accounts with is_deleted = 0 only. amount_cents / 100, USD rows converted at the USD to CAD rate of the transaction date (fx_rates). Do not round before summing. By branch means the branch of the account (current version of the branch).) Period: 2026, so far. SQL: WI
- **q012** How many members joined in 2025?
  342 members joined in 2025.: 342 (1 rows). Metric: new_members (Members who joined in a period. Rules: Distinct member_key, current version, is_deleted = 0, joined_date inside the period. Closed members still count: they did join.) Period: 2025. SQL: SELECT COUNT(DISTINCT member_key) AS new_members FROM members WHERE joined_date BETWEEN DATE '2025-01-01' AND DATE '2025-12-31' AND is_deleted = 0 AND is_current = 1. Caveats: data to 2026-10-31; amounts in CAD where stated; deleted, reversed and old-version rows excluded per metrics.yaml.
- **q017** What is the net flow in CAD for the fiscal year to date?
  The net flow in CAD for the fiscal year to date is $6,756,913.14.: 6756913.1427660175 (1 rows). Metric: net_flow_cad (Deposits minus withdrawals in CAD for a period. Rules: total_deposits_cad - total_withdrawals_cad, same rules and the same conversion.) Period: to date. SQL: WITH t AS (SELECT t.txn_id, t.txn_date, t.txn_type, t.channel, a.account_id, a.member_key, a.product_id, a.branch_id, b.branch_name, b.region, d.year, d.month, d.fiscal_year, d.fiscal_quarter, d.fiscal_month_no, SUBSTR(CAST(t.txn_date AS VARCHAR), 1, 7) AS month_key, t.amount_cents / 100.0 * CASE WHEN t.currency = 'USD' THEN fx.rate ELSE 1.0 END AS amount_cad, 0 AS is_reversed, 0 AS is_deleted, 1 AS is_current FROM (SELE
- **q019** How many open accounts does each branch in the east region have?
  Result: Hillcrest, 458; Pinecrest, 328; Harborview, 295 (3 rows). Period: as of 2026-11-01. SQL: SELECT b.branch_name, COUNT(a.account_id) AS open_accounts FROM accounts a JOIN branches b ON a.branch_id = b.branch_id WHERE a.status = 'open' AND a.is_deleted = 0 AND b.region = 'east' GROUP BY b.branch_name ORDER BY open_accounts DESC LIMIT 3. Caveats: data to 2026-10-31; amounts in CAD where stated; deleted, reversed and old-version rows excluded per metrics.yaml.
- **q020** Which region had the most fee dispute notes in FY2026?
  The region with the most fee dispute notes in FY2026 was the west with 84 notes.: west, 84 (1 rows). Period: FY2026. SQL: WITH n AS (SELECT ni.note_id, ni.member_key, ni.branch_id, ni.note_date, SUBSTR(CAST(ni.note_date AS VARCHAR), 1, 7) AS month_key, ni.channel, ni.sentiment, ni.fee_dispute, ni.fraud_concern, ni.financial_hardship, ni.attrition_risk, b.branch_name, b.region, d.year, d.fiscal_year, d.fiscal_quarter, 1 AS is_current FROM note_insights ni JOIN branches b ON b.branch_id = ni.branch_id AND b.is_current = 1 JOIN dim_date d ON d.date = ni.note_date) SELECT region, COUNT(note_id) AS fee_dispute_notes FROM n WHERE fee_dispute = 1 AND fiscal_year = 2026 GROUP BY region ORDER BY fee_
- **q026** What was the net flow in CAD in March 2026?
  The net flow in CAD in March 2026 was $865,161.98.: 865161.982235 (1 rows). Metric: net_flow_cad (Deposits minus withdrawals in CAD for a period. Rules: total_deposits_cad - total_withdrawals_cad, same rules and the same conversion.) Period: March, 2026. SQL: WITH t AS (SELECT t.txn_id, t.txn_date, t.txn_type, t.channel, a.account_id, a.member_key, a.product_id, a.branch_id, b.branch_name, b.region, d.year, d.month, d.fiscal_year, d.fiscal_quarter, d.fiscal_month_no, SUBSTR(CAST(t.txn_date AS VARCHAR), 1, 7) AS month_key, t.amount_cents / 100.0 * CASE WHEN t.currency = 'USD' THEN fx.rate ELSE 1.0 END AS amount_cad, 0 AS is_reversed, 0 AS is_deleted, 1 AS is_current FROM (SELECT DISTINCT txn_
