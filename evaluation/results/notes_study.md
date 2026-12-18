# Notes text study (R10) and choice of K (R12)

Sentiment is scored on the fixed 150-note hold-out; models trained on the other 450 labelled notes.
Topics: NMF on content sentences of the 5,000 distinct notes.

## Three text-processing settings

| Setting | Sentiment macro-F1 (LR) | Sentiment macro-F1 (word list) | Topic coherence (NPMI, K=30) | Topic stability | Topic outside NMI | Vocabulary |
|---|---|---|---|---|---|---|
| 1: raw: lower-case only | 0.976 | 0.916 | 0.44 | 0.96 | 0.306 | 1514 |
| 2: clean: personal data placeholders, prefixes and administrative sentences removed, abbreviations expanded | 0.982 | 0.916 | 0.554 | 0.961 | 0.52 | 801 |
| 3: clean + typo repair (rare word -> frequent word one edit away) + light stemming | 0.982 | 0.705 | 0.586 | 0.944 | 0.506 | 730 |

## Choice of K (setting 2)

| K | Coherence (NPMI) | Stability | Outside NMI | Reconstruction error |
|---|---|---|---|---|
| 10 | 0.397 | 0.939 | 0.318 | 71.46 |
| 14 | 0.555 | 0.929 | 0.316 | 66.61 |
| 18 | 0.515 | 0.928 | 0.388 | 63.17 |
| 22 | 0.548 | 0.919 | 0.427 | 59.86 |
| 26 | 0.604 | 0.936 | 0.468 | 56.84 |
| 28 | 0.554 | 0.938 | 0.495 | 55.4 |
| 30 | 0.554 | 0.961 | 0.52 | 54.0 |
| 32 | 0.512 | 0.956 | 0.527 | 52.56 |
| 34 | 0.523 | 0.971 | 0.545 | 51.22 |
| 38 | 0.506 | 0.942 | 0.529 | 48.78 |
