"""Offline default: copies the most relevant sentences from the retrieved sections. Not a language model."""
import asyncio
import re
from collections.abc import AsyncIterator

from ..embeddings import Embedder
from ..retrieval import Hit
from ..text import sentences

MAX_SENTENCES = 3
MIN_RELATIVE_SCORE = 0.9


class ExtractiveProvider:
    name = "extractive"
    label = "Offline extractive (not an LLM)"
    is_llm = False

    def __init__(self, embedder: Embedder, delay: float = 0.015):
        self.embedder = embedder
        self.delay = delay

    def compose(self, subject: str, body: str, hits: list[Hit]) -> str:
        candidates = [
            (number, position, sentence)
            for number, hit in enumerate(hits[:3], start=1)
            for position, sentence in enumerate(sentences(hit.chunk.text))
        ]
        query = self.embedder.query(f"{subject}\n{body}")
        # The heading gives a sentence such as "Support cannot shorten the lock" its topic.
        vectors = self.embedder.passages([f"{hits[n - 1].chunk.section}. {s}" for n, _, s in candidates])
        scores = vectors @ query
        best = scores.max()
        ranked = sorted(zip(scores, candidates), key=lambda pair: -pair[0])
        picked = sorted(c for score, c in ranked[:MAX_SENTENCES] if score >= best * MIN_RELATIVE_SCORE)
        lines = "\n".join(f"- {sentence} [{number}]" for number, _, sentence in picked)
        return (
            "Hello,\n\nThanks for getting in touch. Here is what our help articles say:\n\n"
            f"{lines}\n\nPlease reply if this does not solve it.\n\nKind regards,\nSupport"
        )

    async def draft(self, subject: str, body: str, hits: list[Hit]) -> AsyncIterator[str]:
        # The text already exists; chunking it only exercises the same streaming path as a real model.
        for piece in re.findall(r"\S+\s*", self.compose(subject, body, hits)):
            await asyncio.sleep(self.delay)
            yield piece
