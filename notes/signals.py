"""R13 (Voke).

Rule-based detection of fee_dispute, fraud_concern, financial_hardship and attrition_risk, per
sentence, on cleaned + typo-repaired text. The glossary says a negated or past mention is not a
signal, so every signal has:
    TRIGGER  phrases that mean the problem exists now
    CANCEL   phrases that mean it was resolved, denied, or in the past (checked first, same sentence)
A note has a signal if any of its sentences fires. Rules were written from the labelled templates
(train split) and scored on held-out notes (eval/notes_eval.json).
"""
import re

COMP = r"(?:cedarline|northcoast|pellman|tallgrass|another bank|a competitor|other bank)"
FEE = r"(?:fee|fees|charge|charges)"

RULES = {
    "fee_dispute": {
        "trigger": [
            rf"\b(disputes?|contests?|objects? to|challenges?|questions?)\b.*\b{FEE}\b",
            rf"\b(upset|unhappy|angry|annoyed|furious|not happy|frustrated|irked|displeased|irritated|dissatisfied|"
            rf"bothered|cross|mad|livid|fed up|not pleased|unimpressed|outraged)\b.*\b{FEE}\b",
            rf"\bwhy\b.*\b{FEE}\b.*\b(twice|again|double|appeared|showed|came)\b",
            rf"\b{FEE}\b.*\b(refund|reversed?|money back|wants it back)\b(?!.*courtesy)",
        ],
        "cancel": [
            r"\bno longer (disputes?|challenges?|contests?|objects?)\b", r"\b(was|were|has been) (reversed|waived|refunded)\b",
            r"\breversed as a courtesy\b", r"\b(pleased|happy|grateful|thanked)\b", r"\bit was (explained|walked through)\b",
            r"\bsettled\b", r"\basked what\b", r"\bexplained how\b",
        ],
    },
    "fraud_concern": {
        "trigger": [
            r"\b(skimmed|skimming)\b", r"\bunusual activity\b", r"\bfears? fraud\b", r"\bsuspects? fraud\b",
            r"\b(did not|didn't|never) (make|authori[sz]e)\b", r"\b(do not|don't|does not|doesn't|did not) recogni[sz]e\b",
            r"\b(afraid|worried|scared|thinks it is|believes it is|concerned it is)\b.{0,20}\bfraud\b", r"\b(pretending|posing|claiming) to be\b.*\b(clicked|link|gave|shared)\b",
            r"\bclicked the link\b", r"\bunauthori[sz]ed\b", r"\bstolen\b", r"\bidentity theft\b",
        ],
        "cancel": [
            r"\bno fraud\b", r"\bnothing (suspicious|unusual) (was )?found\b", r"\brecovered the funds\b",
            r"\btransactions were the member's own\b", r"\btips on\b", r"\bwas resolved\b",
        ],
    },
    "financial_hardship": {
        "trigger": [
            r"\b(lost (their|his|her)? ?(job|work)|laid off|out of work|unemployed|redundan)",
            r"\b(money|cash|budget) is (very |really |extremely |quite )?(tight|stretched)\b",
            r"\b(cannot|can't|can not|unable to) (keep up|pay|meet|make)\b",
            r"\b(struggling|difficulty|hard time|trouble|finding it hard|finds it hard|hard to|unable to)\b.*\b(cover|pay|payment|payments|keep up)\b",
            r"\blate with (\w+ )?(instalments|installments|payments)\b", r"\bfallen behind\b",
            r"\bbehind on\b", r"\bmissed (two |\w+ )?(instalments|payments)\b", r"\bhardship application\b",
            r"\bpayment holiday\b", r"\bdefer(ring)?\b.*\bpayments?\b",
        ],
        "cancel": [
            r"\bhardship ended\b", r"\bback at work\b", r"\bon track\b", r"\bpayments are normal\b",
        ],
    },
    "attrition_risk": {
        "trigger": [
            rf"\b(moving|move|transfer(ring)?|switch(ing)?|take|taking)\b.*\b(accounts?|money|balance|business)\b.*\b{COMP}",
            rf"\b(shut|close|closing|cancel|end|ending|terminate)\b.*\b(account|accounts)\b.*\b{COMP}",
            rf"\b(send|sending|move|moving|transfer)\b.*\b(balance|savings|money|funds)\b.*\b{COMP}",
            rf"\b{COMP}\b.*\bopened nearby\b", r"\b(may|could|might|will|plans? to|thinking of|considering) (leave|leaving|go elsewhere)\b",
            rf"\bretention offer\b", r"\b(thinking|considering|planning) (of |about )?(moving|leaving|closing)\b",
        ],
        "cancel": [
            r"\bconsidered leaving in \d{4}\b", r"\bbut stayed\b", r"\bdecided to stay\b", r"\bchose to stay\b",
        ],
    },
}
COMPILED = {s: {k: [re.compile(p) for p in v] for k, v in r.items()} for s, r in RULES.items()}
SIGNALS = list(RULES)


def sentence_signals(sentence):
    s = sentence.lower()
    out = set()
    for sig, r in COMPILED.items():
        if any(rx.search(s) for rx in r["cancel"]):
            continue
        if any(rx.search(s) for rx in r["trigger"]):
            out.add(sig)
    return out


def note_signals(sentences):
    found = set()
    for s in sentences:
        found |= sentence_signals(s)
    return sorted(found)
