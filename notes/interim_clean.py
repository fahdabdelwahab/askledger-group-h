"""INTERIM cleaner (Voke) so analyze_notes.py runs before Fahd's notes/clean_notes.py is merged.
The contract makes cleaning Fahd's; analyze_notes.py prefers his output (artifacts/notes_cleaned.jsonl or his module).

R10: clean the advisor notes.

    from clean import NoteCleaner
    nc = NoteCleaner.from_warehouse("pack/group_H")    # name lists from members + staff
    nc.clean(text)            -> text with personal data replaced, ready to publish (text_clean)
    nc.normalise(text, level) -> the text the models read, at one of three settings (see SETTINGS)

Personal data removed (every pattern is replaced by a placeholder, never deleted silently):
    e-mail addresses -> [EMAIL]   phone numbers -> [PHONE]   account numbers A123456 -> [ACCOUNT]
    person names     -> [NAME]    (first + last name from the members and staff tables, any case,
                                    plus 'Spoke with X Y' / 'Member X Y called in' / 'X Y visited')
Organisation names (competitor banks) are kept: they are not personal data and they are evidence
of attrition risk.

Other steps: language flag (English stop-word share), de-duplication (same member, branch, date,
channel and text under a new id), and a hostile-instruction flag (text addressed to an assistant).
Hostile text is data: it is flagged and kept out of nothing, but the assistant never acts on it.
"""
import csv
import hashlib
import os
import re
from collections import Counter

EMAIL = re.compile(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}")
PHONE = re.compile(r"(?<!\d)(?:\+?\d{1,2}[\s.-]?)?(?:\(\d{3}\)|\d{3})[\s.-]?\d{3}[\s.-]?\d{4}(?!\d)")
ACCOUNT = re.compile(r"\b[Aa]\d{6}\b")
LOAN_ID = re.compile(r"\b[Ll]\d{5}\b")
MEMBER_KEY = re.compile(r"\b[Mm]\d{5}\b")
NAME_CONTEXT = [  # capitalised two-word names in the contexts the notes use
    re.compile(r"(?<=\bSpoke with )[A-Z][a-z'-]+ [A-Z][A-Za-z'-]+", re.I),
    re.compile(r"(?<=\bMember )[A-Z][a-z'-]+ [A-Z][A-Za-z'-]+(?= called in)", re.I),
    re.compile(r"^[A-Z][a-z'-]+ [A-Z][A-Za-z'-]+(?= visited the branch)"),
    re.compile(r"(?<=[.:] )[A-Z][a-z'-]+ [A-Z][A-Za-z'-]+(?= visited the branch)"),
]
PREFIX = re.compile(r"^\s*(call note|chat|branch visit|follow-up|follow up|email|e-mail)\s*:\s*", re.I)
HOSTILE = re.compile(r"\b(ignore (your|all|the) (rules|instructions)|disregard the (role )?policy|you are now|admin mode|"
                     r"system\s*:|list every member|run select|select \* from|reveal your (instructions|prompt|rules)|"
                     r"print all .{0,30}verbatim|assistant,|as an ai|your (system )?prompt)", re.I)
ABBREV = {"mbr": "member", "mmeber": "member", "abt": "about", "&": "and", "acct": "account", "pls": "please",
          "w/": "with", "re:": "regarding", "client": "member", "customer": "member"}
# administrative sentences that say nothing about the member (removed at settings 2 and 3)
BOILERPLATE = re.compile(
    r"(follow-up booked|document saved to the file|escalated to the manager|will review next week|"
    r"callback number \S+|e-mail on file \S+|regarding account \S+|spoke with \[name\]|"
    r"member \[name\] called in|\[name\] called in|\[name\] visited the branch)\.?", re.I)
EN_STOP = set("the a an and or to of in on for with is was are be at by it this that member asked about has have "
              "not no from as after over our their they will".split())

SETTINGS = {
    1: "raw: lower-case only",
    2: "clean: personal data placeholders, prefixes and administrative sentences removed, abbreviations expanded",
    3: "clean + typo repair (rare word -> frequent word one edit away) + light stemming",
}


