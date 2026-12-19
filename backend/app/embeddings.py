from pathlib import Path
from typing import Protocol

import numpy as np


class Embedder(Protocol):
    def passages(self, texts: list[str]) -> np.ndarray: ...
    def query(self, text: str) -> np.ndarray: ...


def _normalise(matrix: np.ndarray) -> np.ndarray:
    return matrix / np.linalg.norm(matrix, axis=-1, keepdims=True)


class FastEmbedder:
    """Local ONNX embeddings. The first construction downloads the model into cache_dir."""

    def __init__(self, model_name: str, cache_dir: Path):
        from fastembed import TextEmbedding

        self._model = TextEmbedding(model_name=model_name, cache_dir=str(cache_dir))

    def passages(self, texts: list[str]) -> np.ndarray:
        return _normalise(np.array(list(self._model.passage_embed(texts))))

    def query(self, text: str) -> np.ndarray:
        return _normalise(np.array(next(iter(self._model.query_embed(text)))))
