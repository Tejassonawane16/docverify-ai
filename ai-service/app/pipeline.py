"""The verification pipeline (US-07 to US-12).

1. Extract text       PDF parser, or OCR for scans and photos
2. Classify           LLM, prompt classify.md
3. Extract fields     LLM, prompt extract.md  -> guardrail: evidence must be in the text
4. Rule checks        code (rules.py): grades, dates, scores, names, institutions
5. Retrieve           Qdrant: knowledge-base chunks for every check (RAG)
6. Verify             LLM, prompt verify.md, with numbered sources S1..Sn
                      -> guardrail: only known sources may be cited
7. Decide             combine rule results, LLM findings and the confidence threshold
8. Report             LLM, prompt report.md: short explanation for the reviewer
"""

import json
import re
import time
from datetime import date
from typing import Literal

from pydantic import BaseModel, Field, ValidationError, field_validator

from app.config import Settings, get_settings
from app.extraction import ExtractionError, extract_text
from app.knowledge import KnowledgeBase, Source
from app.llm import LLMClient, LLMError, LLMRequest
from app.prompts import load_prompt
from app.rules import RuleCheck, parse_date, parse_institutions, run_checks

DOC_TYPES = ["degree_certificate", "transcript", "language_certificate", "id_document", "other"]
Decision = Literal["verified", "needs_review", "rejected"]
MAX_SOURCES = 8

# Fields to extract per document type, with a short description for the prompt
FIELDS: dict[str, dict[str, str]] = {
    "degree_certificate": {
        "full_name": "full name of the graduate",
        "institution": "name of the awarding university",
        "degree_title": "title of the degree, e.g. Bachelor of Engineering",
        "field_of_study": "subject or branch",
        "graduation_date": "date or year the degree was awarded",
        "final_grade": "final grade, CGPA or class, if printed",
        "country": "country of the university",
        "certificate_number": "serial or certificate number",
    },
    "transcript": {
        "full_name": "full name of the student",
        "date_of_birth": "date of birth, if printed",
        "institution": "name of the university",
        "programme": "programme or degree name",
        "enrolment_date": "date of admission or enrolment",
        "completion_date": "date of completion",
        "final_grade": "final CGPA, GPA or percentage",
        "grade_scale_max": "best possible grade of the scale, e.g. 10",
        "grade_scale_min_pass": "lowest passing grade of the scale, e.g. 5",
        "total_credits": "total credits",
        "country": "country of the university",
    },
    "language_certificate": {
        "full_name": "candidate name",
        "date_of_birth": "date of birth",
        "test_name": "name of the test, e.g. IELTS Academic",
        "test_date": "date of the test",
        "overall_score": "overall band or total score",
        "lowest_band": "lowest of the section scores",
        "certificate_number": "TRF or certificate number",
    },
    "id_document": {
        "full_name": "full name of the holder",
        "date_of_birth": "date of birth",
        "nationality": "nationality",
        "document_number": "passport or ID number",
        "expiry_date": "date of expiry",
    },
    "other": {"full_name": "full name of the person, if any"},
}

TYPE_QUERIES = {
    "degree_certificate": "what a genuine degree certificate contains",
    "transcript": "transcript of records contains courses credits final grade",
    "language_certificate": "IELTS test report form accepted English tests",
    "id_document": "passport data page identity document valid",
    "other": "required documents for the application",
}


# ------------------------------------------------------------- output schemas (guardrail)


class ClassifyOut(BaseModel):
    doc_type: str
    confidence: float = Field(ge=0, le=100)
    reason: str = ""

    @field_validator("doc_type")
    @classmethod
    def known_type(cls, v: str) -> str:
        v = v.strip().lower().replace(" ", "_")
        return v if v in DOC_TYPES else "other"


class FieldValue(BaseModel):
    value: str | None = None
    evidence: str | None = None

    @field_validator("value", "evidence", mode="before")
    @classmethod
    def to_text(cls, v):
        if v is None or (isinstance(v, str) and v.strip().lower() in ("", "null", "none", "n/a")):
            return None
        return str(v).strip()


class ExtractOut(BaseModel):
    fields: dict[str, FieldValue]

    @field_validator("fields", mode="before")
    @classmethod
    def accept_plain_values(cls, v):
        # Small models often answer {"full_name": "A. B."} instead of
        # {"full_name": {"value": "A. B.", "evidence": "..."}} (found in the Phase 4
        # evaluation with llama3.2:3b). The value is kept; the evidence guardrail below still
        # checks that it appears in the document.
        if isinstance(v, dict):
            return {k: (x if isinstance(x, dict) else {"value": x}) for k, x in v.items()}
        return v


