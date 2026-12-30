"""Generates docs/api.md from the OpenAPI schemas of the backend and the AI service.

Run from the repository root (needs the backend and ai-service requirements installed):
    python scripts/gen_api_docs.py
The interactive version is at http://localhost:8000/docs when the stack runs.
"""

import importlib
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent

ROLES = {
    "/api/auth/register": "public",
    "/api/auth/login": "public",
    "/api/health": "public",
    "/api/auth": "any logged-in user",
    "/api/documents": "applicant (own documents only)",
    "/api/review": "reviewer, admin",
    "/api/admin": "admin",
}


SUMMARIES = {
    ("get", "/api/auth/me"): "Profile of the logged-in user (id, name, email, role).",
    (
        "get",
        "/api/documents/{doc_id}",
    ): "One of the applicant's own documents with status and reviewer comment.",
    ("get", "/api/admin/users"): "All user accounts with role and status.",
    ("get", "/api/admin/stats"): "Counts of users, documents by status and AI statistics (US-20).",
    ("get", "/api/admin/ai/kb"): "Knowledge-base documents with version and number of chunks (US-17).",
    (
        "post",
        "/api/admin/ai/kb",
    ): "Upload or replace a knowledge-base document (Markdown); it is chunked and indexed.",
    ("delete", "/api/admin/ai/kb/{source_id}"): "Delete a knowledge-base document and its chunks.",
    ("post", "/api/admin/ai/kb/reindex"): "Rebuild the vector index from all knowledge-base documents.",
    ("get", "/api/admin/ai/kb/search"): "Retrieval test: the chunks the RAG step would find for a question.",
    ("get", "/api/health"): "Health check used by Docker and CI.",
    ("get", "/health"): "Health check.",
    ("get", "/status"): "Readiness of the model, the knowledge base and Langflow.",
    ("get", "/kb/documents"): "Knowledge-base documents with version and number of chunks.",
    ("post", "/kb/documents"): "Upload or replace a knowledge-base document.",
    ("delete", "/kb/documents/{source_id}"): "Delete a knowledge-base document and its chunks.",
    ("post", "/kb/reindex"): "Rebuild the vector index.",
}


def load_schema(folder: str) -> dict:
    sys.path.insert(0, str(ROOT / folder))
    for name in [m for m in sys.modules if m == "app" or m.startswith("app.")]:
        del sys.modules[name]
    app = importlib.import_module("app.main").app
    sys.path.pop(0)
    return app.openapi()


def resolve(schema: dict, ref_or_schema: dict) -> dict:
    if "$ref" in ref_or_schema:
        return schema["components"]["schemas"][ref_or_schema["$ref"].split("/")[-1]]
    return ref_or_schema


def type_of(schema: dict, prop: dict) -> str:
    if "$ref" in prop:
        return prop["$ref"].split("/")[-1]
    if "anyOf" in prop:
        return " or ".join(type_of(schema, p) for p in prop["anyOf"])
    if prop.get("type") == "array":
        return f"list of {type_of(schema, prop.get('items', {}))}"
    if "enum" in prop:
        return " | ".join(map(str, prop["enum"]))
    return prop.get("format") == "binary" and "file" or prop.get("type", "object")


def fields(schema: dict, model: dict) -> list[str]:
    model = resolve(schema, model)
    required = set(model.get("required", []))
    rows = []
    for name, prop in model.get("properties", {}).items():
        req = "yes" if name in required else "no"
        desc = (prop.get("description") or "").replace("\n", " ")
        rows.append(f"| `{name}` | {type_of(schema, prop)} | {req} | {desc} |")
    return rows


def role(path: str) -> str:
    for prefix, r in ROLES.items():
        if path == prefix or path.startswith(prefix + "/") or path == prefix:
            return r
    return "service token (`X-Service-Token`)"


