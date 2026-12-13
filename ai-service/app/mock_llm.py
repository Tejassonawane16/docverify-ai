"""Deterministic stand-in for an LLM, used by the automated tests and the CI pipeline.

It reads the structured context the pipeline passes along and answers with simple keyword
and pattern rules, so tests are fast, repeatable and need no model download. Select it with
LLM_PROVIDER=mock. It is not meant for real verification.
"""

import json
import re

from app.llm import LLMClient, LLMRequest, LLMResult

KEYWORDS = {
    "language_certificate": ["ielts", "toefl", "test report form", "band score", "cambridge"],
    "transcript": ["transcript", "semester", "credits", "marks statement", "grade sheet"],
    "degree_certificate": ["degree", "bachelor", "conferred", "diploma", "graduated"],
    "id_document": ["passport", "nationality", "identity card", "place of birth"],
}

LABELS = {
    "full_name": ["name", "candidate name", "full name", "student name", "holder"],
    "date_of_birth": ["date of birth", "dob", "born"],
    "institution": ["institution", "university", "issued by"],
    "degree_title": ["degree"],
    "field_of_study": ["field of study", "major", "branch", "specialisation"],
    "programme": ["programme", "program", "course"],
    "graduation_date": ["graduation date", "date of graduation", "conferred on", "date of award"],
    "enrolment_date": ["enrolment date", "enrollment date", "date of admission"],
    "completion_date": ["completion date", "date of completion"],
    "final_grade": ["final grade", "cgpa", "gpa", "overall grade", "percentage"],
    "grade_scale_max": ["grade scale maximum", "maximum grade", "scale max"],
    "grade_scale_min_pass": ["minimum passing grade", "pass mark", "scale min"],
    "total_credits": ["total credits", "credits"],
    "country": ["country"],
    "test_name": ["test", "test name"],
    "test_date": ["test date", "date of test"],
    "overall_score": ["overall band score", "overall score", "total score", "overall band"],
    "lowest_band": ["lowest band", "lowest section score", "minimum band"],
    "certificate_number": ["trf number", "certificate number", "registration number"],
    "nationality": ["nationality"],
    "document_number": ["passport number", "document number", "passport no"],
    "expiry_date": ["expiry date", "date of expiry", "valid until"],
}


def _find_label(text: str, labels: list[str]) -> str | None:
    for label in labels:
        m = re.search(rf"^\s*{re.escape(label)}\s*[:\-]\s*(.+?)\s*$", text, re.I | re.M)
        if m:
            return m.group(1).strip()
    return None


class MockLLM(LLMClient):
    provider = "mock"

    def complete_json(self, request: LLMRequest) -> LLMResult:
        data = getattr(self, f"_{request.task}")(request.context)
        return LLMResult(data, json.dumps(data))

    def _classify(self, ctx: dict) -> dict:
        text = ctx.get("text", "").lower()
        scores = {t: sum(text.count(k) for k in kws) for t, kws in KEYWORDS.items()}
        best = max(scores, key=scores.get)
        if scores[best] == 0:
            return {"doc_type": "other", "confidence": 0.3, "reason": "No typical keywords found."}
        total = sum(scores.values())
        return {
            "doc_type": best,
            "confidence": round(min(0.95, 0.5 + 0.5 * scores[best] / total), 2),
            "reason": f"Contains keywords typical for {best}.",
        }

    def _extract(self, ctx: dict) -> dict:
        text = ctx.get("text", "")
        fields = {}
        for name in ctx.get("fields", []):
            value = _find_label(text, LABELS.get(name, [name.replace("_", " ")]))
            fields[name] = {"value": value, "evidence": value}
        return {"fields": fields}

    def _verify(self, ctx: dict) -> dict:
        sources = [s["id"] for s in ctx.get("sources", [])]
        checks = []
        for c in ctx.get("rule_checks", []):
            checks.append(
                {
                    "name": c["name"],
                    "passed": c["status"] == "pass",
                    "explanation": c["detail"],
                    "sources": c.get("sources") or sources[:1],
                }
            )
        failed = [c for c in ctx.get("rule_checks", []) if c["status"] == "fail"]
        unclear = [c for c in ctx.get("rule_checks", []) if c["status"] == "unclear"]
        decision = "rejected" if failed else "needs_review" if unclear else "verified"
        return {
            "checks": checks,
            "suspicious_signs": [],
            "decision": decision,
            "confidence": 85 if decision != "needs_review" else 55,
        }

    def _report(self, ctx: dict) -> dict:
        decision = ctx.get("decision", "needs_review").replace("_", " ")
        failed = [c.get("label", c["name"]) for c in ctx.get("checks", []) if c["status"] != "pass"]
        summary = f"Recommendation: {decision}."
        if failed:
            summary += " Checks that need attention: " + ", ".join(failed) + "."
        else:
            summary += " All checks passed against the cited knowledge-base sources."
        return {"summary": summary}
