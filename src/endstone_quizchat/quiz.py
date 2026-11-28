"""Logika murni kuis (tanpa dependensi Endstone) supaya mudah dites."""
from __future__ import annotations

import random
import re
import unicodedata
from dataclasses import dataclass, field
from pathlib import Path
from typing import Dict, List, Optional, Set, Tuple

DIFFICULTIES: Tuple[str, ...] = ("easy", "medium", "hard", "ultrahard")

_DIFF_ALIASES = {
    "easy": "easy",
    "medium": "medium",
    "hard": "hard",
    "ultra": "ultrahard",
    "ultrahard": "ultrahard",
    "ultra_hard": "ultrahard",
    "ultra-hard": "ultrahard",
    "ultra hard": "ultrahard",
}

LETTERS = "ABCD"


def normalize_difficulty(value: str) -> Optional[str]:
    return _DIFF_ALIASES.get(str(value).strip().lower())


def normalize(text: str) -> str:
    """Huruf kecil, tanpa aksen/tanda baca, spasi dirapikan.
    'Fire/Flying', 'fire  flying', 'Pokémon' -> 'fire flying', 'fire flying', 'pokemon'."""
    text = unicodedata.normalize("NFKD", str(text))
    text = "".join(c for c in text if not unicodedata.combining(c))
    text = re.sub(r"[\W_]+", " ", text.casefold())
    return " ".join(text.split())


@dataclass
class Question:
    text: str
    answer: str
    wrong: List[str]
    difficulty: str


@dataclass
class ActiveQuiz:
    question: Question
    options: List[str]                 # sudah diacak
    show_options: bool
    failed: Set[str] = field(default_factory=set)   # uuid pemain yang sudah salah
    winners: Dict[str, str] = field(default_factory=dict)  # uuid -> nama
    timeout_task: object = None

    def check(self, message: str) -> Optional[bool]:
        """True = benar, False = salah, None = pesan kosong (bukan jawaban)."""
        n = normalize(message)
        if not n:
            return None
        correct = normalize(self.question.answer)
        if self.show_options and len(n) == 1 and n.upper() in LETTERS[: len(self.options)]:
            chosen = self.options[LETTERS.index(n.upper())]
            return normalize(chosen) == correct
        return n == correct


def load_questions(path: Path) -> Tuple[Dict[str, List[Question]], List[str]]:
    """Format baris: pertanyaan|benar|salah1|salah2|salah3|tingkat"""
    result: Dict[str, List[Question]] = {d: [] for d in DIFFICULTIES}
    warnings: List[str] = []
    with open(path, "r", encoding="utf-8-sig") as f:
        for no, raw in enumerate(f, 1):
            line = raw.strip()
            if not line or line.startswith("#"):
                continue
            parts = [p.strip() for p in line.split("|")]
            if len(parts) != 6:
                warnings.append(f"baris {no}: harus 6 kolom dipisah '|' (ditemukan {len(parts)})")
                continue
            q, ans, w1, w2, w3, diff = parts
            d = normalize_difficulty(diff)
            if d is None:
                warnings.append(f"baris {no}: tingkat '{diff}' tidak dikenal")
                continue
            if not q or not ans:
                warnings.append(f"baris {no}: pertanyaan/jawaban kosong")
                continue
            result[d].append(Question(q, ans, [w for w in (w1, w2, w3) if w], d))
    return result, warnings


class QuestionPicker:
    """Mengambil pertanyaan acak tanpa pengulangan sampai semuanya sudah keluar."""

    def __init__(self, pool: Dict[str, List[Question]]):
        self.pool = pool
        self._bags: Dict[str, List[Question]] = {d: [] for d in pool}

    def pick_difficulty(self, weights: Dict[str, float]) -> Optional[str]:
        choices = [(d, float(weights.get(d, 0))) for d in DIFFICULTIES if self.pool.get(d)]
        choices = [(d, w) for d, w in choices if w > 0]
        if not choices:
            return None
        return random.choices([d for d, _ in choices], weights=[w for _, w in choices])[0]

    def pick(self, difficulty: str) -> Optional[Question]:
        if not self.pool.get(difficulty):
            return None
        if not self._bags[difficulty]:
            bag = list(self.pool[difficulty])
            random.shuffle(bag)
            self._bags[difficulty] = bag
        return self._bags[difficulty].pop()


def build_options(q: Question) -> List[str]:
    opts = [q.answer] + list(q.wrong)
    random.shuffle(opts)
    return opts[: len(LETTERS)]
