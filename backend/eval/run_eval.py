"""Retrieval, abstention and citation metrics over eval/questions.jsonl.

Thresholds are chosen by looking at the "dev" split only; the "test" split is the number to quote.
Citation and answer checks use the offline extractive provider, so they say nothing about an LLM.
"""
import argparse
import json
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from app.citations import check_citations  # noqa: E402
from app.config import Settings  # noqa: E402
from app.embeddings import FastEmbedder  # noqa: E402
from app.kb import load_chunks  # noqa: E402
from app.main import is_weak  # noqa: E402
from app.providers.extractive import ExtractiveProvider  # noqa: E402
from app.retrieval import HybridRetriever  # noqa: E402

QUESTIONS = Path(__file__).parent / "questions.jsonl"
KS = (1, 3, 5)


def recall(retriever, questions, mode: str) -> dict[int, float]:
    answerable = [q for q in questions if q["gold"]]
    ranked = [
        [h.chunk.id for h in retriever.search(f"{q['subject']}\n{q['body']}", max(KS), mode).hits]
        for q in answerable
    ]
    return {
        k: sum(len(set(q["gold"]) & set(r[:k])) / len(q["gold"]) for q, r in zip(answerable, ranked))
        / len(answerable)
        for k in KS
    }


def sweep(results) -> list[tuple[float, float, float]]:
    """(balanced accuracy, min_similarity, min_coverage) over a grid, best first."""
    out = []
    for s in range(50, 81):
        for c in range(0, 51, 2):
            sim, cov = s / 100, c / 100
            weak = [(not q["gold"], r.similarity < sim or r.coverage < cov) for q, r in results]
            caught = sum(a for u, a in weak if u) / sum(u for u, _ in weak)
            answered = sum(not a for u, a in weak if not u) / sum(not u for u, _ in weak)
            out.append(((caught + answered) / 2, sim, cov))
    return sorted(out, key=lambda row: -row[0])


def evaluate(retriever, provider, settings, questions) -> dict:
    tally = dict.fromkeys(
        ("answerable", "unanswerable", "answered", "false_abstain", "abstained_right",
         "cited", "cited_gold", "hit", "phrase"), 0)
    failures = []
    for q in questions:
        retrieval = retriever.search(f"{q['subject']}\n{q['body']}", settings.top_k)
        weak = is_weak(retrieval, settings)
        if not q["gold"]:
            tally["unanswerable"] += 1
            tally["abstained_right"] += weak
            if not weak:
                failures.append(f"{q['id']} answered but should abstain: {q['body']}")
            continue
        tally["answerable"] += 1
        if weak:
            tally["false_abstain"] += 1
            failures.append(f"{q['id']} abstained but is answerable: {q['body']}")
            continue
        tally["answered"] += 1
        draft = provider.compose(q["subject"], q["body"], retrieval.hits)
        cited, _ = check_citations(draft, len(retrieval.hits))
        ids = [retrieval.hits[n - 1].chunk.id for n in cited]
        tally["cited"] += len(ids)
        tally["cited_gold"] += sum(i in q["gold"] for i in ids)
        tally["hit"] += any(i in q["gold"] for i in ids)
        tally["phrase"] += q["expect"].lower() in draft.lower()
        if not any(i in q["gold"] for i in ids):
            failures.append(f"{q['id']} cited {ids}, expected {q['gold']}")
    return {**tally, "failures": failures}


def report(name: str, t: dict) -> None:
    correct = t["abstained_right"] + t["answered"]
    total = t["answerable"] + t["unanswerable"]
    print(f"\n[{name}] {total} questions")
    print(f"  abstention accuracy        {correct}/{total} = {correct / total:.1%}")
    print(f"    unanswerable abstained   {t['abstained_right']}/{t['unanswerable']}")
    print(f"    answerable abstained     {t['false_abstain']}/{t['answerable']} (false abstentions)")
    print(f"  citation precision         {t['cited_gold']}/{t['cited']} = {t['cited_gold'] / t['cited']:.1%}")
    print(f"  drafts citing gold section {t['hit']}/{t['answered']}")
    print(f"  drafts with expected fact  {t['phrase']}/{t['answered']}")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--failures", action="store_true", help="list every miss")
    parser.add_argument("--sweep", action="store_true", help="show the best thresholds on the dev split")
    args = parser.parse_args()

    started = time.perf_counter()
    settings = Settings()
    embedder = FastEmbedder(settings.embed_model, settings.model_cache)
    retriever = HybridRetriever(load_chunks(settings.kb_dir), embedder)
    provider = ExtractiveProvider(embedder, delay=0)
    questions = [json.loads(line) for line in QUESTIONS.read_text(encoding="utf-8").splitlines()]
    splits = {name: [q for q in questions if q["split"] == name] for name in ("dev", "test")}

    print(f"{len(retriever.chunks)} chunks, {len(questions)} questions, model {settings.embed_model}")
    for name, subset in {**splits, "all": questions}.items():
        print(f"\nrecall@k on answerable questions [{name}]")
        print("  mode     " + "".join(f"  @{k}   " for k in KS))
        for mode in ("keyword", "dense", "hybrid"):
            print(f"  {mode:8}" + "".join(f" {v:6.1%}" for v in recall(retriever, subset, mode).values()))

    if args.sweep:
        results = [(q, retriever.search(f"{q['subject']}\n{q['body']}", settings.top_k)) for q in splits["dev"]]
        print("\nbest dev thresholds (balanced accuracy, min_similarity, min_coverage)")
        for row in sweep(results)[:12]:
            print(f"  {row[0]:.3f}  {row[1]:.2f}  {row[2]:.2f}")

    print(f"\nthresholds: similarity >= {settings.min_similarity}, coverage >= {settings.min_coverage}")
    for name, subset in splits.items():
        outcome = evaluate(retriever, provider, settings, subset)
        report(name, outcome)
        if args.failures:
            print("\n".join(f"    - {f}" for f in outcome["failures"]))
    print(f"\n{time.perf_counter() - started:.1f}s including model load")


if __name__ == "__main__":
    main()
