# LLM Support Assistant

Drafts a cited reply to a support ticket from a product knowledge base, declines when retrieval is weak, and puts every draft in front of a human before it could reach a customer.

![A drafted reply with numbered citations and the retrieved source sections](docs/images/draft.png)

The knowledge base, the product ("Harbourlight", an appointment-booking service) and the test questions are **synthetic**. The default drafting provider is **not a language model**: it copies sentences from the retrieved sections, so the whole app runs offline with no API key. An optional Claude provider is included.

## The problem

Support agents answer the same questions from the same help articles, and a fluent but wrong reply is worse than a slow one. A useful assistant therefore has to (1) show where each statement came from, (2) say nothing when it has no good source, (3) leave the decision to a person, and (4) record what that person did, so quality can be tracked.

## Architecture

```mermaid
flowchart LR
    UI["React UI: draft, review queue, quality"] -->|"HTTP + SSE"| API["FastAPI"]
    API --> R["Hybrid retriever"]
    KB["Markdown knowledge base"] --> R
    R --> BM["BM25 (keyword)"]
    R --> EM["bge-small embeddings (local ONNX)"]
    API --> P{"Provider"}
    P --> X["Extractive (offline, default)"]
    P --> A["Anthropic (optional)"]
    API --> DB[("SQLite: drafts and reviews")]
```

```mermaid
sequenceDiagram
    participant Agent
    participant UI
    participant API
    participant Retriever
    participant Provider
    participant DB
    Agent->>UI: Paste ticket
    UI->>API: POST /api/drafts
    API->>Retriever: search(subject + body)
    Retriever-->>API: top 4 sections, similarity, coverage
    API-->>UI: SSE "sources"
    alt retrieval is weak
        API->>DB: queue with no draft
    else strong enough
        API->>Provider: draft(ticket, sections)
        Provider-->>UI: SSE "token" (repeated)
        API->>API: check every [n] maps to a source
        API->>DB: queue draft
    end
    API-->>UI: SSE "done"
    Agent->>UI: Approve, edit or reject
    UI->>API: POST /api/reviews/{id}
    API->>DB: record decision (only if still pending)
```

The knowledge base is split into one chunk per `##` section (48 chunks). A ticket is scored against every chunk twice, by BM25 and by cosine similarity, and the two rankings are merged with weighted reciprocal rank fusion. Two gates then decide whether to draft at all: the best cosine similarity, and the share of the ticket's IDF-weighted words found in a returned section. If either is too low, no provider is called. Otherwise the provider streams a draft containing `[n]` markers, the server checks each marker against the sources it actually sent, and the result is queued for review. The LLM provider has a second way to abstain: replying `NOT_IN_KB`.

| Review queue | Quality dashboard |
|---|---|
| ![Review queue with a draft open for approval](docs/images/review.png) | ![Dashboard of approval, abstention and edit figures](docs/images/quality.png) |

The dashboard screenshot shows decisions made by a script to populate it. Its percentages describe that script, not draft quality.

## Design decisions and trade-offs

- **No vector database.** 48 vectors fit in a NumPy matrix, and a dot product is exact. A larger corpus would need an approximate index.
- **BM25 written out (about 30 lines)** rather than pulled in, because the abstention gate needs its IDF table as well as its scores.
- **Keyword weight 0.25, not 1.0.** Equal-weight fusion ranked worse than embeddings alone on the dev questions (see below).
- **Abstain before generating.** It is cheap and provider-independent, but two thresholds are a blunt instrument, and the results show it.
- **Citations are `[n]` markers, checked server-side.** The same protocol works for both providers. The check proves a marker points at a real source, *not* that the source supports the sentence. Claude's Citations API is an alternative that returns quoted spans.
- **Ticket and article text are untrusted.** They are escaped so they cannot close or forge the prompt's tags, the system prompt treats them as data, and React renders them as text. This lowers the risk of prompt injection but does not remove it; human review is the real control. No model output triggers any action.
- **Server-sent events over `fetch`**, since `EventSource` cannot send a POST body.
- **SQLite, one table.** A conditional `UPDATE` stops two reviewers from both deciding the same draft.
- **No authentication.** The server binds to `127.0.0.1` and rejects unexpected `Host` headers. It is not ready to be exposed to a network.

## Run it locally

Prerequisites: Python 3.12, Node 20 or 22 LTS (developed on 21.7.1). The first backend start downloads the `BAAI/bge-small-en-v1.5` ONNX model (about 65 MB) from Hugging Face into `backend/.models/`; after that it works offline.

Windows (PowerShell):

```powershell
cd backend
py -3.12 -m venv .venv
.venv\Scripts\python -m pip install -r requirements-dev.txt
cd ..\frontend
npm ci
npm run build
cd ..\backend
.venv\Scripts\python -m app
```

macOS / Linux:

```bash
cd backend
python3.12 -m venv .venv
.venv/bin/python -m pip install -r requirements-dev.txt
cd ../frontend && npm ci && npm run build
cd ../backend && .venv/bin/python -m app
```

