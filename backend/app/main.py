import json
from collections.abc import AsyncIterator
from typing import Literal

from fastapi import FastAPI, HTTPException
from fastapi.responses import StreamingResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field, StringConstraints
from starlette.concurrency import run_in_threadpool
from starlette.middleware.trustedhost import TrustedHostMiddleware
from typing_extensions import Annotated

from .citations import check_citations
from .config import Settings
from .embeddings import Embedder, FastEmbedder
from .kb import load_chunks
from .providers.base import NOT_IN_KB, Provider, ProviderError
from .providers.extractive import ExtractiveProvider
from .retrieval import HybridRetriever, Retrieval
from .store import Store


class Ticket(BaseModel):
    subject: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=200)]
    body: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=4000)]


class Review(BaseModel):
    decision: Literal["approve", "edit", "reject"]
    text: str | None = Field(default=None, max_length=8000)
    reason: Literal["wrong_source", "inaccurate", "incomplete", "tone", "missing_article", "other"] | None = None


def make_provider(settings: Settings, embedder: Embedder) -> Provider:
    if settings.provider == "extractive":
        return ExtractiveProvider(embedder)
    if settings.provider == "anthropic":
        from .providers.anthropic_provider import AnthropicProvider

        return AnthropicProvider(settings.anthropic_model)
    raise ValueError(f"unknown SUPPORT_PROVIDER {settings.provider!r}; use 'extractive' or 'anthropic'")


def is_weak(retrieval: Retrieval, settings: Settings) -> bool:
    return (
        not retrieval.hits
        or retrieval.similarity < settings.min_similarity
        or retrieval.coverage < settings.min_coverage
    )


def _sse(event: str, data: dict) -> str:
    return f"event: {event}\ndata: {json.dumps(data)}\n\n"


def create_app(
    settings: Settings | None = None,
    embedder: Embedder | None = None,
    provider: Provider | None = None,
) -> FastAPI:
    settings = settings or Settings.from_env()
    embedder = embedder or FastEmbedder(settings.embed_model, settings.model_cache)
    provider = provider or make_provider(settings, embedder)
    retriever = HybridRetriever(load_chunks(settings.kb_dir), embedder)
    store = Store(settings.db_path)

    app = FastAPI(title="LLM support assistant")
    # No authentication: refuse other Host headers so a web page cannot reach it by DNS rebinding.
    app.add_middleware(TrustedHostMiddleware, allowed_hosts=["127.0.0.1", "localhost", "testserver"])

    async def draft_events(ticket: Ticket) -> AsyncIterator[str]:
        retrieval = await run_in_threadpool(
            retriever.search, f"{ticket.subject}\n{ticket.body}", settings.top_k
        )
        sources = [
            {"n": n, "id": h.chunk.id, "article": h.chunk.article, "section": h.chunk.section,
             "text": h.chunk.text}
            for n, h in enumerate(retrieval.hits, start=1)
        ]
        weak = is_weak(retrieval, settings)
        yield _sse("sources", {
            "sources": sources,
            "similarity": round(retrieval.similarity, 3),
            "coverage": round(retrieval.coverage, 3),
            "weak": weak,
        })

        text = ""
        if not weak:
            try:
                async for token in provider.draft(ticket.subject, ticket.body, retrieval.hits):
                    text += token
                    yield _sse("token", {"text": token})
            except ProviderError as error:
                yield _sse("error", {"message": str(error)})
                return

        abstained = weak or text.strip() == NOT_IN_KB
        if abstained:
            text = ""
        cited, invalid = check_citations(text, len(sources))
        draft_id = await run_in_threadpool(
            lambda: store.add_draft(
                subject=ticket.subject, body=ticket.body, provider=provider.name, abstained=abstained,
                draft=text, sources=sources, cited=cited, invalid_citations=invalid,
            )
        )
        yield _sse("done", {
            "draft_id": draft_id, "abstained": abstained, "cited": cited, "invalid_citations": invalid,
        })

    @app.get("/api/health")
    def health() -> dict:
        return {
            "provider": provider.name, "provider_label": provider.label, "is_llm": provider.is_llm,
            "embed_model": settings.embed_model, "chunks": len(retriever.chunks),
        }

    @app.post("/api/drafts")
    def create_draft(ticket: Ticket) -> StreamingResponse:
        return StreamingResponse(
            draft_events(ticket), media_type="text/event-stream", headers={"Cache-Control": "no-cache"}
        )

    @app.get("/api/reviews")
    def list_reviews(status: Literal["pending", "approved", "edited", "rejected"] = "pending") -> list[dict]:
        return store.list_drafts(status)

    @app.post("/api/reviews/{draft_id}")
    def submit_review(draft_id: int, review: Review) -> dict:
        item = store.get(draft_id)
        if item is None:
            raise HTTPException(404, "draft not found")
        text = (review.text or "").strip()
        if review.decision == "edit" and (not text or text == item["draft"]):
            raise HTTPException(422, "an edit needs changed, non-empty text")
        status, final_text = {
            "approve": ("approved", item["draft"]),
            "edit": ("edited", text),
            "reject": ("rejected", None),
        }[review.decision]
        if not store.review(draft_id, status, final_text, review.reason):
            raise HTTPException(409, "draft was already reviewed")
        return store.get(draft_id)

    @app.get("/api/metrics")
    def metrics() -> dict:
        return store.metrics()

    if settings.static_dir.is_dir():
        app.mount("/", StaticFiles(directory=settings.static_dir, html=True), name="ui")
    return app
