"""Cuts a message into the word pieces that the transformer knows and turns them into numbers."""

import unicodedata
from functools import cache
from pathlib import Path

import numpy as np

FOLDER = Path(__file__).parent / "artifacts"
LENGTH = 72  # longer messages are cut, 95 of 100 are shorter


@cache
def load_pieces() -> dict[str, int]:
    lines = (FOLDER / "pieces.txt").read_text(encoding="utf-8").splitlines()
    return {piece: number for number, piece in enumerate(lines)}


def split_words(text: str) -> list[str]:
    """Small letters without accents. Every punctuation mark is a word of its own."""
    text = unicodedata.normalize("NFD", text.lower())
    letters = []
    for letter in text:
        kind = unicodedata.category(letter)
        if kind == "Mn":
            continue
        is_mark = kind.startswith("P") or (letter.isascii() and not letter.isalnum())
        letters.append(f" {letter} " if is_mark and not letter.isspace() else letter)
    return "".join(letters).split()


def split_pieces(word: str) -> list[int]:
    """WordPiece: always take the longest piece that is in the list, "potholes" becomes "pot", "##holes"."""
    pieces, numbers, start = load_pieces(), [], 0
    if len(word) > 100:
        return [pieces["[UNK]"]]
    while start < len(word):
        end = len(word)
        while end > start:
            piece = ("##" if start else "") + word[start:end]
            if piece in pieces:
                break
            end -= 1
        if end == start:
            return [pieces["[UNK]"]]
        numbers.append(pieces[piece])
        start = end
    return numbers


def to_numbers(words: list[str]) -> np.ndarray:
    pieces = load_pieces()
    numbers = [number for word in words for number in split_pieces(word)][: LENGTH - 2]
    row = np.zeros(LENGTH, np.int32)
    row[: len(numbers) + 2] = [pieces["[CLS]"], *numbers, pieces["[SEP]"]]
    return row
