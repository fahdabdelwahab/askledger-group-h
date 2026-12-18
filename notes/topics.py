"""R12: topics with NMF on TF-IDF, K chosen with evidence, a residual bucket.

Unit of analysis: content sentences (after cleaning, administrative sentences removed). A note's
topic is the topic of its FIRST content sentence: the notes are written reason-first ("Member
contests the ATM fee ... Gave the member our savings rates"), so the first sentence says why the
member got in touch. A sentence whose strongest topic weight is below a threshold goes to the
residual topic (-1 inside the model, published as the last topic number).

choose_k() sweeps K and reports, per K:
    coherence   mean NPMI of each topic's top-10 terms, from sentence co-occurrence (higher = terms belong together)
    stability   mean best-match cosine between topic-term vectors of models fitted with different seeds (higher = reproducible)
    error       NMF reconstruction error (lower; always falls as K grows, so it is not used alone)
"""
import math
from itertools import combinations

import numpy as np
from sklearn.decomposition import NMF
from sklearn.feature_extraction.text import ENGLISH_STOP_WORDS, TfidfVectorizer

STOP = set(ENGLISH_STOP_WORDS) | {"member", "client", "says", "asked", "wants", "gave", "said", "name", "date",
                                  "account", "phone", "email", "loan_id",
                                  # generic words that glued unrelated sentence families together (see DECISIONS.md)
                                  "asks", "month", "year", "today", "time", "week", "weeks", "last", "new", "money",
                                  "member's", "members", "wanted", "know", "enquired", "really", "extremely", "very"}


def vectorizer(min_df=3):
    return TfidfVectorizer(stop_words=list(STOP), ngram_range=(1, 2), min_df=min_df, max_df=0.5,
                           token_pattern=r"(?u)\b[a-z][a-z]+\b", sublinear_tf=True)


def fit(sentences, k, seed=0, vec=None):
    vec = vec or vectorizer()
    X = vec.fit_transform(sentences)
    model = NMF(n_components=k, init="nndsvda", random_state=seed, max_iter=600, l1_ratio=0.0)
    W = model.fit_transform(X)
    return {"vec": vec, "X": X, "model": model, "W": W, "terms": np.array(vec.get_feature_names_out())}


def top_terms(fitted, n=10):
    H = fitted["model"].components_
    return [list(fitted["terms"][np.argsort(-H[k])[:n]]) for k in range(H.shape[0])]


def npmi_coherence(tops, sentences):
    """Mean NPMI over term pairs of each topic, document = sentence (unigrams and bigrams by substring)."""
    docs = [" " + s + " " for s in sentences]
    n = len(docs)
    cache = {}

    def df(term):
        if term not in cache:
            cache[term] = {i for i, d in enumerate(docs) if f" {term} " in d or (" " in term and term in d)}
        return cache[term]

    scores = []
    for terms in tops:
        vals = []
        for a, b in combinations(terms, 2):
            da, db = df(a), df(b)
            both = len(da & db)
            if not da or not db:
                continue
            if both == 0:
                vals.append(-1.0)
                continue
            p_ab, p_a, p_b = both / n, len(da) / n, len(db) / n
            pmi = math.log(p_ab / (p_a * p_b))
            vals.append(pmi / -math.log(p_ab) if p_ab < 1 else 1.0)
        scores.append(float(np.mean(vals)) if vals else 0.0)
    return float(np.mean(scores)), scores


def stability(sentences, k, seeds=(0, 1, 2)):
    vec = vectorizer()
    X = vec.fit_transform(sentences)
    Hs = []
    for s in seeds:
        m = NMF(n_components=k, init="random", random_state=s, max_iter=600)
        m.fit(X)
        H = m.components_
        Hs.append(H / (np.linalg.norm(H, axis=1, keepdims=True) + 1e-12))
    sims = []
    for a, b in combinations(range(len(Hs)), 2):
        C = Hs[a] @ Hs[b].T
        sims.append(float(np.mean(C.max(axis=1))))
    return float(np.mean(sims))


def choose_k(sentences, ks):
    rows = []
    for k in ks:
        f = fit(sentences, k)
        coh, _ = npmi_coherence(top_terms(f), sentences)
        rows.append({"k": k, "coherence": round(coh, 4), "stability": round(stability(sentences, k), 4),
                     "error": round(float(f["model"].reconstruction_err_), 3)})
    return rows


def assign(fitted, sentences, threshold):
    """Topic per sentence; -1 (residual) when the strongest weight is below threshold."""
    W = fitted["model"].transform(fitted["vec"].transform(sentences))
    best = W.argmax(axis=1)
    strength = W.max(axis=1)
    return np.where(strength >= threshold, best, -1), strength
