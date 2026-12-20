from datetime import date

import pytest

from app.llm import LLMResult, get_llm
from app.pipeline import Pipeline, evidence_supported
from tests.conftest import sample

TODAY = date(2026, 12, 5)
ARJUN = {"applicant_name": "Arjun Sanjay Mehta"}


def run(kb, settings, name, declared, context=None, llm=None):
    return Pipeline(llm or get_llm(settings), kb, settings).run(
        sample(name), "application/pdf", declared, context or ARJUN, TODAY
    )


def status(report, name):
    return next(c["status"] for c in report["checks"] if c["name"] == name)


def test_valid_degree_is_verified_with_sources(kb, settings):
    r = run(kb, settings, "degree_valid.pdf", "degree_certificate")
    assert r["decision"] == "verified", r["warnings"]
    assert r["confidence"] >= settings.confidence_threshold
    assert status(r, "institution_recognised") == "pass"
    assert status(r, "grade_requirement") == "pass"
    grade = next(c for c in r["checks"] if c["name"] == "grade_requirement")
    assert grade["data"]["german_grade"] == 2.1
    # every check cites at least one retrieved knowledge-base source
    ids = {s["id"] for s in r["sources"]}
    assert all(c["sources"] and set(c["sources"]) <= ids for c in r["checks"])
    assert r["meta"]["prompt_version"] == "v1" and r["meta"]["provider"] == "mock"


@pytest.mark.parametrize(
    ("name", "declared", "failed_check"),
    [
        ("ielts_expired.pdf", "language_certificate", "certificate_valid"),
        ("transcript_low_grade.pdf", "transcript", "grade_requirement"),
        ("degree_diploma_mill.pdf", "degree_certificate", "institution_recognised"),
    ],
)
def test_clear_rule_failures_are_rejected(kb, settings, name, declared, failed_check):
    r = run(kb, settings, name, declared, context={})
    assert r["decision"] == "rejected"
    assert status(r, failed_check) == "fail"


def test_valid_language_certificate(kb, settings):
    r = run(kb, settings, "ielts_valid.pdf", "language_certificate")
    assert r["decision"] == "verified", r["warnings"]


def test_name_difference_needs_review(kb, settings):
    ctx = {
        "applicant_name": "Arjun Sanjay Mehta",
        "other_documents": [
            {"doc_type": "id_document", "fields": {"full_name": "Arjun Sanjay Mehta"}}
        ],
    }
    r = run(kb, settings, "transcript_name_mismatch.pdf", "transcript", ctx)
    assert r["decision"] == "needs_review"
    assert status(r, "name_consistency") == "unclear"


def test_wrong_document_type_needs_review(kb, settings):
    r = run(kb, settings, "ielts_valid.pdf", "transcript")
    assert r["type_mismatch"] is True and r["predicted_type"] == "language_certificate"
    assert r["decision"] == "needs_review"


def test_scanned_passport_with_ocr(kb, settings):
    import shutil

    if shutil.which("tesseract") is None:
        pytest.skip("Tesseract OCR is not installed")
    r = Pipeline(get_llm(settings), kb, settings).run(
        sample("passport_scan.png"), "image/png", "id_document", ARJUN, TODAY
    )
    assert r["extraction"]["method"] == "ocr"
    assert r["fields"]["document_number"]["value"].endswith("1234567")  # Z can be read as 2
    assert status(r, "id_valid") == "pass"


class HallucinatingLLM:
    """Invents a field value and cites a source that was never retrieved."""

    provider = "test"

    def __init__(self, settings):
        self.mock = get_llm(settings)

    def complete_json(self, request):
        result = self.mock.complete_json(request)
        if request.task == "extract":
            result.data["fields"]["certificate_number"] = {
                "value": "XYZ-999",
                "evidence": "XYZ-999",
            }
        if request.task == "verify":
            result.data["checks"].append(
                {
                    "name": "seal_present",
                    "passed": True,
                    "explanation": "Seal looks fine.",
                    "sources": ["S99"],
                }
            )
        return LLMResult(result.data, "")


def test_guardrails_remove_invented_values_and_sources(kb, settings):
    r = run(kb, settings, "degree_valid.pdf", "degree_certificate", llm=HallucinatingLLM(settings))
    assert r["fields"]["certificate_number"]["value"] is None
    assert any("XYZ-999" in w for w in r["warnings"])
    seal = next(c for c in r["checks"] if c["name"] == "seal_present")
    assert seal["sources"] == [] and seal["status"] == "unclear"
    assert r["decision"] == "needs_review"


class BrokenLLM:
    provider = "test"

    def complete_json(self, request):
        return LLMResult({"nonsense": True}, "")


def test_invalid_model_output_never_gives_verified(kb, settings):
    r = run(kb, settings, "degree_valid.pdf", "degree_certificate", llm=BrokenLLM())
    assert r["decision"] != "verified"
    assert any("invalid twice" in w for w in r["warnings"])


def test_unreadable_file_fails_safely(kb, settings):
    r = Pipeline(get_llm(settings), kb, settings).run(
        b"%PDF-1.4 broken", "application/pdf", "transcript", {}, TODAY
    )
    assert r["status"] == "failed" and r["decision"] == "needs_review"


def test_evidence_check():
    text = "Name: Arjun Sanjay Mehta\nFinal grade: CGPA 8.1"
    assert evidence_supported("8.1", "Final grade: CGPA 8.1", text)
    assert not evidence_supported("9.5", "CGPA 9.5", text)


def test_plain_field_values_are_accepted_and_still_checked():
    """llama3.2:3b often returns {"field": "value"} instead of {"value", "evidence"}."""
    from app.pipeline import ExtractOut, evidence_supported

    out = ExtractOut.model_validate(
        {"fields": {"full_name": "Arjun Sanjay Mehta", "final_grade": {"value": "8.1"}, "x": None}}
    )
    assert out.fields["full_name"].value == "Arjun Sanjay Mehta"
    assert out.fields["final_grade"].value == "8.1"
    assert out.fields["x"].value is None
    text = "Name: Arjun Sanjay Mehta\nDate of award: 15 June 2023\nDate of birth: 14/02/2001"
    assert evidence_supported("2023-06-15", None, text)  # same date, other format
    assert evidence_supported("2001-02-14", None, text)
    assert not evidence_supported("2023-06-16", None, text)  # invented date
    assert not evidence_supported("Rahul Verma", None, text)  # invented name
