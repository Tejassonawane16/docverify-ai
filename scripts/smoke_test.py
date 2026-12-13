"""End-to-end smoke test against the running Docker stack (used by CI).

Registers an applicant, uploads a sample document through the frontend proxy, waits for
the AI verification and checks that a reviewer sees the report with sources.
Run:  python scripts/smoke_test.py [base_url]
"""

import os
import sys
import time
from pathlib import Path

import httpx

BASE = (sys.argv[1] if len(sys.argv) > 1 else "http://localhost:8080").rstrip(
    "/"
) + "/api"
SAMPLES = Path(__file__).resolve().parent.parent / "ai-service" / "samples"
c = httpx.Client(timeout=60)


def token(path, payload):
    r = c.post(f"{BASE}{path}", json=payload)
    r.raise_for_status()
    return {"Authorization": f"Bearer {r.json()['access_token']}"}


applicant = token(
    "/auth/register",
    {
        "email": f"smoke{int(time.time())}@example.com",
        "full_name": "Arjun Sanjay Mehta",
        "password": "Smoke-Test-123",
    },
)
admin = token(
    "/auth/login",
    {
        "email": os.environ.get("ADMIN_EMAIL", "admin@docverify.local"),
        "password": os.environ.get("ADMIN_PASSWORD", "ChangeMe-Admin-123"),
    },
)

r = c.post(
    f"{BASE}/documents",
    headers=applicant,
    data={"doc_type": "language_certificate"},
    files={
        "file": (
            "ielts.pdf",
            (SAMPLES / "ielts_expired.pdf").read_bytes(),
            "application/pdf",
        )
    },
)
r.raise_for_status()
doc_id = r.json()["id"]
print(f"Uploaded document {doc_id}")

for _ in range(60):
    d = c.get(f"{BASE}/review/documents/{doc_id}", headers=admin).json()
    if d["status"] == "in_review":
        break
    time.sleep(3)
else:
    sys.exit(f"Document still '{d['status']}' after 3 minutes")

report = d["ai_report"] or {}
print(
    f"AI recommendation: {d['ai_recommendation']} ({d['ai_confidence']}) - {report.get('summary')}"
)
assert report.get("status") == "completed", report
assert (
    d["ai_recommendation"] == "rejected"
), "an expired IELTS certificate must be rejected"
assert report["sources"] and all(
    ch["sources"] for ch in report["checks"]
), "every check needs a source"
kb = c.get(f"{BASE}/admin/ai/kb", headers=admin).json()
assert len(kb) >= 5 and all(k["chunks"] > 0 for k in kb), kb
print("Smoke test passed")
