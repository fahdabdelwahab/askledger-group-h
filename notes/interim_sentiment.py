"""INTERIM sentiment (Voke) so analyze_notes.py runs before Fahd's notes/sentiment.py is merged (R11 is Fahd's).

Two models, as the brief asks:
  WordListSentiment  baseline: count positive and negative cue words per note
  LearnedSentiment   TF-IDF (1-2 grams) + logistic regression, class_weight='balanced' for the
                     imbalance (dev labels: 295 negative / 182 neutral / 123 positive)
Both read the cleaned text (setting 2 or 3) and predict negative / neutral / positive.
"""
import re

import numpy as np
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import LogisticRegression
from sklearn.pipeline import make_pipeline

POS = {"happy", "pleased", "grateful", "thanked", "thanks", "delighted", "thrilled", "relieved", "reassured", "glad",
       "content", "praised", "complimented", "spoke well", "approved", "green light", "on track", "stay", "stayed",
       "renewed", "courtesy", "waived", "satisfied", "thankful", "recovered", "back at work"}
NEG = {"frustrated", "fed up", "irritated", "irked", "displeased", "dissatisfied", "bothered", "annoyed", "upset", "angry", "unhappy", "not satisfied", "dislikes",
       "complained", "dismissive", "curt", "short with", "declined", "turned down", "not get approved", "too low",
       "disputes", "contests", "objects", "refund", "fears", "skimmed", "worried", "anxious", "concerned", "struggling",
       "tight", "stretched", "lost their job", "laid off", "out of work", "behind", "missed", "leave", "moving",
       "shut", "close the", "waited", "unserved", "left before", "keeps failing", "will not work", "fails",
       "could not help", "dragged", "difficulty", "cannot", "can't", "did not make", "demands"}


class WordListSentiment:
    name = "word list"

    def fit(self, texts, labels):
        return self

    def predict(self, texts):
        out = []
        for t in texts:
            t = t.lower()
            pos = sum(len(re.findall(rf"\b{re.escape(w)}", t)) for w in POS)
            neg = sum(len(re.findall(rf"\b{re.escape(w)}", t)) for w in NEG)
            out.append("negative" if neg > pos else "positive" if pos > neg else "neutral")
        return np.array(out)


class LearnedSentiment:
    name = "tf-idf + logistic regression (balanced)"

    def __init__(self, C=4.0):
        self.model = make_pipeline(
            TfidfVectorizer(ngram_range=(1, 2), min_df=2, sublinear_tf=True, token_pattern=r"(?u)\b[a-z][a-z']+\b"),
            LogisticRegression(C=C, class_weight="balanced", max_iter=2000))

    def fit(self, texts, labels):
        self.model.fit(texts, labels)
        return self

    def predict(self, texts):
        return self.model.predict(texts)
