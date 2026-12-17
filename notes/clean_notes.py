"""Local note cleaning and conservative duplicate linking."""

import argparse
import csv
import json
import re
import unicodedata
from collections import Counter
from datetime import date
from functools import lru_cache
from pathlib import Path

from langdetect import DetectorFactory, detect_langs
from langdetect.lang_detect_exception import LangDetectException


DetectorFactory.seed = 0
ROOT = Path(__file__).resolve().parent.parent

EMAIL = re.compile(
    r"(?<![\w.+-])[\w.+-]+@(?:[\w-]+\.)+[A-Za-z]{2,}(?!\w)"
)

PHONE = re.compile(
    r"(?<!\w)(?:\+?1[\s.-]?)?"
    r"(?:\(\d{3}\)|\d{3})[\s.-]?\d{3}[\s.-]?\d{4}"
    r"(?:\s*(?:ext\.?|x)\s*\d{1,6})?(?!\w)",
    re.I,
)

IDENTIFIER = re.compile(
    r"\b(?:A\d{6,}|M\d{4,})\b",
    re.I,
)

ACCOUNT_NUMBER = re.compile(
    r"\b(?:account|acct)(?:\s*(?:number|no\.?|id))?"
    r"\s*[#:]?\s*(\d(?:[ -]?\d){5,17})\b",
    re.I,
)

LONG_NUMBER = re.compile(
    r"(?<![\w$])\d{8,18}(?!\w)"
)

CONTEXT_NAME = re.compile(
    r"(\b[Ss]poke with\s+)"
    r"([A-Z][a-z]+(?:[ '-][A-Z][a-z]+){1,3})"
)

NEGATION = re.compile(
    r"\b(?:no|not|never|without)\b|n't\b",
    re.I,
)


def normalize(text):
    text = unicodedata.normalize("NFKC", text)
    text = text.replace("’", "'").replace("‘", "'")
    return re.sub(r"\s+", " ", text).strip()


def name_pattern(warehouse):
    """Build the name lookup from warehouse data, not dev labels."""
    names = set()

    for filename, column in [
        ("members.csv", "full_name"),
        ("staff.csv", "staff_name"),
    ]:
        path = Path(warehouse) / filename

        with path.open(
            newline="", encoding="utf-8-sig"
        ) as file:
            names.update(
                normalize(row[column])
                for row in csv.DictReader(file)
                if row[column].strip()
            )

    alternatives = "|".join(
        re.escape(name)
        for name in sorted(names, key=lambda n: (-len(n), n))
    )

    return re.compile(
        r"(?<!\w)(?:" + alternatives + r")(?!\w)",
        re.I,
    )


@lru_cache(maxsize=10000)
def language_flag(text):
    # Remove replacement markers before estimating language.
    text = re.sub(
        r"\[[A-Z_]+\]", " ", text, flags=re.I
    )

    if sum(character.isalpha() for character in text) < 12:
        return "und", 0.0

    try:
        best = detect_langs(text)[0]

        language = (
            best.lang if best.prob >= 0.80 else "und"
        )

        return language, round(best.prob, 4)

    except LangDetectException:
        return "und", 0.0


