# Sprint 3 – AI service and RAG pipeline

**Dates:** 23 November – 6 December 2026  
**Sprint goal:** Every uploaded document is checked automatically: text is extracted, the document
is classified, fields are extracted and verified against the knowledge base with RAG, and the
reviewer sees a recommendation with a confidence score, explanations and cited sources.

## Sprint planning

| Issue | User story | Priority | Points | Branch / PR |
|---|---|---|---|---|
| #7 | US-07 Text and field extraction (PDF parsing, OCR) | Must | 5 | `feature/ai-service-rag` |
| #8 | US-08 Document classification | Must | 3 | `feature/ai-service-rag` |
| #17 | US-17 Knowledge base: upload, replace, delete, re-index | Must | 5 | `feature/ai-service-rag`, `feature/ai-review-integration` |
| #18 | US-18 Configurable LLM, threshold and top-k | Must | 3 | `feature/ai-service-rag` |
| #9 | US-09 Verification against the knowledge base with decision and confidence | Must | 8 | `feature/ai-service-rag`, `feature/ai-review-integration` |
| #10 | US-10 Explanations with cited sources | Must | 5 | `feature/ai-service-rag`, `feature/ai-review-integration` |
| #11 | US-11 Cross-document consistency checks | Should | 3 | `feature/ai-service-rag` |
| #12 | US-12 Grade conversion (Modified Bavarian Formula) | Should | 2 | `feature/ai-service-rag` |
| #14 | US-14 Detail view shows the AI report next to the document | Must | 3 | `feature/ai-review-integration` |
| #20 | US-20 Statistics: AI decisions, override rate, processing time | Could | 2 | `feature/ai-review-integration` |
| | **Total planned** | | **39** | |

**Capacity:** about 20 hours alongside lectures, other course submissions and part-time work.

## Technical decisions

| Decision | Reason |
|---|---|
| Separate `ai-service` (FastAPI) called by the backend in a background task | The upload returns immediately; the AI can be scaled, replaced or switched off (`AI_ENABLED`) without touching the backend |
| Ollama with `llama3.2:3b` as default, Anthropic / OpenAI-compatible as options | Documents stay on the institution's machine by default (GDPR); a cloud model is a configuration change |
| LLM steps run through a Langflow flow (Chat Input → Ollama → Chat Output) in its own container | The LLM part becomes visible and editable in a browser editor, as in an earlier Langflow/Docker project; the prompts stay in versioned files and are sent as tweaks, and rules and guardrails stay in tested code |
| Qdrant as vector database | Already part of the Phase 2 stack; filtering by document id makes replacing a document easy |
| fastembed `bge-small-en-v1.5` embeddings | Small (384 dimensions), runs on the CPU, no external API |
| Chunking by heading, then by size (800 / 120) | Rules are organised by section; a chunk never mixes two topics |
| Calculations in code, not in the LLM | Grades, dates and thresholds must be exact and testable; the LLM only extracts, explains and adds observations |
| Prompts as versioned Markdown files | Reviewable in Git, comparable in Phase 4, version stored with each result |
| Deterministic mock LLM and hash embeddings for tests and CI | Fast, repeatable tests without downloading models |

## Sprint review (6 Dec)

**Done (39 / 39 points):**

- Text extraction with pypdf, OCR with Tesseract for scans and photos (tested with a scanned passport).
- Classification, field extraction, verification and report prompts (`prompts/v1`), JSON output validated with Pydantic.
- Knowledge base with 5 documents (29 chunks) in Qdrant; admin page to upload, replace, delete, re-index and test the retrieval.
- Rule checks: Modified Bavarian Formula (lowest passing grade from the grading legend, never 0; grades outside the scale flagged; exact, rounded and truncated values shown; borderline cases sent to review, following review feedback on #12), language test scores and 2-year validity, ID expiry, date order, recognised institutions, name and date-of-birth consistency across documents.
- Guardrails: evidence check, closed set of sources, rules cannot be overruled, threshold.
- Langflow container (port 7860): the ai-service imports the flow *DocVerify LLM step*, creates its own API key and runs every LLM step through it; tested end to end against a real Langflow 1.12.10 server.
- Backend runs the AI in the background (Uploaded → Processing → In review), stores the report and sends the applicant's other documents for cross-checks.
- Reviewer dashboard shows the AI recommendation and confidence; the detail view shows the checks with clickable sources, extracted fields, warnings and model metadata; "run again" after knowledge-base changes.
- Admin statistics: documents checked by AI, recommendations, reviewer override rate, average processing time.

**Demo:** applicant uploads passport, degree certificate, an expired IELTS certificate and a transcript
with the name written as "Mehta Arjun S." → passport and degree *Verified*, IELTS *Rejected* (expired,
citing the validity rule), transcript *Needs review* (name differs from the passport).

**Test status:** backend 42 tests, AI service 68 tests, frontend 12 tests; the CI smoke test uploads
a document to the running Docker stack and waits for the AI report.

## Retrospective

| What went well | What to improve | Action |
|---|---|---|
| Keeping calculations in code made the AI results predictable and easy to test | The small local model is slow on a laptop CPU (about 20–60 s per document) | Measure time and cost per document in Phase 4; compare with a larger or cloud model |
| The mock LLM let the whole pipeline run in CI without downloading models | Retrieval quality with real embeddings is not measured yet | Phase 4: retrieval metrics on a labelled dataset |
| Synthetic sample documents made demos and tests easy | OCR can misread characters (Z → 2) | Report OCR errors in the evaluation; the evidence check flags them |
