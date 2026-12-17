# Group H Sentiment Evaluation and Error Analysis

## Evaluation approach

Source: group_H/notes/notes_dev.jsonl.
Labels: group_H/gold/dev_note_labels.json.

The 600 labelled development notes were divided into:
- Training: 359 notes.
- Validation: 120 notes.
- Held-out evaluation: 121 notes.

Equivalent normalized texts were grouped to prevent those groups
from appearing in different splits. Grouping can produce unequal
split sizes.

Minimal, lowercase and token preprocessing each achieved validation
macro-F1 of 0.9780 for the classifier and 0.5634 for the baseline.

Minimal was selected using the predefined tie-breaking order.
The final classifier was fitted on training plus validation:
479 notes. The 121 held-out notes were excluded from fitting.

## Held-out results

| Model | Macro-F1 | Accuracy |
|---|---:|---:|
| Word-list baseline | 0.5223 | 0.5041 |
| TF-IDF with logistic regression | 0.9927 | 0.9917 |

The classifier correctly classified 120 of 121 held-out notes.
Its single error was a negative note predicted as neutral.

Per-class and per-channel metrics, including support counts,
are recorded in artifacts/sentiment_report.json.

## Five verified error examples

These are one classifier error and four word-list baseline errors.

| Note ID | Model | Gold | Predicted | Interpretation |
|---|---|---|---|---|
| n02815 | TF-IDF classifier | negative | neutral | A wire-transfer fee dispute is followed by factual RRSP and TFSA questions. The neutral financial-inquiry wording may have weakened the negative prediction. |
| n00015 | Word-list baseline | negative | neutral | A duplicated ATM fee and refund request express dissatisfaction through banking context rather than an explicit negative word recognized by the baseline. |
| n00383 | Word-list baseline | positive | neutral | Gratitude is expressed through “thanked.” The fixed word list does not recognize this inflected form as positive. |
| n00396 | Word-list baseline | negative | neutral | Job loss, a request to postpone instalments and a duplicated fee convey hardship and dissatisfaction. The baseline misses these contextual and multiword expressions. |
| n00404 | Word-list baseline | negative | neutral | Planning to move accounts to another credit union expresses dissatisfaction and attrition intent without an explicit negative word recognized by the baseline. |

The classifier explanation is an interpretation of the text,
not a proven cause of the prediction.

No model changes were made based on these held-out examples.

## Cleaning observations

All three settings preserve 5,100 original note IDs and map them
to 5,000 canonical notes, linking 100 duplicates.

Configured residual-pattern checks found zero matches.
These checks do not guarantee detection of every possible
type of personal information.

The supplied phone-note count is 424.
An independent count using the pattern
\b\d{3}-\d{3}-\d{4}\b finds 450 notes.

This discrepancy is recorded without changing the source data
or forcing the measured count to match the supplied count.
Its cause has not been established.

## Limitations

The held-out results describe a small development-data sample.
They do not establish performance on the professor's hidden set
or unrestricted real-world notes.

Small channel subsets require cautious interpretation.
Classifier probabilities are not calibrated confidence guarantees.

Future improvements could address domain phrases, inflections
and mixed sentiment. Develop changes using training/validation
data and assess them on a fresh evaluation set.

Sentiment comparisons across preprocessing settings are complete.
Topic-quality comparisons remain pending integration with Voke.

Previous Group E scores and error examples are historical and
must not be reported as Group H results.