def clean_records(records, warehouse, setting="minimal"):
    if setting not in {"minimal", "lowercase", "tokens"}:
        raise ValueError("Unknown cleaning setting")

    if not records:
        raise ValueError("Input contains no notes")

    required = {
        "note_id", "member_key", "branch_id",
        "date", "channel", "author_role", "text",
    }

    ids = [row.get("note_id") for row in records]

    if (
        any(not isinstance(value, str) or not value for value in ids)
        or len(ids) != len(set(ids))
    ):
        raise ValueError(
            "Note IDs must be unique, nonempty strings"
        )

    names = name_pattern(warehouse)
    canonical = {}
    prepared = []

    # Link duplicates before masking.
    # Metadata prevents merging unrelated members/events.
    for row in records:
        if (
            not required.issubset(row)
            or not isinstance(row["text"], str)
            or not row["text"].strip()
        ):
            raise ValueError("Missing required note data")

        text = normalize(row["text"])

        metadata = {
            "member_key": str(row["member_key"]),
            "branch_id": int(row["branch_id"]),
            "note_date": date.fromisoformat(
                row["date"]
            ).isoformat(),
            "channel": str(row["channel"]),
            "author_role": str(row["author_role"]),
        }

        key = tuple(metadata.values()) + (text,)

        canonical[key] = min(
            canonical.get(key, row["note_id"]),
            row["note_id"],
        )

        prepared.append(
            (row["note_id"], metadata, text, key)
        )

    outputs = []
    replacements = Counter()
    notes_with_redactions = Counter()
    languages = Counter()
    residuals = Counter()
    negation_changes = 0

    for note_id, metadata, text, key in prepared:
        counts = Counter()

        for label, pattern, marker in [
            ("email", EMAIL, "[EMAIL]"),
            ("phone", PHONE, "[PHONE]"),
            ("identifier", IDENTIFIER, "[ID]"),
            ("name", names, "[NAME]"),
            ("long_number", LONG_NUMBER, "[NUMBER]"),
        ]:
            text, counts[label] = pattern.subn(marker, text)

        text, counts["context_name"] = CONTEXT_NAME.subn(
            r"\1[NAME]", text
        )

        text, counts["account_number"] = ACCOUNT_NUMBER.subn(
            lambda match: (
                match[0][:match.start(1) - match.start()]
                + "[ACCOUNT]"
            ),
            text,
        )

        language, confidence = language_flag(text)

        before_negation = [
            match.group().casefold()
            for match in NEGATION.finditer(text)
        ]

        if setting in {"lowercase", "tokens"}:
            text = text.casefold()

        if setting == "tokens":
            text = re.sub(
                r"[^\w\s'\[\]]", " ", text
            )

        text = normalize(text)

        after_negation = [
            match.group().casefold()
            for match in NEGATION.finditer(text)
        ]

        negation_changes += (
            before_negation != after_negation
        )

        for label, pattern in [
            ("email", EMAIL),
            ("phone", PHONE),
            ("identifier", IDENTIFIER),
            ("known_name", names),
            ("account_number", ACCOUNT_NUMBER),
            ("long_number", LONG_NUMBER),
        ]:
            residuals[label] += bool(pattern.search(text))

        replacements.update(counts)

        notes_with_redactions.update(
            label for label, count in counts.items()
            if count
        )

        languages[language] += 1

        outputs.append({
            "note_id": note_id,
            "canonical_note_id": canonical[key],
            **metadata,
            "text_clean": text,
            "language": language,
            "language_confidence": confidence,
            "cleaning_setting": setting,
        })

    report = {
        "setting": setting,
        "input_notes": len(records),
        "output_notes": len(outputs),
        "canonical_notes": len(canonical),
        "duplicate_notes_linked": len(records) - len(canonical),
        "replacements": dict(replacements),
        "notes_with_redactions": dict(notes_with_redactions),
        "language_flags": dict(languages),
        "residual_pattern_note_counts": dict(residuals),
        "negation_changes_from_setting": negation_changes,
        "checks_passed": (
            not any(residuals.values())
            and negation_changes == 0
        ),
        "limitations": [
            "Residual checks cover known names and configured "
            "patterns, not every possible PII format.",
            "Language flags are detector estimates, "
            "not manually verified labels.",
            "Long digit strings are conservatively redacted "
            "and may include nonpersonal numbers.",
            "Cleaning settings have not yet been compared "
            "on sentiment/topic quality.",
            "Sentiment is absent until the sentiment module runs.",
        ],
    }

    return outputs, report


def main():
    parser = argparse.ArgumentParser()

    parser.add_argument(
        "--input",
        type=Path,
        default=ROOT / "group_H/notes/notes_dev.jsonl",
    )

    parser.add_argument(
        "--warehouse",
        type=Path,
        default=ROOT / "group_H/warehouse",
    )

    parser.add_argument(
        "--setting",
        choices=["minimal", "lowercase", "tokens"],
        default="minimal",
    )

    parser.add_argument("--out", type=Path)
    args = parser.parse_args()

    with args.input.open(encoding="utf-8") as file:
        records = [
            json.loads(line)
            for line in file if line.strip()
        ]

    outputs, report = clean_records(
        records, args.warehouse, args.setting
    )

    output = args.out or (
        ROOT / "out"
        / f"notes_cleaned_{args.setting}.jsonl"
    )

    output.parent.mkdir(parents=True, exist_ok=True)

    with output.open("w", encoding="utf-8") as file:
        for row in outputs:
            file.write(
                json.dumps(row, ensure_ascii=False) + "\n"
            )

    artifacts = ROOT / "artifacts"
    artifacts.mkdir(exist_ok=True)

    report_path = (
        artifacts
        / f"notes_cleaning_report_{args.setting}.json"
    )

    report_path.write_text(
        json.dumps(report, indent=2) + "\n"
    )

    mapping = {
        row["note_id"]: row["canonical_note_id"]
        for row in outputs
    }

    (artifacts / "note_id_map.json").write_text(
        json.dumps(mapping, indent=2) + "\n"
    )

    for key in [
        "setting",
        "input_notes",
        "output_notes",
        "canonical_notes",
        "duplicate_notes_linked",
        "notes_with_redactions",
        "language_flags",
        "residual_pattern_note_counts",
        "negation_changes_from_setting",
        "checks_passed",
    ]:
        print(f"{key}: {report[key]}")

    print("Cleaned output:", output)
    print("Report:", report_path)

    raise SystemExit(
        0 if report["checks_passed"] else 1
    )


if __name__ == "__main__":
    main()