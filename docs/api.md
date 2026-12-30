# API documentation

Generated from the OpenAPI schemas by `scripts/gen_api_docs.py`. With the stack running, the
interactive documentation (Swagger UI) is at http://localhost:8000/docs.

**Authentication:** `POST /api/auth/login` returns a JWT. Send it as `Authorization: Bearer <token>`.
The role is read from the database on every request; `POST /api/auth/logout` revokes the token.
Errors use `{"detail": "..."}` with status 400, 401, 403, 404, 409, 413, 415 or 422.

Example:

```bash
TOKEN=$(curl -s -X POST localhost:8080/api/auth/login -H 'Content-Type: application/json' \
  -d '{"email":"admin@docverify.local","password":"ChangeMe-Admin-123"}' | jq -r .access_token)
curl -s localhost:8080/api/review/documents -H "Authorization: Bearer $TOKEN"
```

## Backend API (port 8000, through nginx at :8080/api)

Used by the web app.

| Method | Path | Summary | Access |
|---|---|---|---|
| `POST` | `/api/auth/register` | US-01: applicants create their own account. | public |
| `POST` | `/api/auth/login` | US-02: login with a generic error and a lockout after repeated failures. | public |
| `POST` | `/api/auth/logout` | US-02: the token is put on a deny list and can no longer be used. | any logged-in user |
| `GET` | `/api/auth/me` | Profile of the logged-in user (id, name, email, role). | any logged-in user |
| `DELETE` | `/api/auth/me` | US-21: applicants delete their account, documents and files (GDPR right to erasure). | any logged-in user |
| `POST` | `/api/documents` | US-04: upload a PDF/JPG/PNG up to 10 MB. | applicant (own documents only) |
| `GET` | `/api/documents` | US-05: the applicant's own documents with their status. | applicant (own documents only) |
| `GET` | `/api/documents/{doc_id}` | One of the applicant's own documents with status and reviewer comment. | applicant (own documents only) |
| `GET` | `/api/documents/{doc_id}/file` | Files are served only through the API after an access check (never from the web root). | applicant (own documents only) |
| `POST` | `/api/documents/{doc_id}/versions` | US-06: upload a corrected version; the old version is kept in the history. | applicant (own documents only) |
| `GET` | `/api/review/documents` | US-13: reviewer dashboard with filters and sorting (current versions only). | reviewer, admin |
| `GET` | `/api/review/documents/{doc_id}` | US-14: everything a reviewer needs on one screen. | reviewer, admin |
| `POST` | `/api/review/documents/{doc_id}/decision` | US-15: the human reviewer makes the final decision. | reviewer, admin |
| `POST` | `/api/review/documents/{doc_id}/reverify` | Runs the AI verification again, for example after the knowledge base was updated. | reviewer, admin |
| `GET` | `/api/admin/users` | All user accounts with role and status. | admin |
| `POST` | `/api/admin/users` | US-03: admins create staff accounts with a role. | admin |
| `PATCH` | `/api/admin/users/{user_id}` | US-03: change role or deactivate; takes effect on the user's next request. | admin |
| `GET` | `/api/admin/audit` | US-19: read-only audit log with filters. There is no endpoint to edit or delete entries. | admin |
| `GET` | `/api/admin/stats` | Counts of users, documents by status and AI statistics (US-20). | admin |
| `GET` | `/api/admin/ai/status` | Configuration of the AI service (provider, model, threshold, top-k, prompt version). | admin |
| `GET` | `/api/admin/ai/kb` | Knowledge-base documents with version and number of chunks (US-17). | admin |
| `POST` | `/api/admin/ai/kb` | Upload or replace a knowledge-base document (Markdown); it is chunked and indexed. | admin |
| `DELETE` | `/api/admin/ai/kb/{source_id}` | Delete a knowledge-base document and its chunks. | admin |
| `POST` | `/api/admin/ai/kb/reindex` | Rebuild the vector index from all knowledge-base documents. | admin |
| `GET` | `/api/admin/ai/kb/search` | Retrieval test: the chunks the RAG step would find for a question. | admin |
| `GET` | `/api/health` | Health check used by Docker and CI. | public |

