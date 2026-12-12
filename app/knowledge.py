"""Tiny retrieval layer (the "R" in RAG).

The FAQ is split into sections and indexed with TF-IDF. Implemented by hand on
purpose: no external ML dependency, easy to explain in an interview, and good
enough for a knowledge base of a few dozen passages.
"""

from __future__ import annotations

import math
import re
import unicodedata
from collections import Counter
from dataclasses import dataclass

STOPWORDS = {
    "a",
    "o",
    "as",
    "os",
    "de",
    "da",
    "do",
    "das",
    "dos",
    "e",
    "em",
    "no",
    "na",
    "nos",
    "nas",
    "um",
    "uma",
    "para",
    "por",
    "com",
    "que",
    "se",
    "ao",
    "aos",
    "é",
    "qual",
    "quais",
    "quanto",
    "como",
    "vocês",
    "voces",
    "vcs",
    "tem",
    "têm",
    "meu",
    "minha",
    "eu",
    "me",
    "oi",
    "ola",
    "olá",
}


def normalize(text: str) -> list[str]:
    """Lowercase, strip accents and split into tokens without stopwords."""
    text = unicodedata.normalize("NFKD", text.lower())
    text = "".join(ch for ch in text if not unicodedata.combining(ch))
    tokens = re.findall(r"[a-z0-9]+", text)
    stop = {
        "".join(c for c in unicodedata.normalize("NFKD", w) if not unicodedata.combining(c))
        for w in STOPWORDS
    }
    return [t[:-1] if len(t) > 4 and t.endswith("s") else t for t in tokens if t not in stop]


@dataclass
class Passage:
    title: str
    text: str


class KnowledgeBase:
    def __init__(self, passages: list[Passage]):
        self.passages = passages
        self._docs = [Counter(normalize(p.title + " " + p.text)) for p in passages]
        n = len(passages)
        df = Counter(term for doc in self._docs for term in doc)
        self._idf = {term: math.log((1 + n) / (1 + freq)) + 1 for term, freq in df.items()}
        self._norms = [self._norm(doc) for doc in self._docs]

    @classmethod
    def from_markdown(cls, path: str) -> KnowledgeBase:
        with open(path, encoding="utf-8") as fh:
            content = fh.read()
        passages = []
        for block in re.split(r"^## ", content, flags=re.MULTILINE)[1:]:
            title, _, body = block.partition("\n")
            passages.append(Passage(title.strip(), " ".join(body.split())))
        return cls(passages)

    def _weight(self, term: str, count: int) -> float:
        return (1 + math.log(count)) * self._idf.get(term, 0.0)

    def _norm(self, doc: Counter) -> float:
        return math.sqrt(sum(self._weight(t, c) ** 2 for t, c in doc.items())) or 1.0

    def search(
        self, query: str, k: int = 2, min_score: float = 0.05
    ) -> list[tuple[Passage, float]]:
        q = Counter(normalize(query))
        if not q:
            return []
        q_norm = self._norm(q)
        scored = []
        for passage, doc, norm in zip(self.passages, self._docs, self._norms, strict=True):
            dot = sum(
                self._weight(t, c) * self._weight(t, doc[t]) for t, c in q.items() if t in doc
            )
            score = dot / (q_norm * norm)
            if score >= min_score:
                scored.append((passage, score))
        scored.sort(key=lambda item: item[1], reverse=True)
        return scored[:k]
