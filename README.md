# DocVerify AI

[![CI](https://github.com/Tejassonawane16/docverify-ai/actions/workflows/ci.yml/badge.svg?branch=main)](https://github.com/Tejassonawane16/docverify-ai/actions/workflows/ci.yml)

AI-assisted verification of university application documents (degree certificates, transcripts,
language certificates, ID documents). Applicants upload documents, the AI service extracts the data
(PDF parsing or OCR), checks it against a knowledge base of admission rules with RAG and writes a
report with cited sources – and a human reviewer always makes the final decision.

> 🎬 **Video presentation (Phase 5):** VIDEO_LINK_HERE
>
> 📄 **Final project report:** [docs/DocVerify_AI_Final_Report.pdf](docs/DocVerify_AI_Final_Report.pdf)

| | |
|---|---|
| Author | Tejas Antosh Sonawane – MSc IT Cybersecurity, MDH University Berlin (Senior IT Project) |
| Product backlog | [GitHub Project (Kanban)](https://github.com/users/Tejassonawane16/projects/3) |
| Project documents | [Vision](docs/Vision.md) · [Personas](docs/Persona.md) · [Scenarios](docs/Scenarios.md) · [Sprints](docs/Sprints.md) · [Project Check-List](docs/Project%20Check-List.md) · [Project Features](Project%20Features.md) · [Sprint documentation](docs/sprints) |
| AI | [RAG architecture](docs/rag-architecture.md) · [Prompt templates](ai-service/prompts) · [Knowledge base](ai-service/knowledge_base) |
| Quality | [API documentation](docs/api.md) · [Evaluation report](docs/evaluation-report.md) · [Usability evaluation](docs/usability/heuristic-evaluation.md) |

## Contents

1. [Status](#status)
2. [System architecture](#system-architecture)
3. [Data model (ER diagram)](#data-model-er-diagram)
4. [RAG / AI architecture](#rag--ai-architecture)
5. [API documentation](#api-documentation)
6. [Setup](#setup)
7. [Deployment](#deployment)
8. [CI/CD](#cicd)
9. [Testing and evaluation](#testing-and-evaluation)
10. [Features](#features)
11. [Configuration](#configuration)
12. [Security and privacy](#security-and-privacy)
13. [Development](#development)

## Status

| Phase | Content | Deliverable | State |
|---|---|---|---|
| 1 | Product definition, personas, user stories | Product Definition Document, [backlog](https://github.com/users/Tejassonawane16/projects/3) | ✅ |
| 2 | Core system, Docker, CI/CD, Git workflow | [Sprint 1–2](docs/sprints) | ✅ |
| 3 | AI integration: OCR, RAG, prompts | [RAG architecture](docs/rag-architecture.md) | ✅ |
| 4 | Evaluation, testing, prompt optimisation | [Evaluation report](docs/evaluation-report.md) | ✅ |
| 5 | Final documentation and video | this README, [final report](docs/DocVerify_AI_Final_Report.pdf), video | ✅ |

## System architecture

```mermaid
flowchart LR
    B[Browser] -->|HTTP :8080| F[frontend<br/>React + nginx]
    F -->|/api/*| API[backend<br/>FastAPI :8000]
    API --> DB[(db<br/>PostgreSQL 16)]
    API --> FS[(uploads volume<br/>private files)]
    API -->|background task| AI[ai-service<br/>FastAPI :8001<br/>OCR + RAG + rules]
    AI --> Q[(qdrant<br/>vector DB :6333)]
    AI -->|each LLM step| LF[langflow<br/>flow server :7860]
    LF --> LLM[ollama<br/>local LLM :11434]
    AI -.->|optional| CLOUD[cloud LLM API]
```

| Service | Technology | Responsibility |
|---|---|---|
| `frontend` | React 18, Vite, nginx | UI for applicants, reviewers and admins; proxies `/api` to the backend |
| `backend` | Python 3.12, FastAPI, SQLAlchemy | Authentication (JWT), roles, uploads, review decisions, audit log |
| `db` | PostgreSQL 16 | Users, documents, decisions, audit log |
| `qdrant` | Qdrant 1.12 | Vector database for the RAG knowledge base |
| `ai-service` | Python 3.12, FastAPI, Tesseract, fastembed | Text extraction (pypdf / OCR), classification, field extraction, RAG verification and reports |
| `langflow` | Langflow 1.12 | Visual LLM workflow server: every LLM step (classify, extract, verify, report) runs through the flow *DocVerify LLM step* (Chat Input → Ollama → Chat Output); editor on port 7860; data in `./langflow-data`, files in `./workspace` |
| `ollama` | Ollama 0.5 | Runs the local language model (default `llama3.2:3b`), so documents never leave the machine |


**Request flow:** the browser talks only to nginx (`frontend`). nginx serves the React app and proxies
`/api/*` to the `backend`. After an upload the backend stores the file in a private volume and starts a
background task that sends it to the `ai-service` with a shared service token. The AI service extracts
the text, calls the LLM four times (through Langflow → Ollama by default), searches the knowledge base
in Qdrant and returns a JSON report, which the backend stores with the document. Reviewers see it in the
dashboard and make the final decision.

## Data model (ER diagram)

```mermaid
erDiagram
    USERS ||--o{ DOCUMENTS : uploads
    USERS ||--o{ REVIEW_DECISIONS : "makes (reviewer)"
    DOCUMENTS ||--o{ REVIEW_DECISIONS : "is decided by"
    DOCUMENTS |o--o| DOCUMENTS : "previous version"

    USERS {
        int id PK
        string email UK
        string full_name
        string password_hash "bcrypt"
        enum role "applicant | reviewer | admin"
        bool is_active
        int failed_logins
        datetime locked_until
        datetime created_at
    }
    DOCUMENTS {
        int id PK
        int owner_id FK
        enum doc_type "degree_certificate | transcript | language_certificate | id_document | other"
        string original_filename
        string stored_filename UK "random name"
        string content_type
        int size_bytes
        enum status "uploaded | processing | in_review | verified | needs_more_info | rejected"
        int version
        int previous_id FK
        bool is_current
        text reviewer_comment
        string ai_recommendation
        float ai_confidence
        json ai_report
        datetime created_at
    }
    REVIEW_DECISIONS {
        int id PK
        int document_id FK
        int reviewer_id FK
        enum decision "verified | needs_more_info | rejected"
        text comment
        string ai_recommendation "AI suggestion at decision time"
        datetime created_at
    }
    AUDIT_LOG {
        int id PK
        datetime timestamp
        string user_ref "no FK: survives account deletion"
        string action
        string object_type
        string object_id
        string result
        text details
    }
    REVOKED_TOKENS {
        string jti PK
        datetime expires_at
    }
```

`AUDIT_LOG` and `REVOKED_TOKENS` have no foreign keys on purpose: audit entries must survive the deletion
of an account (GDPR erasure removes the user, not the trail), and revoked tokens are only looked up by id.
The knowledge base is not in PostgreSQL: its Markdown files live in the AI service's volume and their
chunks and embeddings in Qdrant (collection `knowledge_base`, payload: text, source id, title, version, section).

## RAG / AI architecture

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

| Part | Choice |
|---|---|
| Text extraction | pypdf; Tesseract OCR (eng + deu) at 300 dpi for scans and pages with < 40 characters |
| LLM | `llama3.2:3b` on Ollama, called through the Langflow flow *DocVerify LLM step*; switchable to Ollama direct, Anthropic, OpenAI-compatible or a mock (`LLM_PROVIDER`) |
| Prompts | Versioned Markdown files `ai-service/prompts/v1`, `v2` (classify, extract, verify, report), structured JSON output validated with Pydantic, one retry |
| Knowledge base | 5 versioned documents: admission rules, recognised institutions, grade conversion, language requirements, document templates |
| Chunking / embeddings | split at headings, 800 characters with 120 overlap (29 chunks); `BAAI/bge-small-en-v1.5`, 384 dimensions |
| Retrieval | Qdrant cosine search, one query per check, filtered to the check's source document, top-k 4; sources cited as S1…Sn |
| Guardrails | evidence must be in the text, only given source ids, rule results computed in code cannot be overruled, prompt-injection detection, `<document>` delimiters, confidence threshold 70, human final decision |

Details: [docs/rag-architecture.md](docs/rag-architecture.md).

## API documentation

Full reference with request and response fields: **[docs/api.md](docs/api.md)** (generated from the
OpenAPI schemas with `python scripts/gen_api_docs.py`). Interactive Swagger UI: http://localhost:8000/docs.

| Area | Endpoints | Access |
|---|---|---|
| Auth | `POST /api/auth/register`, `POST /api/auth/login`, `POST /api/auth/logout`, `GET/DELETE /api/auth/me` | public / logged in |
| Documents | `POST/GET /api/documents`, `GET /api/documents/{id}`, `GET /api/documents/{id}/file`, `POST /api/documents/{id}/versions` | applicant (own documents) |
| Review | `GET /api/review/documents`, `GET /api/review/documents/{id}`, `POST …/{id}/decision`, `POST …/{id}/reverify` | reviewer, admin |
| Admin | `GET/POST /api/admin/users`, `PATCH /api/admin/users/{id}`, `GET /api/admin/audit`, `GET /api/admin/stats` | admin |
| AI / knowledge base | `GET /api/admin/ai/status`, `GET/POST /api/admin/ai/kb`, `DELETE /api/admin/ai/kb/{source_id}`, `POST /api/admin/ai/kb/reindex`, `GET /api/admin/ai/kb/search` | admin |
| AI service (internal) | `POST /verify`, `GET /status`, `GET /config`, `/kb/*` | backend only (`X-Service-Token`) |

Authentication: `POST /api/auth/login` returns a JWT, sent as `Authorization: Bearer <token>`.

## Setup

### Option A – Docker (recommended)

Requirements: [Docker Desktop](https://www.docker.com/products/docker-desktop/) (includes Docker Compose) and Git.
Give Docker at least **8 GB of memory** (Docker Desktop → Settings → Resources) for the local model.

```bash
git clone https://github.com/Tejassonawane16/docverify-ai.git
cd docverify-ai
cp .env.example .env        # Windows PowerShell: copy .env.example .env
docker compose up --build
```

**First start:** Docker downloads the Langflow image, and the AI service downloads the language
model (about 2 GB) and the embedding model (about 130 MB) once; this takes a few minutes. The AI
service also logs in to Langflow, imports the DocVerify flow and creates its own API key. The admin page *Knowledge base* shows
"Model status: ready" when it is done. Documents uploaded before that are checked as soon as the
model is available, or with *run again*.

Then open:

| URL | What |
|---|---|
| http://localhost:8080 | DocVerify AI web app |
| http://localhost:8000/docs | Interactive API documentation (Swagger UI) |
| http://localhost:6333/dashboard | Qdrant dashboard |
| http://localhost:7860 | Langflow editor (opens without a password, `LANGFLOW_AUTO_LOGIN=true`); the flow *DocVerify LLM step* is there |

**First login:** the backend creates an admin account on first start from `ADMIN_EMAIL` /
`ADMIN_PASSWORD` in `.env` (default `admin@docverify.local` / `ChangeMe-Admin-123`).
Change these values before using the system for anything real.

Try the main flow:

1. Open http://localhost:8080 and **create an applicant account** named *Arjun Sanjay Mehta*.
   Upload the synthetic samples from [`ai-service/samples`](ai-service/samples): `passport_valid.pdf`
   (ID document), `degree_valid.pdf`, `ielts_expired.pdf` (language certificate) and
   `transcript_name_mismatch.pdf` (transcript).
2. In a private window, log in as **admin** → *Users* → create a **Reviewer** account.
3. Log in as the reviewer → *Review queue*: each document shows the AI recommendation and confidence
   (expected: passport and degree *Verified*, IELTS *Rejected* because it expired, transcript
   *Needs review* because the name differs). Open a document to see the checks, click a source
   (S1, S2, …) to read the rule it is based on, then save your final decision.
4. Back as the applicant: the new status and the reviewer's message are shown; a corrected version can be uploaded.
5. As admin, open *Knowledge base* (documents, re-index, retrieval test, AI configuration, statistics) and the *Audit log*.

Stop with `Ctrl+C`, or `docker compose down`. Add `-v` to also delete the database and uploaded files.


### Option B – Windows without Docker

For demos or when Docker Desktop cannot run (needs Python 3.12 and Node.js; the scripts install what is missing):

```powershell
powershell -ExecutionPolicy Bypass -File scripts\run_local.ps1           # mock AI, fast
powershell -ExecutionPolicy Bypass -File scripts\run_local.ps1 -Ollama   # real local model
```

Three windows open (AI service :8001, backend :8000 with SQLite, frontend :5173); open http://localhost:5173.

## Deployment

The same Docker Compose setup runs on any Linux server with Docker (4 CPU cores and 8 GB RAM for the local model).

1. **Publish images** – push a version tag; the [Release workflow](.github/workflows/release.yml) builds the
   backend, AI-service and frontend images and publishes them to the GitHub Container Registry:
   ```bash
   git tag v1.0.0 && git push origin v1.0.0
   ```
2. **Configure** – on the server, copy `.env.example` to `.env` and set real secrets: `JWT_SECRET`,
   `POSTGRES_PASSWORD`, `ADMIN_PASSWORD`, `AI_SERVICE_TOKEN`, `LANGFLOW_SUPERUSER_PASSWORD`, a new
   `LANGFLOW_SECRET_KEY` (Fernet key) and `DOCVERIFY_VERSION=1.0.0`.
3. **Start** with the production override, which uses the published images, removes the backend and Qdrant
   ports from the host, binds Langflow to localhost and turns its auto-login off:
   ```bash
   docker compose -f docker-compose.yml -f docker-compose.prod.yml pull
   docker compose -f docker-compose.yml -f docker-compose.prod.yml up -d
   ```
4. **HTTPS** – put a reverse proxy (Caddy or nginx with Let's Encrypt) in front of port 8080.
5. **Back up** the volumes `db-data`, `uploads`, `qdrant-data` and `ai-data` (e.g. nightly `pg_dump`).
6. **Update** – tag a new version, set `DOCVERIFY_VERSION`, `pull` and `up -d` again; database tables are
   created automatically on start.

## CI/CD

```mermaid
flowchart LR
    PR[Push / pull request] --> BE[Backend<br/>ruff + 42 tests]
    PR --> AI[AI service<br/>ruff + 93 tests<br/>+ evaluation on 27 docs]
    PR --> FE[Frontend<br/>ESLint + 12 tests + build]
    BE & AI & FE --> DK[Docker<br/>build images, start stack,<br/>smoke test, 4 Playwright E2E tests]
    DK --> M{4 green checks<br/>required} --> MAIN[merge to main]
    MAIN --> TAG[version tag v*] --> REL[Release<br/>build + push images to ghcr.io]
    REL --> SRV[server: compose pull + up -d]
```

**Continuous integration** – [`.github/workflows/ci.yml`](.github/workflows/ci.yml) runs on every push and pull request:

1. **Backend – lint & test:** ruff lint and format check, pytest (42 tests: auth, lockout, roles, uploads, review, audit, AI integration).
2. **AI service – lint & test:** ruff, pytest (93 tests: rules and grade conversion, chunking, OCR, LLM clients, Langflow client, retrieval, guardrails, pipeline, API, evaluation metrics); then the evaluation harness runs on the labelled dataset with the mock LLM and uploads the results as an artifact.
3. **Frontend – lint, test & build:** ESLint, Vitest (12 tests), production build.
4. **Docker – build images & smoke test:** builds all images, starts the stack (`docker compose up --wait`, mock LLM), runs [`scripts/smoke_test.py`](scripts/smoke_test.py) (register → upload → AI report with sources) and the [Playwright browser tests](e2e/test_browser.py); screenshots are uploaded on failure.

`main` is protected: a pull request can only be merged when all four checks are green.

**Continuous delivery** – [`.github/workflows/release.yml`](.github/workflows/release.yml) runs on version tags and
publishes the images to `ghcr.io/tejassonawane16/docverify-{backend,ai-service,frontend}`; deployment then
pulls them (see [Deployment](#deployment)).

## Testing and evaluation

| Level | What | Where | In CI |
|---|---|---|---|
| Unit | rules, grade conversion, chunking, metrics, prompts, guardrails, React components | `*/tests`, `frontend/src/**/*.test.jsx` | ✅ |
| Integration | pipeline with in-memory Qdrant, FastAPI endpoints, backend ↔ AI service, evaluation harness | same | ✅ |
| End-to-end | API smoke test + 4 Playwright browser tests on the full Docker stack | `scripts/smoke_test.py`, `e2e/` | ✅ |
| AI evaluation | 27 labelled synthetic documents, 30 retrieval questions, 3 prompt/RAG configurations | `ai-service/evaluation/` | mock ✅, real model locally |
| Usability | heuristic evaluation (8 findings); participant test plan and form | `docs/usability/` | – |

Results with the real model (llama3.2:3b): field extraction 100 %, decision accuracy 93 % (prompts v1),
classification 96 % (prompts v2), retrieval Hit@1 90 % / MRR 0.93, hallucination rate 0.3–0.5 % (all caught),
no document wrongly verified. Full results: [docs/evaluation-report.md](docs/evaluation-report.md).

```powershell
powershell -ExecutionPolicy Bypass -File scripts\run_evaluation.ps1   # real model on Windows, no Docker
```

## Features

### Core system (Phase 2)

| Feature | User stories |
|---|---|
| Registration, login, logout (JWT, bcrypt hashes, lockout after 5 failed attempts in 10 min, token deny-list on logout) | US-01, US-02 |
| Roles Applicant / Reviewer / Admin, checked on every API request; role changes apply immediately | US-02, US-03 |
| Upload of PDF/JPG/PNG up to 10 MB, checked by extension **and** file signature, stored under random names in a private volume | US-04 |
| Per-document status for applicants; reviewer comments; corrected versions with history | US-05, US-06 |
| Reviewer dashboard with status filter, search and sorting (date, AI confidence) | US-13 |
| Detail view with the original document, report placeholder, decision history and earlier versions | US-14 |
| Final human decision (Verified / Needs more information / Rejected); comment required when rejecting or overriding the AI | US-15 |
| Admin: create staff accounts, change roles, deactivate users, statistics | US-03 |
| Read-only audit log with filters (logins, uploads, downloads, decisions, user changes) | US-19 |
| Account and data deletion for applicants (GDPR) | US-21 |


### AI (Phase 3)

| Feature | User stories |
|---|---|
| Text extraction: pypdf for text PDFs, Tesseract OCR (English + German) for scans and photos | US-07 |
| Document classification and field extraction with an LLM, structured JSON output | US-07, US-08 |
| RAG: knowledge base split into chunks, embedded (fastembed) and stored in Qdrant; one search per check | US-09, US-17 |
| Verification result *Verified / Needs review / Rejected* with a confidence score and threshold | US-09 |
| Every check explains itself and cites knowledge-base sources (document, version, section) | US-10 |
| Cross-document checks: name and date of birth across the applicant's documents, date order | US-11 |
| Grade conversion with the Modified Bavarian Formula, calculated in code: lowest passing grade from the grading legend (never 0), boundary cases, exact + rounded + truncated value, borderline cases to review | US-12 |
| AI report in the reviewer detail view; recommendation and confidence in the queue; "run again" | US-09, US-10, US-14 |
| Admin page: knowledge-base upload / replace / delete / re-index, retrieval test, AI configuration | US-17, US-18 |
| Configurable, separate AI service: provider, model, top-k, chunking, threshold, prompt version | US-18 |
| AI statistics: documents checked, recommendations, reviewer override rate, processing time | US-20 |
| Versioned prompt files and hallucination guardrails | – |
| LLM steps run through a Langflow flow (visual, editable in the browser); switch back to direct Ollama or a cloud model with `LLM_PROVIDER` | US-18 |


## Configuration

All settings are environment variables (see `.env.example`). Nothing secret is stored in the repository.

| Variable | Default | Purpose |
|---|---|---|
| `JWT_SECRET` | dev value | Signing key for login tokens; **must** be changed |
| `ADMIN_EMAIL` / `ADMIN_PASSWORD` | see above | First admin account |
| `POSTGRES_*` | `docverify` | Database credentials |
| `FRONTEND_PORT` | `8080` | Port of the web app |
| `LLM_PROVIDER` / `LLM_MODEL` | `langflow` / `llama3.2:3b` | How the LLM is called: `langflow` (Langflow flow → Ollama), `ollama` (direct), `anthropic`, `openai` (any compatible API) or `mock` (tests) |
| `LANGFLOW_AUTO_LOGIN` | `true` | The Langflow editor opens without a password (as in the Wazuh SIEM Agent project); set `false` to require the login |
| `LANGFLOW_SUPERUSER`, `LANGFLOW_SUPERUSER_PASSWORD` | `admin`, dev value | Langflow admin account; the ai-service uses it to import the flow and create an API key |
| `LANGFLOW_SECRET_KEY` | dev value | Langflow encryption key; must be a Fernet key (see `.env.example`) |
| `ANTHROPIC_API_KEY`, `OPENAI_API_KEY`, `OPENAI_BASE_URL` | empty | Only for cloud providers |
| `EMBEDDING_PROVIDER` | `fastembed` | Embeddings: `fastembed` (local), `ollama`, or `hash` (tests) |
| `TOP_K`, `CHUNK_SIZE`, `CHUNK_OVERLAP` | `4`, `800`, `120` | Retrieval and chunking |
| `CONFIDENCE_THRESHOLD` | `70` | Below this the result is never *Verified* |
| `PROMPT_VERSION` | `v1` | Prompt folder in `ai-service/prompts/` |
| `AI_SERVICE_TOKEN` | dev value | Shared secret between backend and ai-service; **change it** |
| `AI_ENABLED` | `true` | Switch the AI off (documents then go straight to the reviewer) |

A faster but less precise model can be used with `LLM_MODEL=llama3.2:1b`.


## Security and privacy

- Passwords are hashed with bcrypt; login errors do not reveal whether an email exists.
- Authorisation is enforced in the API, not only in the UI; the role is read from the database on every request.
- Uploaded files are never served by nginx; they are only available through the API after an access check.
- Containers run as non-root users. Only synthetic test data is used in development.
- The AI service is not published to the host; the backend authenticates with a shared token (`X-Service-Token`).
- By default the language model runs locally (Ollama), so documents are not sent to a third party.
- The AI only recommends; the applicant never sees the internal AI report, and the reviewer's decision is final (GDPR Art. 22, EU AI Act human oversight).
- Production: secrets only in `.env`, internal services not published (`docker-compose.prod.yml`), HTTPS through a reverse proxy.

## Development

### Project structure

```
docverify-ai/
├── backend/              FastAPI app (app/, routers/), tests/, Dockerfile
├── ai-service/           AI service: app/ (pipeline, RAG, LLM clients), prompts/ (v1, v2),
│                         knowledge_base/, langflow/ (flow file), samples/, evaluation/ (dataset,
│                         harness, results), tests/, Dockerfile
├── frontend/             React app (src/), nginx.conf, Dockerfile
├── e2e/                  Playwright browser tests
├── scripts/              smoke test, API-doc generator, Windows run/evaluation scripts
├── docs/                 vision, personas, scenarios, sprints, RAG architecture, API docs,
│                         evaluation and usability reports, final report
├── langflow-data/        Langflow database and settings (created on first start, not in Git)
├── workspace/            Files Langflow can use (samples, knowledge base and flow mounted in)
├── .github/workflows/    ci.yml (CI), release.yml (CD)
├── docker-compose.yml    All seven services; docker-compose.prod.yml for production
└── .env.example          Configuration template
```

### Running tests locally

```bash
cd backend && pip install -r requirements-dev.txt && ruff check . && pytest        # same in ai-service
cd frontend && npm ci && npm run lint && npm test && npm run build
docker compose up -d --build && pip install -r e2e/requirements.txt && playwright install chromium && pytest e2e
```

### Git workflow

- `main` is protected: changes only through pull requests with a green CI pipeline.
- One branch per feature: `feature/<short-name>`, `fix/<short-name>`, `docs/<short-name>`.
- Commit messages follow [Conventional Commits](https://www.conventionalcommits.org/): `feat(auth): add login lockout`.
- Every pull request links its issue (`Closes #12`) and uses the PR template.
- Work is tracked on the [Kanban board](https://github.com/users/Tejassonawane16/projects/3): Todo → In Progress → In Review → Done.