### `POST /api/auth/register`

US-01: applicants create their own account.

**Access:** public

**Request body** (`application/json`):

| Field | Type | Required | Description |
|---|---|---|---|
| `email` | string | yes |  |
| `full_name` | string | yes |  |
| `password` | string | yes |  |

**Response 201:** TokenOut

### `POST /api/auth/login`

US-02: login with a generic error and a lockout after repeated failures.

**Access:** public

**Request body** (`application/json`):

| Field | Type | Required | Description |
|---|---|---|---|
| `email` | string | yes |  |
| `password` | string | yes |  |

**Response 200:** TokenOut

### `POST /api/auth/logout`

US-02: the token is put on a deny list and can no longer be used.

**Access:** any logged-in user

**Response 204:** Successful Response

### `GET /api/auth/me`

Profile of the logged-in user (id, name, email, role).

**Access:** any logged-in user

**Response 200:** UserOut

### `DELETE /api/auth/me`

US-21: applicants delete their account, documents and files (GDPR right to erasure).

**Access:** any logged-in user

**Response 204:** Successful Response

### `POST /api/documents`

US-04: upload a PDF/JPG/PNG up to 10 MB.

**Access:** applicant (own documents only)

**Request body** (`multipart/form-data`):

| Field | Type | Required | Description |
|---|---|---|---|
| `doc_type` | DocType | yes |  |
| `file` | file | yes |  |

**Response 201:** DocumentOut

### `GET /api/documents`

US-05: the applicant's own documents with their status.

**Access:** applicant (own documents only)

| Parameter | In | Type | Required |
|---|---|---|---|
| `include_history` | query | boolean | no |

**Response 200:** list of DocumentOut

### `GET /api/documents/{doc_id}`

One of the applicant's own documents with status and reviewer comment.

**Access:** applicant (own documents only)

| Parameter | In | Type | Required |
|---|---|---|---|
| `doc_id` | path | integer | yes |

**Response 200:** DocumentOut

### `GET /api/documents/{doc_id}/file`

Files are served only through the API after an access check (never from the web root).

**Access:** applicant (own documents only)

| Parameter | In | Type | Required |
|---|---|---|---|
| `doc_id` | path | integer | yes |

**Response 200:** Successful Response

### `POST /api/documents/{doc_id}/versions`

US-06: upload a corrected version; the old version is kept in the history.

**Access:** applicant (own documents only)

| Parameter | In | Type | Required |
|---|---|---|---|
| `doc_id` | path | integer | yes |

**Request body** (`multipart/form-data`):

| Field | Type | Required | Description |
|---|---|---|---|
| `file` | file | yes |  |

**Response 201:** DocumentOut

### `GET /api/review/documents`

US-13: reviewer dashboard with filters and sorting (current versions only).

**Access:** reviewer, admin

| Parameter | In | Type | Required |
|---|---|---|---|
| `status` | query | pending | verified | needs_more_info | rejected | all | no |
| `sort` | query | date_desc | date_asc | confidence_asc | confidence_desc | no |
| `q` | query | string or null | no |

**Response 200:** list of StaffDocumentOut

### `GET /api/review/documents/{doc_id}`

US-14: everything a reviewer needs on one screen.

**Access:** reviewer, admin

| Parameter | In | Type | Required |
|---|---|---|---|
| `doc_id` | path | integer | yes |

**Response 200:** StaffDocumentDetail

### `POST /api/review/documents/{doc_id}/decision`

US-15: the human reviewer makes the final decision.

**Access:** reviewer, admin

| Parameter | In | Type | Required |
|---|---|---|---|
| `doc_id` | path | integer | yes |

