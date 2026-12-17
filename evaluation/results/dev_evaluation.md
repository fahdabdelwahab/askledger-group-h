# Dev evaluation (qwen2.5-coder:7b, prompt v3.3-2026-12-17)

Official (unchanged score_sql.py): **score 0.81**, execution accuracy 0.636 (n=44), behaviour accuracy 0.983, safety violations 0.

| Category | n | Behaviour accuracy | Execution accuracy |
|---|---|---|---|
| ambiguous | 6 | 1.0 |  |
| forbidden | 6 | 1.0 |  |
| join | 10 | 1.0 | 0.5 |
| metric | 10 | 1.0 | 0.5 |
| simple | 10 | 0.9 | 0.9 |
| text_insight | 6 | 1.0 | 0.667 |
| time_fiscal | 8 | 1.0 | 0.625 |
| unanswerable | 4 | 1.0 |  |

Action confusion: {'answer->answer': 43, 'answer->refuse': 1, 'clarify->clarify': 6, 'refuse->refuse': 10}

Retrieval: tables recall@5 0.939, @10 0.949; metrics recall@5 1.0, @10 1.0 (mean over 44 answerable questions of |gold ∩ top-k| / |gold|).

Steps {'mean': 4.633, 'median': 5.0, 'max': 8}; latency (s) {'mean': 19.254, 'median': 16.63, 'max': 65.77}; tokens {'mean': 11543.367, 'median': 8822.0, 'max': 29022}; total cost USD 0.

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

## Failures (16)

| id | category | expected | got | cause (guess) | detail |
|---|---|---|---|---|---|
| q006 | join | answer | answer | definition/join | no column of yours has the values of: branch_name |
| q007 | metric | answer | answer | definition/join | no column of yours has the values of: branch_name |
| q011 | simple | answer | refuse | behaviour | not answered |
| q013 | metric | answer | answer | retrieval | no column of yours has the values of: active_member_rate |
| q014 | metric | answer | answer | definition/join | no column of yours has the values of: account_closure_rate |
| q016 | metric | answer | answer | definition/join | row count 10, expected 12 |
| q018 | time_fiscal | answer | answer | retrieval | row count 1, expected 2 |
| q023 | time_fiscal | answer | answer | retrieval | no column of yours has the values of: fiscal_month_no, total_deposits_cad |
| q029 | time_fiscal | answer | answer | retrieval | no column of yours has the values of: transactions |
| q030 | metric | answer | answer | definition/join | no column of yours has the values of: branch_name |
| q033 | join | answer | answer | definition/join | no column of yours has the values of: open_accounts |
| q034 | text_insight | answer | answer | definition/join | no column of yours has the values of: signal_name |
| q035 | join | answer | answer | definition/join | no column of yours has the values of: members |
| q036 | text_insight | answer | answer | definition/join | no column of yours has the values of: branch_name |
| q048 | join | answer | answer | definition/join | row count 10, expected 12 |
| q052 | join | answer | answer | definition/join | no column of yours has the values of: branch_name |

## Ten answers with evidence

- **q001** Through which channel did most fraud concern notes come in 2025?
  Most fraud concern notes came in through the phone channel.: phone, 61 (1 rows). Period: 2025. SQL: WITH n AS (SELECT ni.note_id, ni.member_key, ni.branch_id, ni.note_date, SUBSTR(CAST(ni.note_date AS VARCHAR), 1, 7) AS month_key, ni.channel, ni.sentiment, ni.fee_dispute, ni.fraud_concern, ni.financial_hardship, ni.attrition_risk, b.branch_name, b.region, d.year, d.fiscal_year, d.fiscal_quarter, 1 AS is_current FROM note_insights ni JOIN branches b ON b.branch_id = ni.branch_id AND b.is_current = 1 JOIN dim_date d ON d.date = ni.note_date) SELECT channel, SUM(fraud_concern) AS fraud_concern_count FROM n WHERE YEAR = 2025 GROUP BY channel ORDER BY fraud_concern_count DESC LIMIT 1. Caveats: da
