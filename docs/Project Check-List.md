# Senior IT Project
# DocVerify AI — AI-assisted Document Verification with RAG, Langflow and Ollama

---

# 1. Project Member

- Tejas Antosh Sonawane (individual project)
- MSc IT Cybersecurity, MDH University of Applied Sciences Berlin
- Repository: https://github.com/Tejassonawane16/docverify-ai
- Backlog: https://github.com/users/Tejassonawane16/projects/3

---

# 2. Vision Statement

For university admissions offices and their international applicants who need fast, reliable and fair verification of academic, language and identity documents, DocVerify AI is an AI-assisted document verification platform that extracts, checks and explains document data in minutes instead of days. Unlike manual checking or generic OCR tools, it grounds every finding in the institution's own rules through RAG, cites its sources, and always leaves the final decision to a human reviewer.

---

# 3. Architecture Design (Docker Compose)

## System Layers

### Users
- Applicants, reviewers and administrators in the browser

### Presentation Layer
- React web app served by nginx (port 8080)

### Application Layer
- FastAPI backend: accounts, roles, uploads, review, audit log (port 8000)
- PostgreSQL database

### AI Layer
- AI service (FastAPI): OCR / PDF parsing, rule checks, RAG pipeline, guardrails
- Qdrant vector database with the knowledge base (port 6333)
- Langflow flow *DocVerify LLM step*: Chat Input → Ollama → Chat Output (port 7860)
- Ollama running the local LLM `llama3.2:3b`

### Knowledge Layer
- Admission rules, recognised institutions, grade conversion, language requirements, document templates

### Human Review Layer
- Reviewer dashboard with recommendation, confidence, explanations and cited sources; the reviewer decides

---

## Docker Compose Services

| Service | Purpose |
|---|---|
| frontend | React UI + nginx, proxies /api to the backend |
| backend | FastAPI: authentication, roles, documents, review, admin |
| db | PostgreSQL 16: users, documents, decisions, AI reports, audit log |
| qdrant | Vector database for the knowledge-base chunks |
| ai-service | Text extraction, RAG verification, rules, guardrails |
| langflow | Visual LLM workflow server; every LLM step runs through its flow |
| ollama | Local LLM runtime (llama3.2:3b) |

Langflow uses the folders `./langflow-data` (its database and settings) and `./workspace` (samples, knowledge base and flow file for experiments), like in the Wazuh SIEM Agent project.

---

# 4. Personas

See [Persona.md](Persona.md):

1. Arjun Mehta — Applicant
2. Katrin Weber — Admissions Reviewer
3. Daniel Hoffmann — System Administrator

---

# 5. Scenarios

See [Scenarios.md](Scenarios.md):

1. Submitting an application (Arjun)
2. Working through the review queue (Katrin)
3. Catching a manipulated certificate (Katrin)
4. Preparing a new intake (Daniel)

---

# 6. User Stories

1. **US-01** — As an Applicant, I want to register an account with my email address and a password, so that I can submit my documents through a secure personal account. *(Must, Phase 2)*

2. **US-02** — As a registered user (Applicant, Reviewer or Admin), I want to log in and log out, so that only I can access my data and the functions of my role. *(Must, Phase 2)*

3. **US-03** — As an Admin, I want to create staff accounts and assign the roles Reviewer or Admin, so that only authorised staff can see applicants' documents. *(Must, Phase 2)*

4. **US-04** — As an Applicant, I want to upload my documents (degree certificate, transcript, language certificate, ID page) as PDF, JPG or PNG and select the document type, so that my application is complete without sending paper copies or emails. *(Must, Phase 2)*

5. **US-05** — As an Applicant, I want to see the current status of each uploaded document, so that I know whether I need to do anything without contacting the admissions office. *(Must, Phase 2)*

6. **US-06** — As an Applicant, I want to read the reason why a document was rejected or needs more information and to upload a corrected version, so that I can fix the problem before the application deadline. *(Should, Phase 2)*

7. **US-07** — As a Reviewer, I want the system to extract the text and key fields (name, date of birth, institution, degree, grade, issue date, expiry date) from each uploaded document, so that I do not have to type data from scanned documents by hand. *(Must, Phase 3)*

8. **US-08** — As a Reviewer, I want the system to classify each document by type (degree certificate, transcript, language certificate, ID document, other), so that each document is checked against the right rules even if the applicant picked the wrong type. *(Must, Phase 3)*

9. **US-09** — As a Reviewer, I want every document to be checked against the knowledge base (admission rules, recognised institutions, document templates, language requirements) and receive the result Verified, Needs Review or Rejected with a confidence score, so that I can focus my time on the documents that really need a human. *(Must, Phase 3)*

10. **US-10** — As a Reviewer, I want an explanation for each AI decision that cites the knowledge-base sources it used, so that I can trust, check and defend the result. *(Must, Phase 3)*

11. **US-11** — As a Reviewer, I want the system to compare the data across all documents of one applicant (name, date of birth, institution, dates), so that inconsistent or manipulated documents are detected. *(Should, Phase 3)*

12. **US-12** — As a Reviewer, I want the system to convert foreign grades to the German grade scale using the Modified Bavarian Formula, so that I do not have to calculate grades by hand and every applicant is treated the same way. *(Should, Phase 3)*

13. **US-13** — As a Reviewer, I want a dashboard listing all applications with their AI result, confidence and upload date, with filters and sorting, so that I can work through the queue efficiently and handle the most uncertain cases first. *(Must, Phase 2)*