Open http://127.0.0.1:8110. For UI development keep the backend running and use `npm run dev` in `frontend/` (http://localhost:8111).

### Optional: draft with Claude

1. Copy `backend/.env.example` to `backend/.env`.
2. Change the line `SUPPORT_PROVIDER=extractive` to `SUPPORT_PROVIDER=anthropic`.
3. Authenticate, either by signing in with `ant auth login` and deleting the `ANTHROPIC_API_KEY` line, or by replacing `replace-with-your-key` on that line with your API key.
4. Restart the backend. The header shows which provider is active.

This sends the ticket and the retrieved sections to Anthropic and is billed. The provider uses `claude-opus-5-5` (override with `ANTHROPIC_MODEL`) at low effort, streams, and opts into server-side refusal fallbacks.

## Test

```bash
cd backend && .venv/bin/python -m pytest        # Windows: .venv\Scripts\python -m pytest
.venv/bin/python eval/run_eval.py               # add --failures or --sweep
cd ../frontend && npm test && npm run build
npx playwright install chromium                  # once
npm run e2e                                      # serves the built UI from the real backend on port 8112
```

At the time of writing: 22 pytest tests, 5 component tests and 1 Playwright end-to-end test pass. Unit tests use a small fake embedder; the eval and end-to-end test use the real model. The Anthropic provider is tested against a fake HTTP transport only (request shape, streaming, errors). **It has never been run against the real API**, so nothing here says how good its drafts are.

## Measured results

From `eval/run_eval.py` on an Intel i5-10210U laptop (no GPU), over 48 questions: 34 answerable and 14 not covered by the knowledge base, split evenly into `dev` (used to choose the keyword weight and both thresholds) and `test`.

**Retrieval recall@k, test split (17 answerable questions)**

| Ranking | @1 | @3 | @5 |
|---|---|---|---|
| BM25 only | 47.1% | 70.6% | 82.4% |
| Embeddings only | **76.5%** | 94.1% | 94.1% |
| Hybrid (keyword weight 0.25) | 64.7% | 94.1% | 94.1% |

**The hybrid does not beat embeddings alone.** It ties at @3 and @5 and is worse at @1. On dev the two were identical (88.2 / 100 / 100). With equal weights, hybrid was worse still (73.5% @1 and 85.3% @3 over all 34, against 82.4% and 97.1% for embeddings). The likely cause is that these questions deliberately paraphrase the articles, leaving BM25 little to match. Keyword search might earn its place with error codes or exact setting names; this eval does not show that.

**Abstention and citations**

| | dev | test (held out) |
|---|---|---|
| Correct answer/abstain decision | 23/24 (95.8%) | **18/24 (75.0%)** |
| Uncovered questions declined | 6/7 | 7/7 |
| Covered questions wrongly declined | 0/17 | **6/17** |
| Cited sections that are a labelled answer | 17/23 (73.9%) | 11/17 (64.7%) |
| Drafts citing at least one labelled section | 17/17 | 11/11 |
| Drafts containing the expected fact | 15/17 | 9/11 |

- **The thresholds did not generalise.** Never abstaining would score 17/24 (70.8%) on test, so the gates are barely better on accuracy, although they do stop all seven uncovered questions. The keyword-coverage gate was involved in all six wrong refusals: customers who use their own words share few terms with the right article. Choosing thresholds from 24 questions picked a narrow optimum. I left them as selected rather than re-tuning against test.
- **Citation precision is modest** because the extractive provider adds sentences from neighbouring sections.

Retrieval took a median 87 ms per ticket (p95 140 ms), including embedding the ticket.

## Limitations and next steps

- The same author wrote the articles and the questions, the set is small, and one question is worth about 6 points of recall. These numbers cannot predict behaviour on real tickets.
- The citation metrics describe the extractive provider only. They say nothing about an LLM's faithfulness.
- The extractive "streaming" is simulated by chunking finished text.
- English only, and one ticket at a time with no conversation history.
- Edited replies are stored but not fed back into retrieval.

Next: replace the two thresholds with a small classifier or a cross-encoder reranker score and evaluate it by cross-validation; collect questions written by other people; add a claim-level faithfulness check for LLM drafts; turn "missing article" feedback into a knowledge-gap list.

## Project layout

```
backend/
  app/            retrieval, providers, prompt, review store, API
  kb/             synthetic help articles
  eval/           labelled questions and run_eval.py
  tests/
frontend/
  src/            draft, review and quality views
  e2e/            Playwright flow
docs/images/      screenshots of the running app
```

A GitHub Actions workflow in `.github/workflows/ci.yml` runs the tests and eval; it has not been run yet.

`npm audit` reports advisories in the development tooling (Vite 5 and Vitest 2, kept for Node 21 compatibility) and none in runtime dependencies (`npm audit --omit=dev`). Upgrade them when moving to a current LTS.

## License

MIT