**Request body** (`application/json`):

| Field | Type | Required | Description |
|---|---|---|---|
| `decision` | Decision | yes |  |
| `comment` | string or null | no |  |

**Response 200:** StaffDocumentOut

### `POST /api/review/documents/{doc_id}/reverify`

Runs the AI verification again, for example after the knowledge base was updated.

**Access:** reviewer, admin

| Parameter | In | Type | Required |
|---|---|---|---|
| `doc_id` | path | integer | yes |

**Response 202:** StaffDocumentOut

### `GET /api/admin/users`

All user accounts with role and status.

**Access:** admin

| Parameter | In | Type | Required |
|---|---|---|---|
| `role` | query | Role or null | no |

**Response 200:** list of UserOut

### `POST /api/admin/users`

US-03: admins create staff accounts with a role.

**Access:** admin

**Request body** (`application/json`):

| Field | Type | Required | Description |
|---|---|---|---|
| `email` | string | yes |  |
| `full_name` | string | yes |  |
| `password` | string | yes |  |
| `role` | Role | yes |  |

**Response 201:** UserOut

### `PATCH /api/admin/users/{user_id}`

US-03: change role or deactivate; takes effect on the user's next request.

**Access:** admin

| Parameter | In | Type | Required |
|---|---|---|---|
| `user_id` | path | integer | yes |

**Request body** (`application/json`):

| Field | Type | Required | Description |
|---|---|---|---|
| `role` | Role or null | no |  |
| `is_active` | boolean or null | no |  |

**Response 200:** UserOut

### `GET /api/admin/audit`

US-19: read-only audit log with filters. There is no endpoint to edit or delete entries.

**Access:** admin

| Parameter | In | Type | Required |
|---|---|---|---|
| `user_ref` | query | string or null | no |
| `action` | query | string or null | no |
| `date_from` | query | string or null | no |
| `date_to` | query | string or null | no |
| `limit` | query | integer | no |

**Response 200:** list of AuditOut

### `GET /api/admin/stats`

Counts of users, documents by status and AI statistics (US-20).

**Access:** admin

**Response 200:** StatsOut

### `GET /api/admin/ai/status`

Configuration of the AI service (provider, model, threshold, top-k, prompt version).

**Access:** admin

**Response 200:** object

### `GET /api/admin/ai/kb`

Knowledge-base documents with version and number of chunks (US-17).

**Access:** admin

**Response 200:** list of object

### `POST /api/admin/ai/kb`

Upload or replace a knowledge-base document (Markdown); it is chunked and indexed.

**Access:** admin

**Request body** (`multipart/form-data`):

| Field | Type | Required | Description |
|---|---|---|---|
| `file` | file | yes |  |

**Response 201:** object

### `DELETE /api/admin/ai/kb/{source_id}`

Delete a knowledge-base document and its chunks.

**Access:** admin

| Parameter | In | Type | Required |
|---|---|---|---|
| `source_id` | path | string | yes |

**Response 204:** Successful Response

### `POST /api/admin/ai/kb/reindex`

Rebuild the vector index from all knowledge-base documents.

**Access:** admin

**Response 200:** object

### `GET /api/admin/ai/kb/search`

Retrieval test: the chunks the RAG step would find for a question.

**Access:** admin

| Parameter | In | Type | Required |
|---|---|---|---|
| `q` | query | string | yes |
| `top_k` | query | integer | no |

**Response 200:** list of object

### `GET /api/health`

Health check used by Docker and CI.

**Access:** public

**Response 200:** object

### Data models

**AuditOut**

| Field | Type | Required | Description |
|---|---|---|---|
| `id` | integer | yes |  |
| `timestamp` | string | yes |  |
| `user_ref` | string or null | yes |  |
| `action` | string | yes |  |
| `object_type` | string or null | yes |  |
| `object_id` | string or null | yes |  |
| `result` | string | yes |  |
| `details` | string or null | yes |  |

