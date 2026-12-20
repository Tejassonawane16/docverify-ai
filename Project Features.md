## 1. Docker-based Architecture
- Containerised deployment with Docker and Docker Compose
- Seven services: frontend, backend, database, vector database, AI service, Langflow and Ollama
- One `docker compose up` starts everything; data is kept in volumes and local folders

## 2. Secure Accounts and Roles
- Registration and login with bcrypt-hashed passwords and JWT tokens
- Lockout after 5 failed logins, logout with token revocation
- Roles Applicant, Reviewer and Admin, checked on every API request

## 3. Document Upload and Tracking
- Upload of PDF, JPG and PNG (checked by file signature, max 10 MB, private storage)
- Status per document: Uploaded → Processing → In review → Verified / Needs more information / Rejected
- Corrected versions with history; account and data deletion (GDPR)

## 4. Text Extraction (OCR)
- PDF parsing for text PDFs
- Tesseract OCR (English + German) for scans and photos

## 5. Langflow + Ollama LLM Workflow
- Every LLM step runs through the Langflow flow *DocVerify LLM step*: Chat Input → Ollama → Chat Output
- Local model `llama3.2:3b` in Ollama, so documents never leave the machine
- Flow visible and testable in the Langflow editor (http://localhost:7860)
- Provider configurable: Langflow, Ollama direct, Anthropic or OpenAI-compatible APIs

## 6. RAG Knowledge Base
- Admission rules, recognised institutions, grade conversion, language requirements and document templates
- Chunked, embedded with fastembed and stored in the Qdrant vector database
- Admins upload, replace, delete and re-index documents

## 7. AI Verification with Cited Sources
- Classification, field extraction, verification and report with versioned prompts
- Recommendation Verified / Needs review / Rejected with a confidence score
- Every check explained and linked to the knowledge-base rule it is based on

## 8. Rule Checks in Code
- Modified Bavarian Formula for foreign grades (lowest passing grade from the transcript, never 0)
- Language test scores and 2-year validity, passport expiry, date order
- Name and date-of-birth consistency across all documents; recognised and not recognised institutions

## 9. Hallucination Guardrails
- Structured JSON output validated against schemas
- Extracted values must be found in the document text
- The model may only cite retrieved sources; rule results cannot be overruled
- Below the confidence threshold the result is never Verified

## 10. Human Review Dashboard
- Queue sorted by confidence, filters and search
- Original document next to the AI report, extracted fields and sources
- Final decision by the reviewer; a comment is required when overriding the AI

## 11. Administration and Monitoring
- Staff accounts and roles, read-only audit log
- AI configuration and status (model, Langflow, knowledge base)
- Statistics: documents checked, recommendations, reviewer override rate, processing time

## 12. Future Scope
- Visual forgery detection (fonts, seals, photos)
- Direct verification with issuing universities
- PDF export of reports and email notifications
- Evaluation dashboard for prompt and RAG configurations (Phase 4)
