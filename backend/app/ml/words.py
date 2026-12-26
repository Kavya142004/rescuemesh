"""The second opinion: a simple model that counts words and pairs of words (TF-IDF and logistic regression).

The transformer understands meaning, this model remembers exact words like "tarpaulin". Their mean is better than each of them.
scikit-learn trains it (ml/train_triage.py). The application only needs these few lines and one file with numbers.
"""

from collections import Counter
from functools import lru_cache
from pathlib import Path

import numpy as np

FILE = Path(__file__).parent / "artifacts/words.npz"


def find_terms(words: list[str]) -> list[str]:
    """The words, and all pairs of neighbours like "no water"."""
    words = [word for word in words if word.isalnum()]
    return words + [f"{a} {b}" for a, b in zip(words, words[1:], strict=False)]


@lru_cache
def load_words() -> tuple[dict[str, int], np.ndarray, np.ndarray, np.ndarray]:
    with np.load(FILE) as file:
        places = {term: i for i, term in enumerate(file["terms"].tolist())}
        return places, file["idf"], file["weights"], file["bias"]


def ask_words(messages: list[list[str]]) -> np.ndarray:
    """One row for each message with the chance of each need."""
    places, idf, weights, bias = load_words()
    rows = []
    for words in messages:
        counts = Counter(places[term] for term in find_terms(words) if term in places)
        columns = np.fromiter(counts, int, len(counts))
        values = (1 + np.log(np.fromiter(counts.values(), float, len(counts)))) * idf[columns]
        length = np.linalg.norm(values) or 1
        rows.append(weights[:, columns] @ (values / length) + bias)
    return 1 / (1 + np.exp(-np.stack(rows)))
