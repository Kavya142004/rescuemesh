"""Reads a message: which help does it ask for, how urgent is it, and for how many people?"""

import json
import re
from functools import lru_cache
from pathlib import Path

import numpy as np
import onnxruntime

from app.ml.pieces import LENGTH, split_words, to_numbers
from app.ml.words import ask_words

FOLDER = Path(__file__).parent / "artifacts"
LIFE, BASIC, INFORMATION = 1, 2, 3
BASIC_NEEDS = {"water", "food", "shelter"}
NUMBER_WORDS = [
    "one",
    "two",
    "three",
    "four",
    "five",
    "six",
    "seven",
    "eight",
    "nine",
    "ten",
    "eleven",
    "twelve",
]
PEOPLE = "people|persons?|children|child|kids?|babies|baby|women|woman|men|man|families|family|workers?|patients?|students?"
COUNT = re.compile(rf"\b(\d{{1,6}}|{'|'.join(NUMBER_WORDS)})\s+(?:[a-z]+\s+)?({PEOPLE})\b")


@lru_cache
def load_model() -> onnxruntime.InferenceSession:
    return onnxruntime.InferenceSession(FOLDER / "triage.onnx", providers=["CPUExecutionProvider"])


@lru_cache
def load_model_card() -> dict:
    return json.loads((FOLDER / "model_card.json").read_text())


def ask(messages: list[list[str]]) -> np.ndarray:
    """One row for each message (a list of words) with the chance of each need: the mean of two models."""
    numbers = np.stack([to_numbers(words) for words in messages])
    meaning = load_model().run(None, {"numbers": numbers})[0]
    return (meaning + ask_words(messages)) / 2


def find_reasons(text: str) -> list[str]:
    """The words that the answer depends on: leave out one word after the other and ask again."""
    words = split_words(text)[:LENGTH]
    places = [i for i, word in enumerate(words) if word.isalnum()]
    if not places:
        return []
    everything, *others = ask([words, *(words[:i] + words[i + 1 :] for i in places)])
    found = everything >= np.array(list(load_model_card()["limits"].values()))
    if not found.any():
        return []
    losses = ((everything - np.array(others)) / everything)[:, found].max(1)
    best = [places[i] for i in np.argsort(-losses)[:4] if losses[i] > 0.15]
    return [words[i] for i in sorted(best)]


def read_message(text: str) -> tuple[list[str], int]:
    """The needs (the most certain first) and the priority from 1 (life in danger) to 3."""
    words = split_words(text)
    if not any(word.isalnum() for word in words):
        return [], INFORMATION
    chances = ask([words])[0]
    limits = load_model_card()["limits"]
    found = {
        need: chances[i] / limit
        for i, (need, limit) in enumerate(limits.items())
        if chances[i] >= limit
    }
    in_danger = (
        found.pop("life", None) is not None
    )  # an own output, because this question is the most important
    needs = sorted(found, key=found.get, reverse=True)
    return needs, LIFE if in_danger else BASIC if BASIC_NEEDS & set(needs) else INFORMATION


def count_people(text: str) -> str | None:
    """The largest group in the text: "two children and 40 people" gives "40 people"."""
    groups = [
        (NUMBER_WORDS.index(number) + 1 if number in NUMBER_WORDS else int(number), who)
        for number, who in COUNT.findall(text.lower().replace(",", ""))
    ]
    return "{} {}".format(*max(groups)) if groups else None