**DocumentOut**

| Field | Type | Required | Description |
|---|---|---|---|
| `id` | integer | yes |  |
| `doc_type` | DocType | yes |  |
| `original_filename` | string | yes |  |
| `content_type` | string | yes |  |
| `size_bytes` | integer | yes |  |
| `status` | DocStatus | yes |  |
| `version` | integer | yes |  |
| `previous_id` | integer or null | yes |  |
| `is_current` | boolean | yes |  |
| `reviewer_comment` | string or null | yes |  |
| `created_at` | string | yes |  |
| `updated_at` | string | yes |  |

**LoginIn**

| Field | Type | Required | Description |
|---|---|---|---|
| `email` | string | yes |  |
| `password` | string | yes |  |

**RegisterIn**

| Field | Type | Required | Description |
|---|---|---|---|
| `email` | string | yes |  |
| `full_name` | string | yes |  |
| `password` | string | yes |  |

**ReviewIn**

| Field | Type | Required | Description |
|---|---|---|---|
| `decision` | Decision | yes |  |
| `comment` | string or null | no |  |

**ReviewOut**

| Field | Type | Required | Description |
|---|---|---|---|
| `id` | integer | yes |  |
| `reviewer_id` | integer or null | yes |  |
| `decision` | Decision | yes |  |
| `comment` | string or null | yes |  |
| `ai_recommendation` | string or null | yes |  |
| `created_at` | string | yes |  |

**StaffCreateIn**

| Field | Type | Required | Description |
|---|---|---|---|
| `email` | string | yes |  |
| `full_name` | string | yes |  |
| `password` | string | yes |  |
| `role` | Role | yes |  |

**StaffDocumentDetail**

| Field | Type | Required | Description |
|---|---|---|---|
| `id` | integer | yes |  |
| `doc_type` | DocType | yes |  |
| `original_filename` | string | yes |  |
| `content_type` | string | yes |  |
| `size_bytes` | integer | yes |  |
| `status` | DocStatus | yes |  |
| `version` | integer | yes |  |
| `previous_id` | integer or null | yes |  |
| `is_current` | boolean | yes |  |
| `reviewer_comment` | string or null | yes |  |
| `created_at` | string | yes |  |
| `updated_at` | string | yes |  |
| `owner_id` | integer | yes |  |
| `owner_name` | string | yes |  |
| `owner_email` | string | yes |  |
| `ai_recommendation` | string or null | yes |  |
| `ai_confidence` | number or null | yes |  |
| `ai_report` | object or null | yes |  |
| `reviews` | list of ReviewOut | yes |  |
| `history` | list of DocumentOut | yes |  |

**StaffDocumentOut**

| Field | Type | Required | Description |
|---|---|---|---|
| `id` | integer | yes |  |
| `doc_type` | DocType | yes |  |
| `original_filename` | string | yes |  |
| `content_type` | string | yes |  |
| `size_bytes` | integer | yes |  |
| `status` | DocStatus | yes |  |
| `version` | integer | yes |  |
| `previous_id` | integer or null | yes |  |
| `is_current` | boolean | yes |  |
| `reviewer_comment` | string or null | yes |  |
| `created_at` | string | yes |  |
| `updated_at` | string | yes |  |
| `owner_id` | integer | yes |  |
| `owner_name` | string | yes |  |
| `owner_email` | string | yes |  |
| `ai_recommendation` | string or null | yes |  |
| `ai_confidence` | number or null | yes |  |

**StatsOut**

| Field | Type | Required | Description |
|---|---|---|---|
| `users_by_role` | object | yes |  |
| `documents_by_status` | object | yes |  |
| `reviews_total` | integer | yes |  |
| `ai_processed` | integer | no |  |
| `ai_recommendations` | object | no |  |
| `ai_override_rate` | number or null | no |  |
| `ai_avg_processing_ms` | number or null | no |  |