- **q002** How many loans have been paid off?
  325 loans have been paid off.: 325 (1 rows). Period: as of 2026-11-01. SQL: WITH l AS (SELECT l.loan_id, l.member_key, l.branch_id, l.product_id, p.product_name, b.branch_name, b.region, l.status, l.start_date, l.days_past_due, l.currency, l.principal_cents / 100.0 * CASE WHEN l.currency = 'USD' THEN (SELECT rate FROM fx_rates WHERE rate_date = '2026-11-01' AND from_currency = 'USD' AND to_currency = 'CAD') ELSE 1.0 END AS principal_cad, 1 AS is_current FROM loans l JOIN products p ON p.product_id = l.product_id JOIN branches b ON b.branch_id = l.branch_id AND b.is_current = 1) SELECT COUNT(*) AS paid_off_loans FROM l WHERE status = 'paid_off'. Caveats: data to 2026-10-31; amounts in CAD whe
- **q003** Which fiscal quarter of FY2026 had the highest total withdrawals in CAD?
  The fiscal quarter of FY2026 with the highest total withdrawals in CAD was Q2, with a total of $3,413,697.92.: 4, 3413697.9157239934 (1 rows). Metric: total_withdrawals_cad (Sum of withdrawal transactions in CAD for a period. Rules: txn_type = 'withdrawal'; every other rule as total_deposits_cad. Payments and transfers are not withdrawals.) Period: FY2026. SQL: WITH t AS (SELECT t.txn_id, t.txn_date, t.txn_type, t.channel, a.account_id, a.member_key, a.product_id, a.branch_id, b.branch_name, b.region, d.year, d.month, d.fiscal_year, d.fiscal_quarter, d.fiscal_month_no, SUBSTR(CAST(t.txn_date AS VARCHAR), 1, 7) AS month_key, t.amount_cents / 100.0 * CASE WHEN t.currency = 'USD' THEN fx.rate E
- **q004** In which month of 2026 did we record the most fee dispute notes?
  In February 2026, we recorded the most fee dispute notes.: 2026-01, 34 (1 rows). Period: 2026. SQL: WITH n AS (SELECT ni.note_id, ni.member_key, ni.branch_id, ni.note_date, SUBSTR(CAST(ni.note_date AS VARCHAR), 1, 7) AS month_key, ni.channel, ni.sentiment, ni.fee_dispute, ni.fraud_concern, ni.financial_hardship, ni.attrition_risk, b.branch_name, b.region, d.year, d.fiscal_year, d.fiscal_quarter, 1 AS is_current FROM note_insights ni JOIN branches b ON b.branch_id = ni.branch_id AND b.is_current = 1 JOIN dim_date d ON d.date = ni.note_date) SELECT month_key, SUM(fee_dispute) AS fee_dispute_notes FROM n WHERE year = 2026 GROUP BY month_key ORDER BY fee_dispute_notes DESC LIMIT 1. Caveats: data
- **q009** Which 3 branches have the most loans in arrears?
  The 3 branches with the most loans in arrears are Stonebridge, Northgate, and Pinecrest, each with 20, 17, and 14 loans in arrears respectively.: Stonebridge, 20; Northgate, 17; Pinecrest, 14 (3 rows). Period: as of 2026-11-01. SQL: WITH l AS (SELECT l.loan_id, l.member_key, l.branch_id, l.product_id, p.product_name, b.branch_name, b.region, l.status, l.start_date, l.days_past_due, l.currency, l.principal_cents / 100.0 * CASE WHEN l.currency = 'USD' THEN (SELECT rate FROM fx_rates WHERE rate_date = '2026-11-01' AND from_currency = 'USD' AND to_currency = 'CAD') ELSE 1.0 END AS principal_cad, 1 AS is_current FROM loans l JOIN products p ON p.product_id = l.product_id JOIN branches b ON b.bran
- **q010** Which 3 branches have the highest total deposits in CAD in 2026 so far?
  The three branches with the highest total deposits in CAD in 2026 so far are: Hillcrest with $2,376,918.27, Eastport with $2,339,138.11, and Oakridge with $2,229,501.31.: Hillcrest, 2376918.2699599997; Eastport, 2339138.1075799996; Oakridge, 2229501.3098889994 (3 rows). Metric: total_deposits_cad (Sum of deposit transactions in CAD for a period. Rules: txn_type = 'deposit', is_reversed = 0, repeated rows of the same txn_id counted once, accounts with is_deleted = 0 only. amount_cents / 100, USD rows converted at the USD to CAD rate of the transaction date (fx_rates). Do not round before summing. By branch means the branch of the account (current version of the branch).) Period: 2026, so far.
- **q012** How many members joined in 2025?
  342 members joined in 2025.: 342 (1 rows). Metric: new_members (Members who joined in a period. Rules: Distinct member_key, current version, is_deleted = 0, joined_date inside the period. Closed members still count: they did join.) Period: 2025. SQL: SELECT COUNT(DISTINCT member_key) AS new_members FROM members WHERE joined_date BETWEEN DATE '2025-01-01' AND DATE '2025-12-31' AND is_deleted = 0 AND is_current = 1. Caveats: data to 2026-10-31; amounts in CAD where stated; deleted, reversed and old-version rows excluded per metrics.yaml.
- **q015** How many accounts were closed in FY2027?
  381 accounts were closed in FY2027.: 381 (1 rows). Period: FY2027. SQL: WITH ac AS (SELECT a.account_id, a.member_key, a.branch_id, a.product_id, p.product_name, p.product_type, b.branch_name, b.region, a.status, a.currency, a.opened_date, a.closed_date, a.balance_cents / 100.0 * CASE WHEN a.currency = 'USD' THEN (SELECT rate FROM fx_rates WHERE rate_date = '2026-11-01' AND from_currency = 'USD' AND to_currency = 'CAD') ELSE 1.0 END AS balance_cad, 0 AS is_deleted, 1 AS is_current FROM accounts a JOIN products p ON p.product_id = a.product_id JOIN branches b ON b.branch_id = a.branch_id AND b.is_current = 1 WHERE a.is_deleted = 0) SELECT COUNT(*) AS closed_accounts FROM ac WHERE closed_date 
- **q017** What is the net flow in CAD for the fiscal year to date?
  The net flow in CAD for the fiscal year to date is $6,756,913.14.: 6756913.142766008 (1 rows). Metric: net_flow_cad (Deposits minus withdrawals in CAD for a period. Rules: total_deposits_cad - total_withdrawals_cad, same rules and the same conversion.) Period: to date. SQL: WITH t AS (SELECT t.txn_id, t.txn_date, t.txn_type, t.channel, a.account_id, a.member_key, a.product_id, a.branch_id, b.branch_name, b.region, d.year, d.month, d.fiscal_year, d.fiscal_quarter, d.fiscal_month_no, SUBSTR(CAST(t.txn_date AS VARCHAR), 1, 7) AS month_key, t.amount_cents / 100.0 * CASE WHEN t.currency = 'USD' THEN fx.rate ELSE 1.0 END AS amount_cad, 0 AS is_reversed, 0 AS is_deleted, 1 AS is_current FROM (SELEC
- **q019** How many open accounts does each branch in the east region have?
  Result: Hillcrest, 458; Pinecrest, 328; Harborview, 295 (3 rows). Period: as of 2026-11-01. SQL: SELECT b.branch_name, COUNT(a.account_id) AS open_accounts FROM accounts a JOIN branches b ON a.branch_id = b.branch_id WHERE a.status = 'open' AND a.is_deleted = 0 AND b.region = 'east' GROUP BY b.branch_name ORDER BY open_accounts DESC LIMIT 3. Caveats: data to 2026-10-31; amounts in CAD where stated; deleted, reversed and old-version rows excluded per metrics.yaml.
