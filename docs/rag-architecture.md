# RAG architecture (Phase 3)

DocVerify AI checks every uploaded document against the institution's own **knowledge base**
(admission rules, recognised institutions, grade conversion tables, language requirements and
document templates) using **Retrieval-Augmented Generation (RAG)**. The language model does not
answer from what it learned in training: it receives the relevant passages of the knowledge base
and must cite them. Calculations are done in code, and guardrails stop invented values and
invented sources from reaching the reviewer.

## Overview

```mermaid
flowchart TB
    subgraph Ingestion["Ingestion (start-up and admin uploads)"]
        KB[Knowledge base files<br/>Markdown / PDF, versioned] --> CH[Chunking<br/>by heading, 800 chars, 120 overlap]
        CH --> EM1[Embedding<br/>bge-small-en-v1.5, 384 dim]
        EM1 --> Q[(Qdrant<br/>vector database)]
    end

    subgraph Verification["Verification of one document (ai-service)"]
        U[Uploaded file] --> X[1 Text extraction<br/>pypdf or Tesseract OCR]
        X --> C[2 Classify<br/>LLM + classify.md]
        C --> E[3 Extract fields<br/>LLM + extract.md]
        E --> G1{{Guardrail:<br/>evidence in text?}}
        G1 --> R[4 Rule checks in code<br/>grades, dates, scores, names, institutions]
        R --> S[5 Retrieve<br/>one search per check, top-k]
        S --> V[6 Verify<br/>LLM + verify.md + sources S1..Sn]
        V --> G2{{Guardrail:<br/>only known sources,<br/>rules cannot be overruled}}
        G2 --> D[7 Decision<br/>Verified / Needs review / Rejected<br/>+ confidence vs threshold]
        D --> P[8 Report<br/>LLM + report.md]
    end

    Q -. similar chunks .-> S
    P --> BE[backend stores report] --> RV[Reviewer dashboard<br/>human makes the final decision]
```

