# DocVerify AI – Sprint Plan

---

# Sprint 1 — Platform, Accounts and Roles
📅 **Duration:** Nov 4 → Nov 12 (Phase 2)

## Tasks
1. Set up the Git repository, feature branches and branch protection
2. Containerise all services with Docker Compose
3. Build the CI pipeline in GitHub Actions (lint, tests, image build, smoke test)
4. Implement registration, login with lockout and logout (US-01, US-02)
5. Implement roles and staff administration (US-03) and the audit log (US-19)

## Deliverables
- All services start with one `docker compose up`
- Green CI pipeline on `main`
- Working login and role-based access

---

# Sprint 2 — Documents and Human Review
📅 **Duration:** Nov 13 → Nov 22 (Phase 2)

## Tasks
1. Secure document upload and private storage (US-04)
2. Document status and corrected versions (US-05, US-06)
3. Reviewer dashboard and detail view (US-13, US-14)
4. Final human decision with comment (US-15)
5. Account and data deletion (US-21)
6. README and sprint documentation

## Deliverables
- Complete flow: upload → review → feedback → new version
- Phase 2 submission

---

# Sprint 3 — AI Service, RAG and Langflow
📅 **Duration:** Nov 23 → Dec 6 (Phase 3)

## Tasks
1. Text extraction with PDF parsing and Tesseract OCR (US-07)
2. Classification and field extraction with versioned prompts (US-08)
3. Knowledge base: chunking, embeddings, Qdrant vector database (US-17)
4. Rule checks: grade conversion, scores, dates, names, institutions (US-11, US-12)
5. RAG verification with cited sources and hallucination guardrails (US-09, US-10)
6. Set up Langflow and Ollama in Docker; run every LLM step through the Langflow flow (US-18)
7. Show the AI report in the reviewer dashboard; AI statistics (US-14, US-20)

## Deliverables
- Working AI verification: Verified / Needs review / Rejected with confidence and sources
- Langflow flow *DocVerify LLM step* (Chat Input → Ollama → Chat Output)

---

# Sprint 4 — Real-Model Testing and Phase 3 Hand-in
📅 **Duration:** Dec 7 → Dec 13 (Phase 3)

## Tasks
1. Run the full stack with Langflow, Ollama and the real model
2. Review real model outputs and the prompts
3. Fix grade-conversion edge cases from the review on issue #12
4. New colour theme for the website
5. RAG architecture document, diagrams and prompt templates

## Deliverables
- Phase 3 merged into `main` (PRs #26 – #28)
- Phase 3 submission (RAG architecture PDF)

---

# Sprint 5 — Evaluation, Testing and Prompt Optimisation
📅 **Duration:** Dec 14 → Dec 20 (Phase 4)

## Tasks
1. Build a labelled synthetic dataset: valid, invalid, expired, inconsistent, manipulated documents
2. Add end-to-end tests of the main user flows to CI
3. Measure field extraction accuracy, classification accuracy, precision / recall / F1, retrieval quality, hallucination rate, time and cost per document
4. Compare 2–3 prompt or RAG configurations (zero-shot vs few-shot, chunk size, top-k) in Langflow and in the evaluation script
5. Usability test with at least 3 participants
6. Apply the improvements

## Deliverables
- Evaluation & Testing Report (PDF)
- Passing tests in the repository

---

# Sprint 6 — Final Documentation and Video
📅 **Duration:** Dec 21 → Dec 31 (Phase 5)

## Tasks
1. Final README: architecture, ER and RAG diagrams, API documentation, CI/CD, setup
2. Final project report including reflection on ethics and limits of AI
3. Record the 10–15 minute video: problem, live demo, architecture, Langflow and RAG, evaluation, lessons learned

## Deliverables
- Final report (PDF) – [docs/DocVerify_AI_Final_Report.pdf](DocVerify_AI_Final_Report.pdf)
- Final README with the video link
- Recorded video – script in [docs/video-script.md](video-script.md)
- Sprint documentation – [docs/sprints/sprint-6.md](sprints/sprint-6.md)

---
