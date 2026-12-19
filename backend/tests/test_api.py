import json

from fastapi.testclient import TestClient

from app.main import create_app
from app.providers.base import NOT_IN_KB, ProviderError

TICKET = {"subject": "Too many requests", "body": "The API returns status 429. What is the rate limit per minute?"}


def stream(client, ticket=TICKET) -> list[tuple[str, dict]]:
    response = client.post("/api/drafts", json=ticket)
    assert response.status_code == 200
    events = []
    for block in response.text.strip().split("\n\n"):
        name, data = block.split("\n", 1)
        events.append((name.removeprefix("event: "), json.loads(data.removeprefix("data: "))))
    return events


def test_draft_streams_sources_tokens_then_done_and_queues_it(client):
    events = stream(client)
    assert events[0][0] == "sources" and events[-1][0] == "done"
    text = "".join(d["text"] for name, d in events if name == "token")
    assert "120 requests per minute" in text
    done = events[-1][1]
    assert done["abstained"] is False and done["cited"] and not done["invalid_citations"]
    [queued] = client.get("/api/reviews").json()
    assert queued["id"] == done["draft_id"] and queued["draft"] == text


def test_off_topic_ticket_abstains_without_calling_the_provider(client):
    events = stream(client, {"subject": "Zeppelin", "body": "Quantum giraffes prefer marmalade."})
    assert [name for name, _ in events] == ["sources", "done"]
    assert events[-1][1]["abstained"] is True
    assert client.get("/api/reviews").json()[0]["draft"] == ""


class ScriptedProvider:
    name = label = "scripted"
    is_llm = True

    def __init__(self, *pieces, error=None):
        self.pieces, self.error = pieces, error

    async def draft(self, subject, body, hits):
        for piece in self.pieces:
            yield piece
        if self.error:
            raise self.error


def test_provider_can_abstain_and_invented_citations_are_flagged(settings, embedder):
    with TestClient(create_app(settings, embedder, ScriptedProvider(NOT_IN_KB))) as client:
        assert stream(client)[-1][1]["abstained"] is True
    with TestClient(create_app(settings, embedder, ScriptedProvider("Yes [1] [9]."))) as client:
        assert stream(client)[-1][1]["invalid_citations"] == [9]


def test_provider_failure_sends_an_error_event_and_queues_nothing(settings, embedder):
    provider = ScriptedProvider("Partial", error=ProviderError("boom"))
    with TestClient(create_app(settings, embedder, provider)) as client:
        assert stream(client)[-1] == ("error", {"message": "boom"})
        assert client.get("/api/reviews").json() == []


def test_review_decisions_update_metrics_and_cannot_be_repeated(client):
    ids = [stream(client)[-1][1]["draft_id"] for _ in range(3)]
    unchanged = client.get("/api/reviews").json()[0]["draft"]

    assert client.post(f"/api/reviews/{ids[0]}", json={"decision": "approve"}).json()["status"] == "approved"
    assert client.post(f"/api/reviews/{ids[1]}", json={"decision": "edit", "text": unchanged}).status_code == 422
    client.post(f"/api/reviews/{ids[1]}", json={"decision": "edit", "text": "Rewritten.", "reason": "tone"})
    client.post(f"/api/reviews/{ids[2]}", json={"decision": "reject", "reason": "wrong_source"})

    assert client.post(f"/api/reviews/{ids[0]}", json={"decision": "reject"}).status_code == 409
    assert client.post("/api/reviews/999", json={"decision": "approve"}).status_code == 404
    metrics = client.get("/api/metrics").json()
    assert metrics["outcomes"] == {"approved": 1, "edited": 1, "rejected": 1}
    assert metrics["reasons"] == {"tone": 1, "wrong_source": 1}
    assert 0 < metrics["mean_edit_change"] <= 1
    assert metrics["pending"] == 0 and metrics["cited_articles"]["API and webhooks"] == 3


def test_empty_metrics(client):
    metrics = client.get("/api/metrics").json()
    assert metrics["total"] == 0 and metrics["mean_edit_change"] is None


def test_input_limits_and_host_check(client):
    assert client.post("/api/drafts", json={"subject": "  ", "body": "x"}).status_code == 422
    assert client.post("/api/drafts", json={"subject": "s", "body": "x" * 4001}).status_code == 422
    assert client.get("/api/health", headers={"Host": "evil.example"}).status_code == 400
