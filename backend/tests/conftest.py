import sys
import zlib
from pathlib import Path

import numpy as np
import pytest
from fastapi.testclient import TestClient

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from app.config import Settings  # noqa: E402
from app.main import create_app  # noqa: E402
from app.providers.extractive import ExtractiveProvider  # noqa: E402
from app.text import tokenize  # noqa: E402


class BagOfWordsEmbedder:
    """Deterministic stand-in so unit tests need no model download."""

    def query(self, text: str) -> np.ndarray:
        vector = np.zeros(512)
        for token in tokenize(text):
            vector[zlib.crc32(token.encode()) % 512] += 1
        norm = np.linalg.norm(vector)
        return vector / norm if norm else vector

    def passages(self, texts: list[str]) -> np.ndarray:
        return np.array([self.query(t) for t in texts])


@pytest.fixture
def embedder():
    return BagOfWordsEmbedder()


@pytest.fixture
def settings(tmp_path):
    return Settings(
        db_path=tmp_path / "reviews.db", static_dir=tmp_path / "none",
        min_similarity=0.2, min_coverage=0.1,
    )


@pytest.fixture
def client(settings, embedder):
    app = create_app(settings, embedder, ExtractiveProvider(embedder, delay=0))
    with TestClient(app) as test_client:
        yield test_client