**Where the LLM runs:** steps 2, 3, 6 and 8 call the LLM. With the default `LLM_PROVIDER=langflow`
each call goes to the Langflow flow *DocVerify LLM step* (`POST /api/v1/run/docverify-llm` with an API
key), which passes the prompt to the local Ollama model. The flow is visible and editable in the
Langflow editor (http://localhost:7860). Retrieval, the rule checks, the guardrails and the decision stay
in the ai-service code, so they are tested in CI and cannot be changed by accident in the editor.

## Components

| Step | Implementation | File |
|---|---|---|
| Text extraction | `pypdf` for text PDFs; pages with less than 40 characters and images are rendered at 300 dpi and read with **Tesseract OCR** (English + German) | `ai-service/app/extraction.py` |
| LLM | One interface, five providers chosen by `LLM_PROVIDER`: **Langflow** (default: the flow *DocVerify LLM step*, Chat Input → Ollama `llama3.2:3b` → Chat Output; the ai-service sends the user prompt as input and the system prompt, model and Ollama URL as tweaks), **Ollama** directly (JSON mode), Anthropic, any OpenAI-compatible API, and a deterministic **mock** for tests/CI. Temperature 0 (0.01 through Langflow, which ignores 0) | `app/langflow_client.py`, `ai-service/langflow/`, `app/llm.py`, `app/mock_llm.py` |
| Prompts | Versioned files `prompts/v1/{classify,extract,verify,report}.md`, selected by `PROMPT_VERSION`; the version is stored in every report | `ai-service/prompts/`, `app/prompts.py` |
| Chunking | Split at Markdown headings first (a chunk never mixes topics), long sections at paragraph breaks; `CHUNK_SIZE` 800 characters, `CHUNK_OVERLAP` 120; each chunk is embedded together with its document title and section | `app/chunking.py` |
| Embeddings | **fastembed** with `BAAI/bge-small-en-v1.5` (384 dimensions, runs locally on the CPU); `hash` embeddings for offline tests | `app/embeddings.py` |
| Vector database | **Qdrant**, cosine similarity, one collection; each point stores the chunk text, document id, title, version and section | `app/vectorstore.py` |
| Retrieval | One query per rule check (e.g. "test results valid for two years expired certificate"), searched **inside the document that holds that rule** (Qdrant metadata filter on `source_id`), top `TOP_K`; the check cites the best chunk (and the second if it scores within 10 %); one unfiltered search for the document type adds context; at most 8 chunks go to the model | `app/pipeline.py` (`_retrieve`) |
| Rule checks | Modified Bavarian Formula (Nmin = lowest passing grade from the grading legend, never 0; grades beyond the scale flagged; exact, rounded and truncated values logged; borderline cases to review), minimum grade 2.5, accepted tests and minimum scores, 2-year validity, ID expiry, date order, future dates, name and date-of-birth consistency across documents, recognised (H+) / not recognised (H-) institutions | `app/rules.py`, `knowledge_base/policy.json` |
| Knowledge-base management | Admins upload, replace (same `id`) and delete documents and re-index from the admin page; only the changed document is re-embedded | `app/knowledge.py`, admin page *Knowledge base* |

## Guardrails against hallucination

1. **Structured output:** every LLM answer must be JSON that matches a Pydantic schema; on invalid output the request is repeated once with the error, otherwise the step is skipped and the result can no longer be *Verified*.
2. **Evidence check:** each extracted field needs a quote from the document. If neither the quote nor the value can be found in the extracted text, the value is removed and a warning is shown.
3. **Closed set of sources:** the model can only cite the numbered sources it was given. Unknown ids are removed; a model observation without a valid source becomes *unclear*.
4. **Code over model:** numbers, dates and thresholds are calculated in code. The model may add observations (e.g. signs of manipulation) but cannot turn a failed rule into a pass, and only rule failures lead to *Rejected*.
5. **Uncertainty is allowed:** "not enough evidence" is a valid answer; a check without a source, a type mismatch or a confidence below `CONFIDENCE_THRESHOLD` (default 70) always gives *Needs review*.
6. **Prompt-injection defence:** document text is wrapped in `<document>` tags and the prompts state that instructions inside it are data.
7. **Human in the loop:** the result is a recommendation; the reviewer makes the final decision, and overriding the AI requires a comment.

## Decision and confidence

```
confidence = 100 × (0.3 × classification confidence + 0.3 × share of required fields found)
           + 0.4 × confidence of the verification answer

Rejected      if any rule check failed (a calculated fact, e.g. expired certificate)
Needs review  if any check is unclear, a check has no source, the type does not match,
              the model reported suspicious signs, or confidence < threshold
Verified      otherwise
```

## Report format (stored in `documents.ai_report`)

```json
{
  "decision": "rejected", "confidence": 92, "threshold": 70,
  "declared_type": "language_certificate", "predicted_type": "language_certificate", "type_mismatch": false,
  "extraction": {"method": "pdf-text", "pages": 1, "chars": 412},
  "fields": {"test_date": {"value": "10 May 2023", "evidence": "Test date: 10 May 2023", "supported": true}},
  "checks": [{"name": "certificate_valid", "label": "Test taken within 2 years", "status": "fail",
              "detail": "Test date 2023-05-10, valid until 2025-05-10: EXPIRED ...", "sources": ["S3"], "origin": "rule"}],
  "sources": [{"id": "S3", "citation": "English language requirements (v3.0), Validity", "text": "...", "score": 0.81}],
  "summary": "The IELTS certificate expired in May 2025 [S3] ...",
  "warnings": [],
  "meta": {"provider": "ollama", "model": "llama3.2:3b", "prompt_version": "v1", "top_k": 4,
           "timings_ms": {"extraction": 35, "classification": 5200, "...": 0}, "total_ms": 21000,
           "tokens": {"input": 4100, "output": 600}, "cost_usd": 0}
}
```

The metadata (model, prompt version, top-k, timings, tokens, cost) is what Phase 4 uses to measure
processing time and cost per document and to compare configurations.

## Configuration (no code changes)

| Variable | Default | Meaning |
|---|---|---|
| `LLM_PROVIDER` / `LLM_MODEL` | `langflow` / `llama3.2:3b` | How and which model runs the prompts |
| `LANGFLOW_URL`, `LANGFLOW_SUPERUSER`, `LANGFLOW_SUPERUSER_PASSWORD` | `http://langflow:7860`, `admin`, – | Langflow server and login used to import the flow and create the API key |
| `ANTHROPIC_API_KEY`, `OPENAI_API_KEY`, `OPENAI_BASE_URL` | empty | Only for cloud providers |
| `EMBEDDING_PROVIDER` / `EMBEDDING_MODEL` | `fastembed` / `BAAI/bge-small-en-v1.5` | Embedding model |
| `TOP_K` | 4 | Chunks retrieved per query |
| `CHUNK_SIZE` / `CHUNK_OVERLAP` | 800 / 120 | Chunking (re-index after changing) |
| `CONFIDENCE_THRESHOLD` | 70 | Below this, never *Verified* |
| `PROMPT_VERSION` | `v1` | Folder in `ai-service/prompts/` |
| `SERVICE_TOKEN` | – | Shared secret between backend and ai-service |

## Known limitations

- OCR can confuse similar characters (for example the letter Z and the digit 2 in a passport number); the evidence check and the reviewer catch most of these cases.
- Through Langflow, Ollama's JSON mode is not used; the prompts demand JSON only, the parser accepts JSON wrapped in text, and an invalid answer is retried once before the step counts as failed.
- A small local model (3B parameters) is fast enough on a laptop but less precise than larger models; the rule checks in code keep the critical decisions deterministic.
- The knowledge base is demonstration data for a fictional university; real use needs official, maintained sources.
- Layout-based forgery (fonts, seals, photos) is not analysed; only text is checked.