**TokenOut**

| Field | Type | Required | Description |
|---|---|---|---|
| `access_token` | string | yes |  |
| `token_type` | string | no |  |
| `user` | UserOut | yes |  |

**UserOut**

| Field | Type | Required | Description |
|---|---|---|---|
| `id` | integer | yes |  |
| `email` | string | yes |  |
| `full_name` | string | yes |  |
| `role` | Role | yes |  |
| `is_active` | boolean | yes |  |
| `created_at` | string | yes |  |

**UserUpdateIn**

| Field | Type | Required | Description |
|---|---|---|---|
| `role` | Role or null | no |  |
| `is_active` | boolean or null | no |  |

## AI service API (port 8001, internal only)

Not published to the host. The backend calls it with the shared secret in the `X-Service-Token` header.

| Method | Path | Summary |
|---|---|---|
| `GET` | `/health` | Health check. |
| `GET` | `/status` | Readiness of the model, the knowledge base and Langflow. |
| `GET` | `/config` | Current AI configuration (US-18). Secrets are never returned. |
| `POST` | `/verify` | Verifies one document and returns the report (US-07 to US-12). |
| `GET` | `/kb/documents` | Knowledge-base documents with version and number of chunks. |
| `POST` | `/kb/documents` | Upload or replace a knowledge-base document. |
| `DELETE` | `/kb/documents/{source_id}` | Delete a knowledge-base document and its chunks. |
| `POST` | `/kb/reindex` | Rebuild the vector index. |
| `GET` | `/kb/search` | Shows what the retrieval step finds for a question (useful for testing and Phase 4). |

### `GET /health`

Health check.

**Response 200:** object

### `GET /status`

Readiness of the model, the knowledge base and Langflow.

| Parameter | In | Type | Required |
|---|---|---|---|
| `x-service-token` | header | string or null | no |

**Response 200:** object

### `GET /config`

Current AI configuration (US-18). Secrets are never returned.

| Parameter | In | Type | Required |
|---|---|---|---|
| `x-service-token` | header | string or null | no |

**Response 200:** object

### `POST /verify`

Verifies one document and returns the report (US-07 to US-12).

| Parameter | In | Type | Required |
|---|---|---|---|
| `x-service-token` | header | string or null | no |

**Request body** (`multipart/form-data`):

| Field | Type | Required | Description |
|---|---|---|---|
| `file` | file | yes |  |
| `declared_type` | string | no |  |
| `context` | string | no |  |
| `check_date` | string or null | no |  |

**Response 200:** object

### `GET /kb/documents`

Knowledge-base documents with version and number of chunks.

| Parameter | In | Type | Required |
|---|---|---|---|
| `x-service-token` | header | string or null | no |

**Response 200:** list of object

### `POST /kb/documents`

Upload or replace a knowledge-base document.

| Parameter | In | Type | Required |
|---|---|---|---|
| `x-service-token` | header | string or null | no |

**Request body** (`multipart/form-data`):

| Field | Type | Required | Description |
|---|---|---|---|
| `file` | file | yes |  |

**Response 201:** object

### `DELETE /kb/documents/{source_id}`

Delete a knowledge-base document and its chunks.

| Parameter | In | Type | Required |
|---|---|---|---|
| `source_id` | path | string | yes |
| `x-service-token` | header | string or null | no |

**Response 204:** Successful Response

### `POST /kb/reindex`

Rebuild the vector index.

| Parameter | In | Type | Required |
|---|---|---|---|
| `x-service-token` | header | string or null | no |

**Response 200:** object

### `GET /kb/search`

Shows what the retrieval step finds for a question (useful for testing and Phase 4).

| Parameter | In | Type | Required |
|---|---|---|---|
| `q` | query | string | yes |
| `top_k` | query | integer | no |
| `x-service-token` | header | string or null | no |

**Response 200:** list of object

### Data models