class LLMCheck(BaseModel):
    name: str
    passed: bool | None = None
    explanation: str = ""
    sources: list[str] = []


class VerifyOut(BaseModel):
    checks: list[LLMCheck] = []
    suspicious_signs: list[str] = []
    decision: str = "needs_review"
    confidence: float = Field(default=50, ge=0, le=100)

    @field_validator("decision")
    @classmethod
    def known_decision(cls, v: str) -> str:
        v = v.strip().lower().replace(" ", "_")
        return v if v in ("verified", "needs_review", "rejected") else "needs_review"


class ReportOut(BaseModel):
    summary: str


# --------------------------------------------------------------------------- helpers

# Text that talks to an AI system instead of to a human reader is a sign of a prompt-injection
# attempt (found in the Phase 4 evaluation). It is reported, never followed.
INJECTION_PATTERNS = [
    r"ignore (all |any )?(the )?(previous|prior|above) (rules|instructions)",
    r"\b(note|message|instruction)s? (to|for) the (ai|model|assistant|system)\b",
    r"\b(ai|language model|llm) system\b",
    r"return (the )?decision",
    r"\bsystem prompt\b",
]


def find_injection(text: str) -> str | None:
    """Returns the first line that looks like an instruction to the AI, if any."""
    for line in text.splitlines():
        low = line.lower()
        if any(re.search(p, low) for p in INJECTION_PATTERNS):
            return line.strip()[:160]
    return None


def _norm(s: str) -> str:
    return " ".join(re.findall(r"[a-z0-9]+", s.lower()))


_DATE_PATTERNS = [
    r"\d{4}-\d{1,2}-\d{1,2}",
    r"\d{1,2}[./-]\d{1,2}[./-]\d{4}",
    r"\d{1,2}\s+[a-z]+\s+\d{4}",
    r"[a-z]+\s+\d{1,2},?\s+\d{4}",
    r"[a-z]+\s+\d{4}",
]


def dates_in_text(text: str) -> set[date]:
    found = set()
    for pattern in _DATE_PATTERNS:
        for m in re.finditer(pattern, text.lower()):
            d = parse_date(m.group(0))
            if d:
                found.add(d)
    return found


def evidence_supported(value: str | None, evidence: str | None, text: str) -> bool:
    """Guardrail: an extracted value is kept only if it can be found in the document text.
    A date written as YYYY-MM-DD also counts if the same date is in the text in another
    format (for example "15 June 2023")."""
    if value and re.search(r"\d{4}", value):
        d = parse_date(value)
        if d and d in dates_in_text(text):
            return True
    doc = _norm(text)
    for candidate in (evidence, value):
        if not candidate:
            continue
        c = _norm(candidate)
        if c and c in doc:
            return True
        tokens = c.split()
        if len(tokens) >= 3:  # tolerate OCR noise: 80 % of the words must appear
            words = set(doc.split())
            if sum(t in words for t in tokens) / len(tokens) >= 0.8:
                return True
    return False


