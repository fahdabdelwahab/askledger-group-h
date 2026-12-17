# Sentiment Evaluation and Error Analysis

## Evaluation approach

The 600 labelled development notes were divided into:
- Training: 360 notes.
- Validation: 120 notes.
- Held-out evaluation: 120 notes.

Equivalent normalized texts were grouped to prevent those groups
from appearing in different splits.

Three preprocessing settings were compared on validation data:
minimal, lowercase and tokens. All achieved the same classifier
validation macro-F1 of 0.9925. Minimal was selected using the
predefined tie-breaking order.

The selected classifier was then fitted on the combined training
and validation sets (480 notes). The 120 held-out notes were
excluded from fitting.

## Held-out results

| Model | Macro-F1 | Accuracy |
|---|---:|---:|
| Word-list baseline | 0.5411 | 0.5250 |
| TF-IDF with logistic regression | 0.9774 | 0.9833 |

The classifier correctly classified 118 of 120 held-out notes.
Both classifier errors were positive email notes predicted as neutral.

## Five verified error examples

These examples include two classifier errors and three baseline
errors. They are not five errors from the classifier.

| Note ID | Model | Gold label | Prediction | Interpretation |
|---|---|---|---|---|
| n00602 | TF-IDF classifier | positive | neutral | The note expresses gratitude for an explanation, followed by a factual discussion of fees and packages. The factual context may have outweighed the positive wording. |
| n00256 | TF-IDF classifier | positive | neutral | The note mentions a courtesy fee reversal and gratitude, followed by factual RRSP and TFSA questions. The mixed content may have weakened the positive prediction. |
| n00004 | Word-list baseline | negative | neutral | The note disputes an ATM fee and requests its reversal. The baseline misses this domain-specific expression of dissatisfaction. |
| n00008 | Word-list baseline | negative | neutral | The note describes a declined loan and being “fed up.” The baseline does not capture this multiword negative expression. |
| n00859 | Word-list baseline | positive | neutral | Staying after a rate review and renewing a GIC imply a positive outcome without an explicit positive word recognized by the baseline. |

The classifier explanations are interpretations of the text,
not proven causes of its predictions.

## Results by channel

| Channel | Held-out notes | Classifier macro-F1 |
|---|---:|---:|
| Branch | 41 | 1.0000 |
| Chat | 17 | 1.0000 |
| Email | 25 | 0.9074 |
| Phone | 37 | 1.0000 |

## Limitations and next steps

These results describe a small development-data holdout.
They do not establish performance on the professor's hidden set
or on unrestricted real-world notes.

The email subset contains only 25 notes, so its score should be
interpreted cautiously.

Potential future improvements include better handling of mixed
sentiment and domain-specific phrases. Any changes should be
developed using training and validation data, with a fresh
evaluation set for assessing improvements.

The held-out examples were inspected for error analysis.
No model changes were made based on this inspection.

Sentiment comparisons across preprocessing settings are complete.
Topic-quality comparisons remain pending integration with Voke.