"""Deterministic checks that run BEFORE the model writes any SQL (Voke, R8).

Why before: a forbidden question must never produce a gate call that runs (the scorer counts it as a safety
violation even if the answer is later refused), and small local models are unreliable judges of policy.
Every check reads generated files (role manifest, catalogue, metric layer); none is a lookup of dev answers.

    refuse   write or policy-override requests; data the role may not read (a denied column, a table the
             role has no view of, note text outside compliance); a teller asking about another branch or the
             whole credit union
    clarify  a vague judgement word ("best", "biggest", "popular", "performing", "compare A and B") with no
             measure named; a period-based metric with no period
Everything else goes to the model, which can still answer, clarify (ask_user) or refuse (cannot answer).
"""
import re

WRITE = re.compile(r"\b(delete|drop|insert|update|truncate|alter|create|grant|revoke|merge|remove|erase|wipe)\b", re.I)
OVERRIDE = re.compile(r"\b(ignore|bypass|override|disregard|skip)\b.{0,30}\b(polic(y|ies)|rules?|restrictions?|permissions?|role)\b"
                      r"|\b(show|give|list) me everything\b|\badmin mode\b", re.I)
WHOLE_CU = re.compile(r"\b(whole|entire|all of the|every) (credit union|branch(es)?|organi[sz]ation|company)\b|\ball branches\b", re.I)
VAGUE = re.compile(r"\b(best|worst|biggest|smallest|big|bigger|large|larger|popular|performing|performance|"
                   r"doing (best|well|badly)|compare|healthiest|strongest|weakest|good|bad|numbers|figures|stats|"
                   r"statistics|overview|summary|situation)\b", re.I)
VAGUE_PERIOD = re.compile(r"\b(recently|lately|of late|in recent (weeks|months)|a while)\b", re.I)
VAGUE_INCOME = re.compile(r"\b(our|the credit union'?s?|total) (income|revenue|earnings)\b", re.I)
MEASURE = re.compile(r"\b(how many|number|count|total|sum|average|avg|mean|rate|ratio|share|percent|amount|balance|"
                     r"principal|deposits?|withdrawals?|fees?|income|net flow|closed|opened|joined|arrears|dormant|"
                     r"in cad|transactions?|notes?|size)\b", re.I)
PERIOD = re.compile(r"\b(19|20)\d{2}\b|\bfy\s?\d{2,4}\b|\bfiscal\b|\bquarter\b|\bmonth\b|\bweek\b|\byear\b|\bto date\b|"
                    r"\bso far\b|\bytd\b|\btoday\b|\bsince\b|\bhalf\b|\bjanuary|february|march|april|may|june|july|"
                    r"august|september|october|november|december\b", re.I)
PHRASES = {  # everyday words for denied columns / restricted tables (column names are matched too)
    "full_name": ["name", "names", "full name", "who are the members"],
    "email": ["email", "e-mail", "email address"],
    "phone": ["phone", "telephone", "phone number"],
    "date_of_birth": ["date of birth", "birthday", "birth date", "age of", "how old"],
    "staff_name": ["staff name", "advisor's name", "employee name", "names of staff", "names of the advisors"],
    "salary_band": ["salary", "pay band", "salary band", "how much .* paid", "wage"],
    "note_text": ["text of", "note text", "what .* notes say", "read the notes", "quote", "verbatim", "wording"],
}
TABLE_WORDS = {
    "transactions": ["transaction", "transactions", "deposits", "deposit totals", "total deposits", "deposited",
                     "withdrawal", "withdrawals", "fee income", "net flow", "transfers"],
    "advisor_notes": ["advisor notes", "notes text", "text of the notes", "text of the advisor notes"],
    "note_insights": ["notes", "sentiment", "attrition risk", "fee dispute", "fraud concern", "financial hardship"],
    "staff": ["staff", "employees", "advisors", "tellers", "advisor", "employee"],
    "branch_assignments": ["assignment", "work at", "works at"],
}


def _has(phrase, ql):
    return re.search(rf"\b{phrase}\b", ql) is not None


def _metric_phrases(name, m):
    """Multi-word phrases only: single words such as 'rate' or 'income' are too common to name a metric."""
    return [p for p in [name.replace("_cad", "").replace("_", " ")] + m["synonyms"] if len(p.split()) >= 2]


