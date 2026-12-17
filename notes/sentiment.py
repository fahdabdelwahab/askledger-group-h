"""Train and evaluate sentiment using development labels only."""

import argparse
import hashlib
import json
import re
from collections import Counter
from importlib.metadata import version
from pathlib import Path

import joblib
import numpy as np

from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import (
    accuracy_score,
    classification_report,
    confusion_matrix,
    f1_score,
)
from sklearn.model_selection import StratifiedGroupKFold
from sklearn.pipeline import Pipeline


ROOT = Path(__file__).resolve().parent.parent

CLASSES = ["negative", "neutral", "positive"]
SETTINGS = ["minimal", "lowercase", "tokens"]
SEED = 42

POSITIVE = set(
    "good great excellent happy pleased satisfied helpful "
    "resolved grateful appreciate appreciated easy quick "
    "waived friendly thanks thank glad delighted".split()
)

NEGATIVE = set(
    "bad poor terrible angry upset unhappy disappointed "
    "disappointing frustrated frustrating displeased slow "
    "delay delayed delays excessive confusing costly "
    "complaint complaints dissatisfied furious annoyed "
    "unacceptable rude mistake overcharged".split()
)

NEGATORS = {
    "no", "not", "never", "without",
    "don't", "doesn't", "didn't",
    "isn't", "wasn't", "can't", "cannot",
}


def read_jsonl(path):
    with Path(path).open(encoding="utf-8") as file:
        return [
            json.loads(line)
            for line in file
            if line.strip()
        ]


def without_markers(text):
    """Prevent replacement markers becoming sentiment features."""
    return re.sub(
        r"\[[A-Z_]+\]", " ", text, flags=re.I
    )


def baseline(text):
    """Fixed word-list baseline with a simple negation window."""
    words = re.findall(
        r"\b\w+(?:'\w+)?\b",
        without_markers(text).casefold(),
    )

    score = 0

    for index, word in enumerate(words):
        polarity = (
            int(word in POSITIVE)
            - int(word in NEGATIVE)
        )

        previous_words = words[max(0, index - 3):index]

        if any(token in NEGATORS for token in previous_words):
            polarity *= -1

        score += polarity

    if score > 0:
        return "positive"

    if score < 0:
        return "negative"

    return "neutral"


def make_model():
    """Vocabulary and weights are learned only during fit."""
    return Pipeline([
        (
            "tfidf",
            TfidfVectorizer(
                lowercase=False,
                ngram_range=(1, 2),
                sublinear_tf=True,
                min_df=1,
                max_features=15000,
                token_pattern=r"(?u)\b\w+(?:'\w+)?\b",
            ),
        ),
        (
            "classifier",
            LogisticRegression(
                alpha=1.0,
                solver="lbfgs",
                class_weight="balanced",
                max_iter=2000,
                random_state=SEED,
            ),
        ),
    ])


def class_counts(values):
    return {
        str(label): int(count)
        for label, count in Counter(values).items()
    }


def evaluate(truth, predictions, channels):
    """Overall, per-class and per-channel held-out metrics."""

    def scores(actual, predicted):
        return {
            "n": len(actual),
            "accuracy": float(
                accuracy_score(actual, predicted)
            ),
            "macro_f1": float(
                f1_score(
                    actual,
                    predicted,
                    labels=CLASSES,
                    average="macro",
                    zero_division=0,
                )
            ),
            "per_class": classification_report(
                actual,
                predicted,
                labels=CLASSES,
                output_dict=True,
                zero_division=0,
            ),
            "confusion_matrix": confusion_matrix(
                actual,
                predicted,
                labels=CLASSES,
            ).tolist(),
        }

    result = scores(truth, predictions)
    result["by_channel"] = {}

    for channel in sorted(set(channels)):
        indices = [
            index
            for index, value in enumerate(channels)
            if value == channel
        ]

        result["by_channel"][channel] = scores(
            [truth[index] for index in indices],
            [predictions[index] for index in indices],
        )

    return result


def predict_sentiment(records, model_path=None):
    """
    Inference for the notes runner.
    Records must use the saved model's cleaning setting.
    """
    path = (
        model_path
        or ROOT / "artifacts/sentiment_model.joblib"
    )

    bundle = joblib.load(path)

    if any(
        row.get("cleaning_setting") != bundle["setting"]
        for row in records
    ):
        raise ValueError(
            "Clean records using the saved model's "
            "cleaning setting first"
        )

    if not records:
        return []

    predictions = bundle["model"].predict([
        without_markers(row["text_clean"])
        for row in records
    ])

    return [
        {**row, "sentiment": str(prediction)}
        for row, prediction in zip(records, predictions)
    ]