14. **US-14** — As a Reviewer, I want to open a document and see the original file next to the extracted fields and the AI verification report, so that I can compare the AI's findings with the actual document quickly. *(Must, Phase 2)*

15. **US-15** — As a Reviewer, I want to accept or override the AI recommendation with a final decision and a comment, so that a human always makes the final decision and the reason is documented. *(Must, Phase 2)*

16. **US-16** — As a Reviewer, I want to download the verification report of an application as a PDF, so that I can attach it to the applicant's file or share it with the admissions committee. *(Could, Phase 3)*

17. **US-17** — As an Admin, I want to upload, replace and delete knowledge-base documents (rules, institution lists, templates, grade tables, language requirements) and re-index them, so that the AI always checks against current and correct information. *(Must, Phase 3)*

18. **US-18** — As an Admin, I want to configure the LLM provider and model, the confidence threshold and the number of retrieved chunks (top-k) without changing code, so that we can switch models or tune the system safely. *(Must, Phase 3)*

19. **US-19** — As an Admin, I want an audit log of logins, uploads, AI decisions, reviewer decisions and configuration changes, so that every decision can be traced and security incidents can be investigated. *(Should, Phase 2)*

20. **US-20** — As an Admin, I want a statistics page showing the number of processed documents, the distribution of decisions, how often reviewers overrode the AI and the average processing time, so that I can monitor how well the system works. *(Could, Phase 3)*

21. **US-21** — As an Applicant, I want to delete my account and all my documents, so that my personal data is not kept longer than necessary (GDPR right to erasure). *(Should, Phase 2)*

22. **US-22** — As an Applicant, I want to receive an email when the status of my application changes, so that I do not have to log in repeatedly to check. *(Could, Phase 3)*

---

# 7. Features (MoSCoW)

## Must
- User registration, login and logout (JWT sessions, hashed passwords, rate-limited login) (US-01, US-02)
- Role-based access control for Applicant, Reviewer and Admin (US-02, US-03, US-13)
- Secure document upload and storage (type/size validation, private storage) (US-04)
- Document and application status tracking for applicants (US-05)
- Reviewer dashboard with filters, sorting and document detail view (US-13, US-14)
- Human review: accept or override AI recommendation with comment (US-15)
- Basic administration: user and role management (US-03)
- Text extraction with PDF parsing and OCR (US-07)
- LLM document classification and field extraction with structured JSON output (US-07, US-08)
- RAG verification engine (chunking, embeddings, vector search) with decision and confidence score (US-09)
- Explainable verification report with cited sources and hallucination guardrails (US-10)
- Knowledge-base management and re-indexing (US-17)
- Configurable, separate AI service (provider, model, threshold, top-k, versioned prompts) (US-18)

## Should
- Re-upload of corrected documents with reviewer feedback and version history (US-06)
- Audit log of security- and decision-relevant actions (US-19)
- Account and data deletion (GDPR) (US-21)
- Cross-document consistency and plausibility checks (US-11)
- Grade conversion with the Modified Bavarian Formula (US-12)

## Could
- PDF export of verification reports (US-16)
- Statistics and monitoring page (US-20)
- Email notifications on status changes (US-22)

## Won't have (this release)
- Fully automatic final decisions without a human reviewer — Admission decisions significantly affect people; GDPR Art. 22 and the EU AI Act require human oversight. The AI only recommends.
- Direct verification with issuing universities or official registers via API — No access to such interfaces in a student project; would need legal agreements.
- Integration with real campus management or application systems — Out of scope for a prototype; the system runs as a standalone application.
- Native mobile apps and a multilingual user interface — A responsive web app in English covers the course requirements.
- Processing of real personal data — Only synthetic test documents are used, in line with Phase 4 and data-protection principles.

---

# 8. Sprint Timeline

| Sprint | Phase | Dates | Activities |
|---|---|---|---|
| Sprint 1 | 2 | Nov 4 – 12 | Docker Compose, CI pipeline, login, roles, admin, audit log |
| Sprint 2 | 2 | Nov 13 – 22 | Upload, status, reviewer dashboard, human decision |
| Sprint 3 | 3 | Nov 23 – Dec 6 | AI service: OCR, RAG with Qdrant, rules, guardrails, Langflow + Ollama |
| Sprint 4 | 3 | Dec 7 – 13 | Real-model testing, grade edge cases, colour theme, Phase 3 hand-in |
| Sprint 5 | 4 | Dec 14 – 20 | Dataset, evaluation metrics, prompt/RAG comparison, usability test |
| Sprint 6 | 5 | Dec 21 – 31 | Final documentation, report and video |

Details: [Sprints.md](Sprints.md)

---

# 9. Phase Checklist

- [x] Phase 1 — Motivation, vision, personas, scenarios, user stories, MoSCoW features, GitHub backlog
- [x] Phase 2 — Git workflow, Docker Compose, GitHub Actions CI, core features, sprint documentation
- [x] Phase 3 — OCR, configurable LLM via Langflow + Ollama, RAG with Qdrant, versioned prompts, guardrails, AI results in the dashboard
- [x] Phase 4 — Labelled synthetic dataset, unit / integration / E2E tests, AI metrics, prompt optimisation, usability evaluation (heuristic; participant test planned)
- [x] Phase 5 — Final README with diagrams and API docs, release pipeline, final report, recorded video

---