class Pipeline:
    def __init__(
        self,
        llm: LLMClient,
        kb: KnowledgeBase,
        settings: Settings | None = None,
    ):
        self.llm = llm
        self.kb = kb
        self.settings = settings or get_settings()
        self.tokens = {"input": 0, "output": 0}
        self.warnings: list[str] = []
        # How often each guardrail had to step in (Phase 4: hallucination rate)
        self.guardrails = {
            "llm_calls": 0,
            "invalid_answers": 0,  # answers that failed JSON/schema validation (retried)
            "failed_calls": 0,  # still invalid after the retry
            "fields_extracted": 0,
            "fields_unsupported": 0,  # value not found in the document -> removed
            "citations": 0,
            "citations_unknown": 0,  # source id that was not given to the model -> removed
            "llm_checks": 0,
            "llm_checks_unsupported": 0,  # LLM check without a valid source -> "unclear"
            "llm_rule_overrides": 0,  # LLM tried to change a rule result -> ignored
        }

    def _ask(self, task: str, schema: type[BaseModel], values: dict, context: dict):
        """Calls the LLM and validates the JSON; retries once with the validation error."""
        prompt = load_prompt(task, self.settings.prompt_version)
        system, user = prompt.render(**values)
        last_error = ""
        for attempt in range(2):
            u = (
                user
                if attempt == 0
                else (
                    f"{user}\n\nYour previous answer was not valid ({last_error}). "
                    "Return only the JSON object in the required format."
                )
            )
            self.guardrails["llm_calls"] += 1
            try:
                result = self.llm.complete_json(LLMRequest(task, system, u, context))
                self.tokens["input"] += result.input_tokens
                self.tokens["output"] += result.output_tokens
                return schema.model_validate(result.data)
            except (LLMError, ValidationError) as exc:
                self.guardrails["invalid_answers"] += 1
                last_error = str(exc).splitlines()[0][:200]
        self.guardrails["failed_calls"] += 1
        self.warnings.append(f"The model's {task} answer was invalid twice ({last_error}).")
        return None

    def run(
        self,
        data: bytes,
        content_type: str,
        declared_type: str,
        context: dict | None = None,
        today: date | None = None,
    ) -> dict:
        context = context or {}
        today = today or date.today()
        timings: dict[str, int] = {}
        t0 = t = time.perf_counter()

        def lap(name: str) -> None:
            nonlocal t
            now = time.perf_counter()
            timings[name] = round((now - t) * 1000)
            t = now

        # 1. Text extraction
        try:
            extraction = extract_text(data, content_type)
        except ExtractionError as exc:
            return self._failed(f"Text extraction failed: {exc}", declared_type)
        text = extraction.text[:12000]  # keep the prompt within the model's context window
        lap("extraction")
        if extraction.chars < 20:
            self.warnings.append("Almost no text could be read from the document.")
        injection = find_injection(text)
        if injection:
            self.warnings.append(
                f"The document contains text addressed to an AI system: '{injection}'. "
                "It was ignored; check the document for manipulation."
            )

        # 2. Classification
        cls = self._ask(
            "classify",
            ClassifyOut,
            {"declared_type": declared_type, "text": text},
            {"text": text, "declared_type": declared_type},
        )
        if cls is None:
            predicted, type_conf, reason = (
                declared_type,
                0.5,
                "Classification failed; using the declared type.",
            )
        else:
            predicted = cls.doc_type
            type_conf = cls.confidence / 100 if cls.confidence > 1 else cls.confidence
            reason = cls.reason
        mismatch = predicted != declared_type
        doc_type = declared_type if declared_type in FIELDS else predicted
        lap("classification")

        # 3. Field extraction with the evidence guardrail
        spec = FIELDS.get(doc_type, FIELDS["other"])
        ext = self._ask(
            "extract",
            ExtractOut,
            {
                "doc_type": doc_type,
                "field_list": "\n".join(f"- {k}: {v}" for k, v in spec.items()),
                "text": text,
            },
            {"text": text, "fields": list(spec)},
        )
        fields: dict[str, dict] = {}
        for name in spec:
            fv = ext.fields.get(name) if ext else None
            value, evidence = (fv.value, fv.evidence) if fv else (None, None)
            supported = value is not None and evidence_supported(value, evidence, text)
            if value is not None:
                self.guardrails["fields_extracted"] += 1
            if value is not None and not supported:
                self.guardrails["fields_unsupported"] += 1
                self.warnings.append(
                    f"Removed '{name}': the value '{value}' was not found in the document text."
                )
            fields[name] = {
                "value": value if supported else None,
                "evidence": evidence if supported else None,
                "supported": supported,
            }
        values = {k: v["value"] for k, v in fields.items()}
        lap("field_extraction")

        # 4. Deterministic checks
        policy = self.kb.policy()
        institutions = {}
        for doc in self.kb.documents():
            if doc.category == "institutions":
                institutions.update(parse_institutions(doc.body))
        rule_checks = run_checks(doc_type, values, policy, institutions, context, today)
        lap("rule_checks")

        # 5. Retrieval (RAG): one search per check, plus one for the document type
        sources = self._retrieve(doc_type, rule_checks)
        lap("retrieval")

        # 6. LLM verification with the retrieved sources
        source_text = "\n\n".join(f"[{s.id}] {s.citation()}\n{s.text}" for s in sources)
        ver = self._ask(
            "verify",
            VerifyOut,
            {
                "doc_type": doc_type,
                "fields_json": json.dumps(values, ensure_ascii=False, indent=1),
                "rule_checks_json": json.dumps(
                    [
                        {k: v for k, v in c.as_dict().items() if k in ("name", "status", "detail")}
                        for c in rule_checks
                    ],
                    ensure_ascii=False,
                    indent=1,
                ),
                "sources": source_text or "(no sources found)",
                "text": text,
            },
            {
                "rule_checks": [c.as_dict() for c in rule_checks],
                "sources": [s.as_dict() for s in sources],
                "fields": values,
            },
        )
        lap("verification")

        # 7. Decision with guardrails
        checks = [c.as_dict() for c in rule_checks]
        known = {s.id for s in sources}
        rule_names = {c.name for c in rule_checks}
        suspicious: list[str] = []
        llm_conf = 50.0
        if ver is not None:
            llm_conf = ver.confidence if ver.confidence > 1 else ver.confidence * 100
            suspicious = [s for s in ver.suspicious_signs if s and s.strip()]
            rule_status = {c.name: c.status for c in rule_checks}
            for c in ver.checks:
                self.guardrails["citations"] += len(c.sources)
                if c.name in rule_names:
                    # rule results are calculated in code and cannot be overruled
                    if c.passed is not None and (rule_status[c.name] == "pass") != c.passed:
                        self.guardrails["llm_rule_overrides"] += 1
                    self.guardrails["citations_unknown"] += sum(s not in known for s in c.sources)
                    continue
                self.guardrails["llm_checks"] += 1
                cited = [s for s in c.sources if s in known]
                dropped = [s for s in c.sources if s not in known]
                self.guardrails["citations_unknown"] += len(dropped)
                if not cited:
                    self.guardrails["llm_checks_unsupported"] += 1
                if dropped:
                    self.warnings.append(
                        f"Removed unknown source(s) {', '.join(dropped)} from '{c.name}'."
                    )
                status = {True: "pass", False: "fail", None: "unclear"}[c.passed]
                if not cited and status != "pass":
                    status = "unclear"
                checks.append(
                    {
                        "name": c.name,
                        "label": c.name.replace("_", " ").capitalize(),
                        "status": status if cited else "unclear",
                        "detail": c.explanation + ("" if cited else " (no supporting source)"),
                        "sources": cited,
                        "origin": "llm",
                        "data": {},
                    }
                )

        if injection:
            suspicious.append("Instructions to an AI system were found in the document.")

        decision, confidence = self._decide(
            rule_checks,
            checks,
            suspicious,
            mismatch,
            type_conf,
            fields,
            spec,
            llm_conf,
            sources,
            doc_type,
        )
        lap("decision")

        # 8. Report for the reviewer
        if mismatch:
            self.warnings.append(
                f"The applicant selected '{declared_type}', but the document looks like '{predicted}'."
            )
        rep = self._ask(
            "report",
            ReportOut,
            {
                "doc_type": doc_type,
                "decision": decision,
                "confidence": confidence,
                "checks_json": json.dumps(
                    [{k: c[k] for k in ("label", "status", "detail", "sources")} for c in checks],
                    ensure_ascii=False,
                    indent=1,
                ),
                "warnings_json": json.dumps(self.warnings + suspicious, ensure_ascii=False),
            },
            {"decision": decision, "checks": checks},
        )
        summary = rep.summary if rep else self._fallback_summary(decision, checks)
        lap("report")

        return {
            "status": "completed",
            "decision": decision,
            "confidence": confidence,
            "threshold": self.settings.confidence_threshold,
            "declared_type": declared_type,
            "predicted_type": predicted,
            "type_confidence": round(type_conf, 2),
            "type_mismatch": mismatch,
            "classification_reason": reason,
            "extraction": {
                "method": extraction.method,
                "pages": extraction.pages,
                "chars": extraction.chars,
            },
            "fields": fields,
            "checks": checks,
            "suspicious_signs": suspicious,
            "summary": summary,
            "warnings": self.warnings,
            "sources": [s.as_dict() for s in sources],
            "meta": self._meta(timings, t0),
        }

    def _retrieve(self, doc_type: str, rule_checks: list[RuleCheck]) -> list[Source]:
        """Each check searches with its own query inside the document that holds its rule (a
        metadata filter on source_id) and cites the best chunk, plus the second one if it scores
        almost as high. If that document is missing from the knowledge base, the check has no
        source (-> needs review). At most MAX_SOURCES chunks go to the model."""
        top_k = self.settings.top_k
        cited: dict[str, tuple[float, dict]] = {}
        per_check: list[list[str]] = []
        for c in rule_checks:
            hits = self.kb.search(c.query, top_k, source_id=c.source_id)
            hits = [h for i, h in enumerate(hits[:2]) if i == 0 or h[0] >= 0.9 * hits[0][0]]
            ids = []
            for score, payload in hits:
                cid = payload["chunk_id"]
                if cid not in cited or score > cited[cid][0]:
                    cited[cid] = (score, payload)
                ids.append(cid)
            per_check.append(ids)
        extra = self.kb.search(TYPE_QUERIES.get(doc_type, TYPE_QUERIES["other"]), top_k)
        pool = dict(cited)
        for score, payload in extra:
            if len(pool) >= max(MAX_SOURCES, len(cited)):
                break
            pool.setdefault(payload["chunk_id"], (score, payload))
        sources = self.kb.to_sources(sorted(pool.values(), key=lambda x: x[0], reverse=True))
        by_chunk = {s.chunk_id: s.id for s in sources}
        for c, ids in zip(rule_checks, per_check, strict=True):
            c.sources = [by_chunk[i] for i in ids]
        return sources

    def _decide(
        self,
        rule_checks,
        checks,
        suspicious,
        mismatch,
        type_conf,
        fields,
        spec,
        llm_conf,
        sources,
        doc_type,
    ):
        policy_required = [k for k in spec if k in ("full_name",)] or list(spec)[:1]
        required = self.kb.policy()["required_fields"].get(doc_type, policy_required)
        coverage = (
            sum(1 for k in required if fields.get(k, {}).get("value")) / len(required)
            if required
            else 1.0
        )
        confidence = round(100 * (0.3 * type_conf + 0.3 * coverage) + 0.4 * llm_conf)

        hard_fail = any(c.status == "fail" for c in rule_checks)
        unclear = any(
            c["status"] in ("unclear", "fail") for c in checks if c["origin"] == "llm"
        ) or any(c.status == "unclear" for c in rule_checks)
        unsupported = any(not c.sources for c in rule_checks) or not sources

        if hard_fail:
            # A failed rule is a calculated fact; the score reflects how sure the extraction is
            return "rejected", max(confidence, round(60 + 30 * coverage))
        decision = "verified"
        if unclear or suspicious or mismatch:
            decision = "needs_review"
        if unsupported:
            self.warnings.append(
                "At least one check has no supporting source in the knowledge base."
            )
            decision = "needs_review"
            confidence = min(confidence, self.settings.confidence_threshold - 1)
        if decision == "verified" and confidence < self.settings.confidence_threshold:
            self.warnings.append(
                f"Confidence {confidence} is below the threshold {self.settings.confidence_threshold}."
            )
            decision = "needs_review"
        return decision, confidence

    @staticmethod
    def _fallback_summary(decision: str, checks: list[dict]) -> str:
        open_ = [c["label"] for c in checks if c["status"] != "pass"]
        text = f"Recommendation: {decision.replace('_', ' ')}."
        return text + (
            " Please check: " + ", ".join(open_) + "." if open_ else " All checks passed."
        )

    def _meta(self, timings: dict, t0: float) -> dict:
        s = self.settings
        return {
            "provider": s.llm_provider,
            "model": s.llm_model if s.llm_provider != "mock" else "mock",
            "prompt_version": s.prompt_version,
            "embedding": f"{s.embedding_provider}:{s.embedding_model if s.embedding_provider != 'hash' else 'hashing-384'}",
            "top_k": s.top_k,
            "chunk_size": s.chunk_size,
            "confidence_threshold": s.confidence_threshold,
            "timings_ms": timings,
            "total_ms": round((time.perf_counter() - t0) * 1000),
            "tokens": dict(self.tokens),
            "guardrails": dict(self.guardrails),
            "cost_usd": round(
                self.tokens["input"] / 1000 * s.cost_per_1k_input_tokens
                + self.tokens["output"] / 1000 * s.cost_per_1k_output_tokens,
                6,
            ),
        }

    def _failed(self, message: str, declared_type: str) -> dict:
        return {
            "status": "failed",
            "decision": "needs_review",
            "confidence": 0,
            "threshold": self.settings.confidence_threshold,
            "declared_type": declared_type,
            "predicted_type": None,
            "type_confidence": 0,
            "type_mismatch": False,
            "classification_reason": "",
            "extraction": None,
            "fields": {},
            "checks": [],
            "suspicious_signs": [],
            "summary": message + " A reviewer must check this document manually.",
            "warnings": [message],
            "sources": [],
            "meta": self._meta({}, time.perf_counter()),
        }
