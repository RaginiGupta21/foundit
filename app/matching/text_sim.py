"""Text similarity: normalisation + TF-IDF (word and character n-grams) + cosine.

Pure Python/sklearn code, no web imports.
Character n-grams make the score tolerant to typos ("samsng" ~ "samsung");
the synonym map bridges vocabulary gaps ("earbuds" ~ "earphones", "purse" ~ "wallet").
"""
import difflib
import re

import numpy as np
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics.pairwise import cosine_similarity

STOPWORDS = {
    "a", "an", "the", "and", "or", "of", "in", "on", "at", "near", "to", "is", "was", "it", "its",
    "my", "me", "i", "we", "with", "has", "have", "had", "for", "this", "that", "there", "some",
    "found", "lost", "last", "seen", "left", "got", "from", "by", "very", "one", "please", "pls",
    "someone", "somebody", "kindly", "help", "contact", "if", "you", "your", "who", "be", "are",
}

# canonical forms (keys are singular/stemmed). Extend freely - it is the cheapest accuracy win.
SYNONYMS = {
    "earbud": "earphone", "airpod": "airpods earphone apple", "headphone": "earphone",
    "headset": "earphone", "earpod": "earphone", "buds": "earphone",
    "purse": "wallet", "billfold": "wallet", "cardholder": "wallet",
    "cellphone": "phone", "mobile": "phone", "smartphone": "phone", "handset": "phone",
    "iphone": "iphone phone apple", "galaxy": "galaxy phone samsung",
    "flask": "bottle", "tumbler": "bottle", "sipper": "bottle", "bottel": "bottle",
    "backpack": "bag backpack", "rucksack": "bag backpack", "satchel": "bag", "sack": "bag",
    "keychain": "key", "keyring": "key", "chabi": "key", "chaabi": "key", "chaabiyan": "key",
    "spectacle": "glass", "spec": "glass", "eyeglass": "glass", "sunglass": "glass",
    "pendrive": "pendrive", "usb": "pendrive", "flashdrive": "pendrive",
    "adapter": "charger", "adaptor": "charger", "powerbank": "charger",
    "copy": "notebook", "diary": "notebook", "register": "notebook",
    "sweatshirt": "hoodie", "jumper": "hoodie", "sweater": "hoodie", "pullover": "hoodie",
    "idcard": "id card", "icard": "id card", "identity": "id", "lanyard": "lanyard id",
    "navy": "blue", "maroon": "red", "crimson": "red", "violet": "purple", "golden": "gold",
    "gray": "grey", "silver": "grey silver", "kala": "black", "neela": "blue", "laal": "red",
    "safed": "white", "hara": "green", "peela": "yellow",
    "cracked": "crack", "broken": "crack", "shattered": "crack",
    "calc": "calculator",
}


def stem(w: str) -> str:
    """Tiny suffix stripper (keeps the project free of NLTK downloads)."""
    if len(w) <= 3:
        return w
    if w.endswith("ies") and len(w) > 4:
        return w[:-3] + "y"
    if w.endswith(("sses", "xes", "zes", "ches", "shes")):
        return w[:-2]
    if w.endswith("s") and not w.endswith(("ss", "us", "is")):
        return w[:-1]
    return w


def tokenize(text: str) -> list[str]:
    toks = re.findall(r"[^\W_]+", (text or "").lower())
    out: list[str] = []
    for t in toks:
        base = stem(t)
        mapped = SYNONYMS.get(t) or SYNONYMS.get(base) or base
        for piece in mapped.split():
            if piece in STOPWORDS or len(piece) < 2:
                continue
            out.append(stem(piece))
    return out


def preprocess(text: str) -> str:
    return " ".join(tokenize(text))


def shared_terms(a: str, b: str, limit: int = 6) -> list[str]:
    """Informative words both texts share - used to *explain* a match."""
    inter = set(tokenize(a)) & set(tokenize(b))
    return sorted(inter, key=lambda w: (-len(w), w))[:limit]


class TextMatcher:
    """Fit TF-IDF on a corpus, then score any two lists of texts."""

    def __init__(self, word_weight: float = 0.6):
        self.word_weight = word_weight
        self.word = TfidfVectorizer(ngram_range=(1, 2), sublinear_tf=True)
        self.char = TfidfVectorizer(analyzer="char_wb", ngram_range=(3, 5), sublinear_tf=True)
        self.fitted = False

    def fit(self, corpus: list[str]) -> "TextMatcher":
        docs = [preprocess(t) for t in corpus]
        try:
            self.word.fit(docs)
            self.char.fit(docs)
            self.fitted = True
        except ValueError:          # empty vocabulary
            self.fitted = False
        return self

    def similarity(self, a_texts: list[str], b_texts: list[str]) -> np.ndarray:
        """Matrix [len(a), len(b)] with values in [0, 1]."""
        if not self.fitted or not a_texts or not b_texts:
            return np.zeros((len(a_texts), len(b_texts)))
        a = [preprocess(t) for t in a_texts]
        b = [preprocess(t) for t in b_texts]
        sw = cosine_similarity(self.word.transform(a), self.word.transform(b))
        sc = cosine_similarity(self.char.transform(a), self.char.transform(b))
        return np.clip(self.word_weight * sw + (1 - self.word_weight) * sc, 0.0, 1.0)


def text_similarity(a: str, b: str, corpus: list[str] | None = None) -> float:
    """Convenience for one pair."""
    m = TextMatcher().fit(corpus or [a, b])
    return float(m.similarity([a], [b])[0, 0])


def answer_similarity(a: str, b: str) -> float:
    """Helper for the finder: how close is a claimant's answer to the secret answer?
    Not used for automatic decisions - the finder always decides."""
    ta, tb = set(tokenize(a)), set(tokenize(b))
    jacc = len(ta & tb) / len(ta | tb) if ta and tb else 0.0
    seq = difflib.SequenceMatcher(None, preprocess(a), preprocess(b)).ratio()
    return float(max(jacc, seq))