def render(schema: dict, title: str, intro: str, with_roles: bool) -> list[str]:
    out = [f"## {title}", "", intro, ""]
    out += [
        "| Method | Path | Summary |" + (" Access |" if with_roles else ""),
        "|---|---|---|" + ("---|" if with_roles else ""),
    ]
    for path, ops in schema["paths"].items():
        for method, op in ops.items():
            summary = (
                SUMMARIES.get((method, path))
                or (op.get("description") or op.get("summary", "")).splitlines()[0]
            )
            out.append(
                f"| `{method.upper()}` | `{path}` | {summary} |" + (f" {role(path)} |" if with_roles else "")
            )
    out.append("")
    for path, ops in schema["paths"].items():
        for method, op in ops.items():
            out += [f"### `{method.upper()} {path}`", ""]
            text = op.get("description") or SUMMARIES.get((method, path))
            if text:
                out += [text.strip(), ""]
            if with_roles:
                out += [f"**Access:** {role(path)}", ""]
            params = op.get("parameters", [])
            if params:
                out += ["| Parameter | In | Type | Required |", "|---|---|---|---|"]
                for p in params:
                    out.append(
                        f"| `{p['name']}` | {p['in']} | {type_of(schema, p.get('schema', {}))} | {'yes' if p.get('required') else 'no'} |"
                    )
                out.append("")
            body = op.get("requestBody", {}).get("content", {})
            for ctype, c in body.items():
                rows = fields(schema, c["schema"])
                if rows:
                    out += [
                        f"**Request body** (`{ctype}`):",
                        "",
                        "| Field | Type | Required | Description |",
                        "|---|---|---|---|",
                        *rows,
                        "",
                    ]
            for code, r in op.get("responses", {}).items():
                if code == "422":
                    continue
                c = r.get("content", {}).get("application/json", {}).get("schema")
                out.append(f"**Response {code}:** {type_of(schema, c) if c else r.get('description', '')}")
            out.append("")
    used = sorted(schema.get("components", {}).get("schemas", {}))
    out += ["### Data models", ""]
    for name in used:
        if name.startswith(("Body_", "HTTPValidationError", "ValidationError")):
            continue
        rows = fields(schema, {"$ref": f"#/components/schemas/{name}"})
        if rows:
            out += [
                f"**{name}**",
                "",
                "| Field | Type | Required | Description |",
                "|---|---|---|---|",
                *rows,
                "",
            ]
    return out


def main() -> None:
    backend = load_schema("backend")
    ai = load_schema("ai-service")
    lines = [
        "# API documentation",
        "",
        "Generated from the OpenAPI schemas by `scripts/gen_api_docs.py`. With the stack running, the",
        "interactive documentation (Swagger UI) is at http://localhost:8000/docs.",
        "",
        "**Authentication:** `POST /api/auth/login` returns a JWT. Send it as `Authorization: Bearer <token>`.",
        "The role is read from the database on every request; `POST /api/auth/logout` revokes the token.",
        'Errors use `{"detail": "..."}` with status 400, 401, 403, 404, 409, 413, 415 or 422.',
        "",
        "Example:",
        "",
        "```bash",
        "TOKEN=$(curl -s -X POST localhost:8080/api/auth/login -H 'Content-Type: application/json' \\",
        '  -d \'{"email":"admin@docverify.local","password":"ChangeMe-Admin-123"}\' | jq -r .access_token)',
        'curl -s localhost:8080/api/review/documents -H "Authorization: Bearer $TOKEN"',
        "```",
        "",
    ]
    lines += render(
        backend, "Backend API (port 8000, through nginx at :8080/api)", "Used by the web app.", True
    )
    lines += render(
        ai,
        "AI service API (port 8001, internal only)",
        "Not published to the host. The backend calls it with the shared secret in the `X-Service-Token` header.",
        False,
    )
    (ROOT / "docs" / "api.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
    print("docs/api.md written")


if __name__ == "__main__":
    main()