def train():
    artifacts = ROOT / "artifacts"
    artifacts.mkdir(exist_ok=True)

    labels_path = (
        ROOT / "group_E/gold/dev_note_labels.json"
    )
    labels = json.loads(labels_path.read_text())

    variants = {
        setting: read_jsonl(
            ROOT / "out"
            / f"notes_cleaned_{setting}.jsonl"
        )
        for setting in SETTINGS
    }

    lookup = {
        setting: {
            row["note_id"]: row
            for row in rows
        }
        for setting, rows in variants.items()
    }

    ids = sorted(labels)

    if not ids:
        raise ValueError("No development labels")

    for setting in SETTINGS:
        if any(
            note_id not in lookup[setting]
            for note_id in ids
        ):
            raise ValueError(
                "A labelled note is missing "
                "from the cleaned output"
            )

    y = np.array([
        labels[note_id]["sentiment"]
        for note_id in ids
    ])

    if set(y) != set(CLASSES):
        raise ValueError(
            "Expected negative, neutral and positive labels"
        )

    channels = [
        lookup["minimal"][note_id]["channel"]
        for note_id in ids
    ]

    if any(
        labels[note_id]["channel"] != channels[index]
        for index, note_id in enumerate(ids)
    ):
        raise ValueError(
            "Label and note channels disagree"
        )

    # Group identical normalized text across members too.
    # This prevents identical text appearing in different splits.
    groups = np.array([
        hashlib.sha256(
            without_markers(
                lookup["tokens"][note_id]["text_clean"]
            ).encode()
        ).hexdigest()
        for note_id in ids
    ])

    splitter = StratifiedGroupKFold(
        n_splits=5,
        shuffle=True,
        random_state=SEED,
    )

    folds = [
        test
        for _, test in splitter.split(
            np.zeros(len(ids)), y, groups
        )
    ]

    test_indices = folds[0]
    validation_indices = folds[1]
    train_indices = np.concatenate(folds[2:])

    split = {
        "train": train_indices,
        "validation": validation_indices,
        "held_out": test_indices,
    }

    for name, indices in split.items():
        if set(y[indices]) != set(CLASSES):
            raise ValueError(
                "A split is missing a sentiment class"
            )

        for other, other_indices in split.items():
            if name != other:
                assert not (
                    set(groups[indices])
                    & set(groups[other_indices])
                )

        print(
            name + ":",
            len(indices),
            class_counts(y[indices]),
        )

    split_report = {
        "seed": SEED,
        "grouping": (
            "Identical token-setting redacted text, "
            "ignoring replacement markers; "
            "no group crosses splits."
        ),
        "splits": {
            name: [ids[index] for index in indices]
            for name, indices in split.items()
        },
        "class_counts": {
            name: class_counts(y[indices])
            for name, indices in split.items()
        },
        "unique_groups": len(set(groups)),
    }

    (artifacts / "sentiment_split.json").write_text(
        json.dumps(split_report, indent=2) + "\n"
    )

    # Compare settings using validation data only.
    validation_scores = {}

    for setting in SETTINGS:
        texts = [
            without_markers(
                lookup[setting][note_id]["text_clean"]
            )
            for note_id in ids
        ]

        model = make_model()

        model.fit(
            [texts[index] for index in train_indices],
            y[train_indices],
        )

        predictions = model.predict([
            texts[index]
            for index in validation_indices
        ])

        strong = float(
            f1_score(
                y[validation_indices],
                predictions,
                labels=CLASSES,
                average="macro",
                zero_division=0,
            )
        )

        basic = [
            baseline(texts[index])
            for index in validation_indices
        ]

        weak = float(
            f1_score(
                y[validation_indices],
                basic,
                labels=CLASSES,
                average="macro",
                zero_division=0,
            )
        )

        validation_scores[setting] = {
            "baseline_macro_f1": weak,
            "classifier_macro_f1": strong,
        }

        print(
            f"Validation {setting}: "
            f"baseline={weak:.4f}, classifier={strong:.4f}"
        )

    # SETTINGS order breaks ties.
    # Held-out scores are never used to select the setting.
    selected = max(
        SETTINGS,
        key=lambda name: validation_scores[name][
            "classifier_macro_f1"
        ],
    )

    texts = [
        without_markers(
            lookup[selected][note_id]["text_clean"]
        )
        for note_id in ids
    ]

    # After selection, refit on train + validation.
    # Held-out labels remain excluded from fitting.
    fit_indices = np.concatenate([
        train_indices,
        validation_indices,
    ])

    final_model = make_model()

    final_model.fit(
        [texts[index] for index in fit_indices],
        y[fit_indices],
    )

    held_texts = [
        texts[index] for index in test_indices
    ]
    held_truth = y[test_indices].tolist()
    held_channels = [
        channels[index] for index in test_indices
    ]

    predictions = final_model.predict(
        held_texts
    ).tolist()

    baseline_predictions = [
        baseline(text) for text in held_texts
    ]

    results = {
        "word_list": evaluate(
            held_truth,
            baseline_predictions,
            held_channels,
        ),
        "tfidf_logistic_regression": evaluate(
            held_truth,
            predictions,
            held_channels,
        ),
    }

    probabilities = final_model.predict_proba(
        held_texts
    )

    errors = []
    private_errors = []

    for position, index in enumerate(test_indices):
        if predictions[position] != held_truth[position]:
            item = {
                "note_id": ids[index],
                "channel": channels[index],
                "gold": held_truth[position],
                "predicted": predictions[position],
                "model_probability": float(
                    max(probabilities[position])
                ),
            }

            errors.append(item)

            private_errors.append({
                **item,
                "text_clean": lookup[selected][
                    ids[index]
                ]["text_clean"],
                "analysis_status": (
                    "Human explanation required; "
                    "do not tune on this held-out set."
                ),
            })

    order = lambda item: (
        -item["model_probability"],
        item["note_id"],
    )

    errors.sort(key=order)
    private_errors.sort(key=order)

    versions = {
        name: version(name)
        for name in [
            "scikit-learn",
            "numpy",
            "scipy",
            "joblib",
            "threadpoolctl",
        ]
    }

    bundle = {
        "setting": selected,
        "model": final_model,
        "classes": CLASSES,
        "versions": versions,
        "fit_note_ids": [
            ids[index] for index in fit_indices
        ],
        "seed": SEED,
    }

    joblib.dump(
        bundle,
        artifacts / "sentiment_model.joblib",
    )

    report = {
        "labelled_notes": len(ids),
        "selected_setting": selected,
        "versions": versions,
        "validation_comparison": validation_scores,
        "selection_rule": (
            "Highest validation macro-F1; "
            "settings order breaks ties."
        ),
        "final_fit_notes": len(fit_indices),
        "held_out_notes": len(test_indices),
        "held_out": results,
        "held_out_errors": errors,
        "labels_sha256": hashlib.sha256(
            labels_path.read_bytes()
        ).hexdigest(),
        "limitations": [
            "Small templated development corpus; "
            "results may not transfer to real customer notes.",
            "Macro-F1 uses the same three labels for every "
            "channel; report support alongside scores.",
            "Classifier probabilities are not calibrated "
            "confidence guarantees.",
            "Topic-quality comparison and five human "
            "error explanations remain pending.",
        ],
    }

    (artifacts / "sentiment_report.json").write_text(
        json.dumps(report, indent=2) + "\n"
    )

    output = (
        ROOT / "out/sentiment_errors_for_review.json"
    )
    output.parent.mkdir(exist_ok=True)

    output.write_text(
        json.dumps(
            private_errors,
            indent=2,
            ensure_ascii=False,
        ) + "\n"
    )

    # Apply the saved model to every original note ID.
    enriched = predict_sentiment(variants[selected])

    with (
        ROOT / "out/notes_with_sentiment.jsonl"
    ).open("w", encoding="utf-8") as file:
        for row in enriched:
            file.write(
                json.dumps(row, ensure_ascii=False)
                + "\n"
            )

    comparison_path = (
        artifacts / "notes_cleaning_comparison.json"
    )

    if comparison_path.exists():
        comparison = json.loads(
            comparison_path.read_text()
        )

        comparison["sentiment_topic_comparison"] = {
            "sentiment_validation_scores": validation_scores,
            "selected_sentiment_setting": selected,
            "topic_quality": "PENDING — coordinate with Voke",
        }

        comparison_path.write_text(
            json.dumps(comparison, indent=2) + "\n"
        )

    print("\nSelected setting:", selected)

    for name, values in results.items():
        print(
            f"Held-out {name}: "
            f"macro-F1={values['macro_f1']:.4f}, "
            f"accuracy={values['accuracy']:.4f}"
        )

    print("Held-out classifier errors:", len(errors))
    print("Model: artifacts/sentiment_model.joblib")
    print("Report: artifacts/sentiment_report.json")
    print(
        "Private error-review text: "
        "out/sentiment_errors_for_review.json"
    )
    print(
        "Enriched notes: "
        "out/notes_with_sentiment.jsonl"
    )


def main():
    parser = argparse.ArgumentParser()

    parser.add_argument(
        "--train",
        action="store_true",
    )

    parser.add_argument(
        "--input",
        type=Path,
    )

    parser.add_argument(
        "--model",
        type=Path,
        default=ROOT / "artifacts/sentiment_model.joblib",
    )

    parser.add_argument(
        "--out",
        type=Path,
        default=ROOT / "out/notes_with_sentiment.jsonl",
    )

    args = parser.parse_args()

    if args.train:
        train()

    elif args.input:
        rows = predict_sentiment(
            read_jsonl(args.input),
            args.model,
        )

        args.out.parent.mkdir(
            parents=True, exist_ok=True
        )

        with args.out.open(
            "w", encoding="utf-8"
        ) as file:
            for row in rows:
                file.write(
                    json.dumps(
                        row,
                        ensure_ascii=False,
                    ) + "\n"
                )

        print(
            "Predictions written:",
            len(rows),
            args.out,
        )

    else:
        parser.error(
            "Use --train, or --input with cleaned notes "
            "for inference"
        )


if __name__ == "__main__":
    main()