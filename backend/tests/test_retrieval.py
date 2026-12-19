import pytest

from app.citations import check_citations
from app.config import Settings
from app.kb import load_chunks
from app.retrieval import BM25, HybridRetriever
from app.text import tokenize

CHUNKS = load_chunks(Settings().kb_dir)


def test_every_section_becomes_a_uniquely_identified_chunk():
    ids = [c.id for c in CHUNKS]
    assert len(ids) == len(set(ids))
    assert "refunds-and-cancellation#refund-policy" in ids
    assert all(c.text and c.article for c in CHUNKS)


def test_eval_labels_point_at_existing_chunks():
    import json
    from pathlib import Path

    lines = (Path(__file__).parent.parent / "eval" / "questions.jsonl").read_text().splitlines()
    gold = {g for line in lines for g in json.loads(line)["gold"]}
    assert gold <= {c.id for c in CHUNKS}


def test_bm25_ranks_the_matching_document_first():
    index = BM25([tokenize("refund policy for annual plans"), tokenize("calendar sync timing")])
    scores = index.scores(tokenize("refunds"))
    assert scores[0] > 0 == scores[1]


def test_coverage_drops_when_the_query_has_words_the_document_lacks():
    index = BM25([tokenize("refund policy"), tokenize("calendar sync")])
    assert index.coverage(tokenize("refund policy"), 0) == pytest.approx(1.0)
    assert index.coverage(tokenize("refund zeppelin"), 0) < 0.5
    assert index.coverage([], 0) == 0.0


@pytest.mark.parametrize("mode", ["keyword", "dense", "hybrid"])
def test_search_finds_the_obvious_section(embedder, mode):
    result = HybridRetriever(CHUNKS, embedder).search("webhook signature HMAC header", 3, mode)
    assert result.hits[0].chunk.id == "api-and-webhooks#webhooks"


def test_keyword_search_returns_nothing_without_shared_terms(embedder):
    result = HybridRetriever(CHUNKS, embedder).search("zeppelin", 3, "keyword")
    assert result.hits == []
    assert result.coverage == 0.0


def test_citation_markers_are_split_into_valid_and_invented():
    assert check_citations("A [2]. B [1] and again [2]. C [7].", 3) == ([2, 1], [7])
    assert check_citations("no markers here", 3) == ([], [])