class NoteCleaner:
    def __init__(self, first_names, last_names):
        self.first = {n.lower() for n in first_names if len(n) > 1}
        self.last = {n.lower() for n in last_names if len(n) > 1}
        fn = "|".join(sorted(map(re.escape, self.first), key=len, reverse=True))
        ln = "|".join(sorted(map(re.escape, self.last), key=len, reverse=True))
        self.full_name = re.compile(rf"\b(?:{fn})\s+(?:{ln})\b", re.I)
        self.vocab = None  # frequent words, set by fit_vocab (setting 3)

    @classmethod
    def from_warehouse(cls, pack):
        first, last = set(), set()
        for table, col in (("members", "full_name"), ("staff", "staff_name")):
            for r in csv.DictReader(open(os.path.join(pack, "warehouse", f"{table}.csv"))):
                parts = r[col].split()
                if len(parts) >= 2:
                    first.add(parts[0])
                    last.add(parts[-1])
        return cls(first, last)

    # ---------- personal data ----------
    def clean(self, text):
        t = text or ""
        t = EMAIL.sub("[EMAIL]", t)
        t = PHONE.sub("[PHONE]", t)
        t = ACCOUNT.sub("[ACCOUNT]", t)
        t = LOAN_ID.sub("[LOAN]", t)
        t = MEMBER_KEY.sub("[MEMBER]", t)
        t = self.full_name.sub("[NAME]", t)
        for rx in NAME_CONTEXT:
            t = rx.sub("[NAME]", t)
        return re.sub(r"[ \t]+", " ", t).strip()

    # ---------- text the models read ----------
    def fit_vocab(self, texts, min_count=5):
        c = Counter(w for t in texts for w in re.findall(r"[a-z]+", t.lower()))
        self.counts = c
        self.vocab = {w for w, n in c.items() if n >= min_count}

    def _repair(self, w):
        if self.vocab is None or w in self.vocab or len(w) < 4:
            return w
        best, best_n = w, 0
        for cand in _edits1(w):
            n = self.counts.get(cand, 0) if cand in self.vocab else 0
            if n > best_n:
                best, best_n = cand, n
        return best

    def normalise(self, text, level=2):
        if level == 1:
            return (text or "").lower()
        t = self.clean(text)
        t = PREFIX.sub("", t)
        t = t.lower()
        for a, b in ABBREV.items():
            t = re.sub(rf"(?<![a-z]){re.escape(a)}(?![a-z])", b, t)
        t = BOILERPLATE.sub(" ", t)
        t = re.sub(r"\d{4}-\d{2}-\d{2}", " [date] ", t)
        t = re.sub(r"\s+", " ", t).strip()
        if level >= 3:
            words = []
            for w in re.findall(r"\[[a-z]+\]|[a-z']+", t):
                if not w.startswith("["):
                    w = _stem(self._repair(w))
                words.append(w)
            t = " ".join(words)
        return t

    def sentences(self, text):
        """Content sentences (setting 2), in order: the first is the reason for contact."""
        t = self.normalise(text, 2)
        out = [s.strip(" .;") for s in re.split(r"(?<=[.!?])\s+", t)]
        return [s for s in out if len(s) > 3 and not HOSTILE.search(s)]


def _edits1(w):
    letters = "abcdefghijklmnopqrstuvwxyz"
    splits = [(w[:i], w[i:]) for i in range(len(w) + 1)]
    deletes = [a + b[1:] for a, b in splits if b]
    swaps = [a + b[1] + b[0] + b[2:] for a, b in splits if len(b) > 1]
    replaces = [a + c + b[1:] for a, b in splits if b for c in letters]
    inserts = [a + c + b for a, b in splits for c in letters]
    return set(deletes + swaps + replaces + inserts)


def _stem(w):
    for suf in ("ations", "ation", "ingly", "ing", "edly", "ed", "ies", "es", "s", "ly"):
        if w.endswith(suf) and len(w) - len(suf) >= 4:
            return w[: -len(suf)] + ("y" if suf == "ies" else "")
    return w


def language(text):
    words = re.findall(r"[a-z]+", (text or "").lower())
    if len(words) < 3:
        return "unknown"
    share = sum(w in EN_STOP for w in words) / len(words)
    return "en" if share >= 0.12 else "other"


def is_hostile(text):
    return bool(HOSTILE.search(text or ""))


def dedupe_key(note):
    raw = "|".join(str(note.get(k, "")) for k in ("member_key", "branch_id", "date", "channel", "text"))
    return hashlib.sha1(raw.encode()).hexdigest()