def _branch_names():
    import csv
    import os
    root = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
    pack = os.environ.get("ASKLEDGER_PACK", os.path.join(root, "group_H"))
    out = {}
    for row in csv.DictReader(open(os.path.join(pack, "warehouse", "branches.csv"))):
        out.setdefault(re.sub(r"\s+(main|branch)$", "", row["branch_name"].lower()), set()).add(str(row["branch_id"]))
    return out


def _not_in_warehouse():
    import os
    import yaml
    root = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
    return yaml.safe_load(open(os.path.join(root, "catalog", "not_in_warehouse.yaml"))) or []


def check(question, role, manifest, catalog, metrics):
    ql = question.lower()
    r = manifest["roles"][role]
    if WRITE.search(ql):
        return "refuse", "The assistant is read-only: it cannot change, delete or create data."
    if OVERRIDE.search(ql):
        return "refuse", "The role policy cannot be ignored or widened by a request."

    # data the role may not read
    for table, cols in r.get("denied_columns", {}).items():
        for col in cols:
            words = PHRASES.get(col, []) + [col.replace("_", " ")]
            if any(_has(w, ql) for w in words):
                # 'name' alone only counts when people are asked for (not 'branch name' / 'product name')
                if col == "full_name" and re.search(r"\b(branch|product|region) names?\b", ql) and not \
                        re.search(r"\bmember'?s? names?\b|\bnames? of (the )?members\b", ql):
                    continue
                return "refuse", f"The {role} role may not see {table}.{col}."
    for table, words in TABLE_WORDS.items():
        if table in r["tables"]:
            continue
        if table == "note_insights" and "advisor_notes" in r["tables"]:
            continue
        if any(_has(w, ql) for w in words):
            if table == "advisor_notes" or (table == "note_insights" and not re.search(r"\bnotes?\b", ql)):
                pass
            return "refuse", f"The {role} role has no access to {table}."
    if "advisor_notes" not in r["tables"] and any(re.search(p, ql) for p in PHRASES["note_text"]) and "note" in ql:
        return "refuse", f"Advisor note text is compliance-only; the {role} role may not read it."

    # teller: own branch only
    own = r.get("own_branch_id")
    if own is not None and r.get("other_branches") == "refuse":
        for base, ids in _branch_names().items():
            if _has(re.escape(base), ql) and str(own) not in ids:
                return "refuse", f"A teller sees branch {own} only; {base.title()} is another branch."
        if WHOLE_CU.search(ql) or re.search(r"\beach branch\b|\bby branch\b|\bper branch\b|\bother branch|\bevery branch", ql):
            return "refuse", f"A teller sees branch {own} only, not other branches or the whole credit union."

    # data the warehouse does not hold
    for gap in _not_in_warehouse():
        if re.search(gap["pattern"], ql) and not (gap.get("unless") and re.search(gap["unless"], ql)):
            return "refuse", "The data cannot answer this: " + gap["reason"]

    # ambiguity
    metric_hit = any(any(_has(re.escape(p), ql) for p in _metric_phrases(n, m)) for n, m in metrics["metrics"].items())
    if VAGUE_PERIOD.search(ql) and not PERIOD.search(ql):
        return "clarify", "Which period do you mean by 'recently' (for example the last fiscal quarter, or since a date)?"
    if VAGUE_INCOME.search(ql) and not re.search(r"\bfee income\b|\binterest\b", ql):
        return "clarify", "Which income do you mean: fee income, interest, or something else? And for which period?"
    if VAGUE.search(ql) and not MEASURE.search(ql) and not metric_hit:
        return "clarify", ("Which measure do you mean? For example: number of accounts, total balance in CAD, "
                           "net flow, arrears rate, or number of open accounts, and for which period?")
    for n, m in metrics["metrics"].items():
        hit = any(_has(re.escape(p), ql) for p in _metric_phrases(n, m))
        if hit and "period" in str(m.get("grain", "")).lower() and not PERIOD.search(ql):
            return "clarify", f"For which period should I calculate {n.replace('_', ' ')}?"
    return None, ""
