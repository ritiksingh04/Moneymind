"""AI expense categorisation.

Three layers, most specific first:
1. Personal memory - if the user has corrected a similar description before,
   reuse their category.
2. ML model - TF-IDF (word + character n-grams) fed into logistic regression,
   trained on seed data. Character n-grams cope with merchant names and
   UPI-style strings ("UPI-ZOMATO LTD").
3. LLM fallback - when the model is unsure and an API key is configured.
"""
import re
from dataclasses import dataclass
from functools import lru_cache

from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import LogisticRegression
from sklearn.pipeline import FeatureUnion, Pipeline

from ..data.training_data import TRAINING_DATA
from ..schemas import CATEGORIES
from . import llm

LOW_CONFIDENCE = 0.30  # below this, ask the LLM if one is configured
UNKNOWN_BELOW = 0.18  # below this (and no LLM), file it under "Other"
_NOISE = re.compile(r"\b(upi|neft|imps|rtgs|pos|txn|ref|payment|paid|to|ltd|pvt|india|order|ach)\b|[^a-z ]")


def normalize(text: str) -> str:
    text = _NOISE.sub(" ", text.lower())
    return re.sub(r"\s+", " ", text).strip()


@dataclass
class Prediction:
    category: str
    confidence: float
    source: str  # ai|llm|user
    alternatives: list[tuple[str, float]]


@lru_cache(maxsize=1)
def _model() -> Pipeline:
    texts = [normalize(t) for t, _ in TRAINING_DATA]
    labels = [c for _, c in TRAINING_DATA]
    features = FeatureUnion(
        [
            ("words", TfidfVectorizer(analyzer="word", ngram_range=(1, 2), sublinear_tf=True)),
            ("chars", TfidfVectorizer(analyzer="char_wb", ngram_range=(2, 4), sublinear_tf=True)),
        ]
    )
    pipe = Pipeline([("features", features), ("clf", LogisticRegression(C=8, max_iter=2000))])
    pipe.fit(texts, labels)
    return pipe


def _from_memory(description: str, memory: dict[str, str]) -> str | None:
    """memory maps normalised description -> category the user chose."""
    key = normalize(description)
    if not key:
        return None
    if key in memory:
        return memory[key]
    # match on the first significant word (usually the merchant)
    first = key.split()[0]
    if len(first) >= 4:
        for past, cat in memory.items():
            if past.split() and past.split()[0] == first:
                return cat
    return None


def _ask_llm(description: str, amount: float | None) -> str | None:
    prompt = (
        f"Categorise this Indian bank/UPI transaction: '{description}'"
        + (f" (amount Rs {amount:,.0f})" if amount else "")
        + f".\nChoose exactly one of: {', '.join(CATEGORIES)}.\nReply with the category name only."
    )
    answer = llm.complete(prompt, system="You categorise personal expenses.", max_tokens=20)
    if not answer:
        return None
    for cat in CATEGORIES:
        if cat.lower() == answer.strip().strip(".").lower():
            return cat
    return None


def categorize(description: str, amount: float | None = None, memory: dict[str, str] | None = None) -> Prediction:
    if memory:
        remembered = _from_memory(description, memory)
        if remembered:
            return Prediction(remembered, 1.0, "user", [])

    text = normalize(description)
    if not text:
        return Prediction("Other", 0.0, "ai", [])

    model = _model()
    probs = model.predict_proba([text])[0]
    ranked = sorted(zip(model.classes_, probs), key=lambda p: p[1], reverse=True)
    best, conf = ranked[0]
    alternatives = [(c, round(float(p), 3)) for c, p in ranked[1:4]]

    if conf < LOW_CONFIDENCE and llm.llm_enabled():
        llm_cat = _ask_llm(description, amount)
        if llm_cat:
            return Prediction(llm_cat, round(float(conf), 3), "llm", alternatives)

    if conf < UNKNOWN_BELOW:  # nothing it recognises - don't guess
        return Prediction("Other", round(float(conf), 3), "ai", [(str(best), round(float(conf), 3))] + alternatives[:2])

    return Prediction(str(best), round(float(conf), 3), "ai", alternatives)
