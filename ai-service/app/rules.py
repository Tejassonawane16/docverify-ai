"""Deterministic checks (US-09, US-11, US-12).

Anything that can be calculated exactly is calculated here, in code, and not by the language
model: grade conversion, score thresholds, expiry dates, date order and name comparison.
The LLM cannot overrule these results. Each check names the knowledge-base document that
contains the rule, so the report can cite it.
"""

import re
import unicodedata
from dataclasses import dataclass, field
from datetime import date

MONTHS = {
    m: i
    for i, names in enumerate(
        [
            ("jan", "january"),
            ("feb", "february"),
            ("mar", "march"),
            ("apr", "april"),
            ("may",),
            ("jun", "june"),
            ("jul", "july"),
            ("aug", "august"),
            ("sep", "sept", "september"),
            ("oct", "october"),
            ("nov", "november"),
            ("dec", "december"),
        ],
        start=1,
    )
    for m in names
}

RELATED_FIELDS = (
    "computer",
    "data",
    "math",
    "statistic",
    "information",
    "electrical",
    "electronic",
    "software",
    "artificial intelligence",
    "it",
)


@dataclass
class RuleCheck:
    name: str
    label: str
    status: str  # pass, fail or unclear
    detail: str
    source_id: str  # knowledge-base document that contains the rule
    query: str  # search query used to retrieve the rule for the citation
    data: dict = field(default_factory=dict)
    sources: list[str] = field(default_factory=list)

    def as_dict(self) -> dict:
        return {
            "name": self.name,
            "label": self.label,
            "status": self.status,
            "detail": self.detail,
            "sources": self.sources,
            "origin": "rule",
            "data": self.data,
        }


# ---------------------------------------------------------------- parsing helpers


def parse_number(value) -> float | None:
    if value is None:
        return None
    m = re.search(r"-?\d+(?:[.,]\d+)?", str(value))
    return float(m.group(0).replace(",", ".")) if m else None


def parse_date(value) -> date | None:
    """Understands 2024-03-12, 12/03/2024, 12.03.2024, 12 March 2024, March 12, 2024, March 2024."""
    if not value:
        return None
    s = str(value).strip().lower().replace(",", " ")
    m = re.search(r"(\d{4})-(\d{1,2})-(\d{1,2})", s)
    if m:
        y, mo, d = map(int, m.groups())
        return _safe(y, mo, d)
    m = re.search(r"(\d{1,2})[./-](\d{1,2})[./-](\d{4})", s)
    if m:  # day first (European and Indian format)
        d, mo, y = map(int, m.groups())
        return _safe(y, mo, d)
    tokens = re.findall(r"[a-z]+|\d+", s)
    month = next((MONTHS[t] for t in tokens if t in MONTHS), None)
    numbers = [int(t) for t in tokens if t.isdigit()]
    year = next((n for n in numbers if 1900 <= n <= 2100), None)
    if month and year:
        day = next((n for n in numbers if 1 <= n <= 31 and n != year), 1)
        return _safe(year, month, day)
    return None


def _safe(y: int, mo: int, d: int) -> date | None:
    try:
        return date(y, mo, d)
    except ValueError:
        return None


def add_years(d: date, years: int) -> date:
    try:
        return d.replace(year=d.year + years)
    except ValueError:  # 29 February
        return d.replace(year=d.year + years, day=28)


def _plain(s: str) -> str:
    s = unicodedata.normalize("NFKD", s).encode("ascii", "ignore").decode()
    return re.sub(r"[^a-z0-9 ]+", " ", s.lower())


def name_tokens(name: str) -> list[str]:
    return [t for t in _plain(name).split() if t]


def compare_names(a: str, b: str) -> str:
    """Returns "same", "similar" (other order, initials or a missing middle name) or "different"."""
    ta, tb = name_tokens(a), name_tokens(b)
    if not ta or not tb:
        return "different"
    if ta == tb:
        return "same"
    short, long_ = sorted((ta, tb), key=len)

    def matches(tok: str) -> bool:
        return any(t == tok or (len(tok) == 1 and t.startswith(tok)) for t in long_)

    if all(matches(t) for t in short) and len(set(short) & set(long_)) >= 1:
        return "similar"
    return "different"


# ------------------------------------------------------------------- grade conversion


def bavarian(nmax: float, nmin: float, nd: float) -> float:
    """Modified Bavarian Formula: 1 + 3 * (Nmax - Nd) / (Nmax - Nmin), limited to 1.0 - 4.0."""
    if nmax == nmin:
        raise ValueError("Nmax and Nmin must be different")
    grade = 1 + 3 * (nmax - nd) / (nmax - nmin)
    return round(min(4.0, max(1.0, grade)) + 1e-9, 1)


def grade_scale(fields: dict, policy: dict) -> tuple[float, float, str] | None:
    """Finds Nmax and Nmin: from the document if printed, otherwise the country default."""
    nmax = parse_number(fields.get("grade_scale_max"))
    nmin = parse_number(fields.get("grade_scale_min_pass"))
    grade_text = str(fields.get("final_grade") or "")
    nd = parse_number(grade_text)
    country = _plain(str(fields.get("country") or ""))
    scales = policy["grade_scales"]
    if nmax and nmin is not None and nmax != nmin:
        return nmax, nmin, "scale printed on the document"
    percent = "%" in grade_text or (nd is not None and nd > 10) or nmax == 100
    for key, sc in scales.items():
        if sc["country"] in country and (("percentage" in key) == percent):
            if nmax and nmax != sc["max"]:
                continue
            return sc["max"], sc["min"], f"default scale for {sc['country'].title()}"
    if nmax == 10 or (nd is not None and 4 < nd <= 10 and not nmax):
        sc = scales["india_cgpa"]
        return sc["max"], sc["min"], "10-point CGPA scale (default minimum pass 5)"
    if percent:
        sc = scales["india_percentage"]
        return sc["max"], sc["min"], "percentage scale (default minimum pass 40)"
    return None


# ------------------------------------------------------------ institution recognition


def parse_institutions(markdown: str) -> dict[str, str]:
    """Reads the institution list: {"savitribai phule pune university": "H+", ...}."""
    result, status = {}, None
    for line in markdown.splitlines():
        h = re.match(r"^#{2,3}\s+(.*)$", line)
        if h:
            status = (
                "H-" if "h-" in h.group(1).lower() else "H+" if "h+" in h.group(1).lower() else None
            )
            continue
        item = re.match(r"^\s*[-*]\s+(.+)$", line)
        if item and status:
            name = re.sub(r"\(.*?\)", "", item.group(1).split(",")[0]).strip()
            result[_plain(name).strip()] = status
    return result


def find_institution(name: str, institutions: dict[str, str]) -> tuple[str | None, str | None]:
    plain = " ".join(_plain(name).split())
    if not plain:
        return None, None
    for known, status in institutions.items():
        k = " ".join(known.split())
        if k and (k in plain or (len(plain) > 12 and plain in k)):
            return known, status
    return None, None


# ------------------------------------------------------------------------- the checks


def _missing_fields(doc_type: str, fields: dict, policy: dict) -> RuleCheck:
    required = policy["required_fields"].get(doc_type, [])
    missing = [f for f in required if not fields.get(f)]
    return RuleCheck(
        "required_fields",
        "Required information present",
        "unclear" if missing else "pass",
        ("Missing: " + ", ".join(missing).replace("_", " "))
        if missing
        else "All required fields were found.",
        "document-templates",
        f"what a genuine {doc_type.replace('_', ' ')} contains",
        {"missing": missing},
    )


def _dates(fields: dict, today: date, policy: dict) -> list[RuleCheck]:
    checks = []
    future = [
        k
        for k in (
            "graduation_date",
            "test_date",
            "completion_date",
            "enrolment_date",
            "date_of_birth",
        )
        if (d := parse_date(fields.get(k))) and d > today
    ]
    if future:
        checks.append(
            RuleCheck(
                "no_future_dates",
                "No dates in the future",
                "fail",
                "Date(s) in the future: " + ", ".join(future).replace("_", " ") + ".",
                "admission-rules",
                "no document date may lie in the future",
                {"fields": future},
            )
        )
    dob = parse_date(fields.get("date_of_birth"))
    if dob and dob <= today:
        age = (today - dob).days // 365
        if age < policy.get("min_age_years", 16):
            checks.append(
                RuleCheck(
                    "plausible_age",
                    "Plausible date of birth",
                    "fail",
                    f"The date of birth gives an age of {age} years, which is not plausible.",
                    "document-templates",
                    "impossible dates a person younger than 16",
                    {"age": age},
                )
            )
    start, end = (
        parse_date(fields.get("enrolment_date")),
        parse_date(fields.get("completion_date") or fields.get("graduation_date")),
    )
    if start and end:
        ok = start < end
        checks.append(
            RuleCheck(
                "date_order",
                "Graduation after enrolment",
                "pass" if ok else "fail",
                f"Enrolment {start.isoformat()}, completion {end.isoformat()}"
                + ("." if ok else ": completion is not after enrolment."),
                "admission-rules",
                "graduation date must be after the enrolment date",
            )
        )
    return checks


def _institution(fields: dict, institutions: dict[str, str]) -> RuleCheck:
    name = fields.get("institution") or ""
    known, status = find_institution(name, institutions)
    if status == "H+":
        return RuleCheck(
            "institution_recognised",
            "Institution recognised",
            "pass",
            f"'{name}' is listed as recognised (H+).",
            "recognised-institutions",
            f"recognised institutions status H+ {name}",
            {"match": known},
        )
    if status == "H-":
        return RuleCheck(
            "institution_recognised",
            "Institution recognised",
            "fail",
            f"'{name}' is listed as NOT recognised (H-); degrees from it are not accepted.",
            "recognised-institutions",
            f"not recognised institutions diploma mills {name}",
            {"match": known},
        )
    return RuleCheck(
        "institution_recognised",
        "Institution recognised",
        "unclear",
        f"'{name or 'unknown'}' is not on the list of institutions; a reviewer must check it manually.",
        "recognised-institutions",
        f"institutions not on this list must be checked manually {name}",
    )


def _grade(fields: dict, policy: dict) -> RuleCheck:
    nd = parse_number(fields.get("final_grade"))
    scale = grade_scale(fields, policy)
    q = "Modified Bavarian Formula grade conversion minimum 2.5"
    if nd is None or scale is None:
        return RuleCheck(
            "grade_requirement",
            "Final grade meets the minimum (German 2.5)",
            "unclear",
            "The final grade or its scale could not be determined, so it was not converted.",
            "grade-conversion",
            q,
        )
    nmax, nmin, how = scale
    german = bavarian(nmax, nmin, nd)
    minimum = policy["min_german_grade"]
    ok = german <= minimum
    return RuleCheck(
        "grade_requirement",
        "Final grade meets the minimum (German 2.5)",
        "pass" if ok else "fail",
        f"{nd:g} on a scale {nmax:g}–{nmin:g} ({how}) = German grade {german:.1f} "
        f"(1 + 3 × ({nmax:g} − {nd:g}) / ({nmax:g} − {nmin:g})); minimum is {minimum}.",
        "grade-conversion",
        q,
        {"nmax": nmax, "nmin": nmin, "nd": nd, "german_grade": german},
    )


def _subject(fields: dict) -> RuleCheck:
    text = _plain(f"{fields.get('degree_title') or ''} {fields.get('field_of_study') or ''}")
    words = set(text.split())
    ok = any((k in words) if " " not in k and len(k) <= 3 else (k in text) for k in RELATED_FIELDS)
    return RuleCheck(
        "subject_related",
        "Degree in a related field",
        "pass" if ok else "unclear",
        f"Degree: '{(fields.get('degree_title') or '').strip()} {(fields.get('field_of_study') or '').strip()}'."
        + (
            ""
            if ok
            else " The field could not be confirmed as related; a reviewer should check it."
        ),
        "admission-rules",
        "degree in computer science data science mathematics closely related field",
    )


def _language(fields: dict, today: date, policy: dict) -> list[RuleCheck]:
    name = _plain(str(fields.get("test_name") or ""))
    tests = policy["language_tests"]
    key = next((k for k in tests if k in name), None)
    q_tests = "accepted tests and minimum scores IELTS TOEFL Cambridge"
    if key is None or "general" in name or "duolingo" in name:
        status = "fail" if ("general" in name or "duolingo" in name) else "unclear"
        return [
            RuleCheck(
                "test_accepted",
                "Accepted language test",
                status,
                f"Test '{fields.get('test_name') or 'unknown'}' is "
                + ("not accepted." if status == "fail" else "not recognised as an accepted test."),
                "language-requirements",
                q_tests,
            )
        ]
    t = tests[key]
    checks = [
        RuleCheck(
            "test_accepted",
            "Accepted language test",
            "pass",
            f"{t['label']} is an accepted test.",
            "language-requirements",
            q_tests,
        )
    ]
    overall = parse_number(fields.get("overall_score"))
    lowest = parse_number(fields.get("lowest_band"))
    if overall is None:
        checks.append(
            RuleCheck(
                "score_requirement",
                "Minimum score reached",
                "unclear",
                "The overall score could not be read.",
                "language-requirements",
                q_tests,
            )
        )
    else:
        ok = overall >= t["min_overall"] and (lowest is None or lowest >= t["min_section"])
        detail = f"Overall {overall:g} (minimum {t['min_overall']:g})"
        if lowest is not None:
            detail += f", lowest section {lowest:g} (minimum {t['min_section']:g})"
        checks.append(
            RuleCheck(
                "score_requirement",
                "Minimum score reached",
                "pass" if ok else "fail",
                detail + ".",
                "language-requirements",
                q_tests,
                {"overall": overall, "lowest": lowest},
            )
        )
    test_date = parse_date(fields.get("test_date"))
    years = policy["certificate_validity_years"]
    q_valid = "test results valid for two years expired certificate"
    if test_date is None:
        checks.append(
            RuleCheck(
                "certificate_valid",
                f"Test taken within {years} years",
                "unclear",
                "The test date could not be read.",
                "language-requirements",
                q_valid,
            )
        )
    else:
        valid_until = add_years(test_date, years)
        ok = valid_until >= today
        checks.append(
            RuleCheck(
                "certificate_valid",
                f"Test taken within {years} years",
                "pass" if ok else "fail",
                f"Test date {test_date.isoformat()}, valid until {valid_until.isoformat()}"
                + ("." if ok else f": EXPIRED on the check date {today.isoformat()}."),
                "language-requirements",
                q_valid,
                {"valid_until": valid_until.isoformat()},
            )
        )
    return checks


def _id_valid(fields: dict, today: date) -> RuleCheck:
    expiry = parse_date(fields.get("expiry_date"))
    q = "identity document must be valid not expired"
    if expiry is None:
        return RuleCheck(
            "id_valid",
            "Identity document not expired",
            "unclear",
            "The expiry date could not be read.",
            "admission-rules",
            q,
        )
    ok = expiry >= today
    return RuleCheck(
        "id_valid",
        "Identity document not expired",
        "pass" if ok else "fail",
        f"Expiry date {expiry.isoformat()}" + ("." if ok else ": the document has expired."),
        "admission-rules",
        q,
    )


def _consistency(fields: dict, context: dict) -> list[RuleCheck]:
    """US-11: compare this document with the applicant's account and other documents."""
    checks = []
    name = fields.get("full_name")
    others = [
        (o.get("doc_type", "document"), o.get("fields") or {})
        for o in context.get("other_documents", [])
    ]
    references = []
    if context.get("applicant_name"):
        references.append(("account", context["applicant_name"]))
    references += [(t, f["full_name"]) for t, f in others if f.get("full_name")]
    if name and references:
        results = [(src, ref, compare_names(name, ref)) for src, ref in references]
        worst = (
            "different"
            if any(r == "different" for *_, r in results)
            else ("similar" if any(r == "similar" for *_, r in results) else "same")
        )
        status = {"same": "pass", "similar": "unclear", "different": "unclear"}[worst]
        diffs = [f"{src.replace('_', ' ')}: '{ref}'" for src, ref, r in results if r != "same"]
        detail = f"Name '{name}' " + (
            "matches all other records."
            if worst == "same"
            else ("is written differently than in " if worst == "similar" else "does not match ")
            + "; ".join(diffs)
            + "."
        )
        checks.append(
            RuleCheck(
                "name_consistency",
                "Name matches the other documents",
                status,
                detail,
                "admission-rules",
                "full name must be the same on all documents order of names abbreviated",
                {"result": worst},
            )
        )
    dob = parse_date(fields.get("date_of_birth"))
    other_dobs = [(t, parse_date(f.get("date_of_birth"))) for t, f in others]
    other_dobs = [(t, d) for t, d in other_dobs if d]
    if dob and other_dobs:
        diff = [f"{t.replace('_', ' ')}: {d.isoformat()}" for t, d in other_dobs if d != dob]
        checks.append(
            RuleCheck(
                "dob_consistency",
                "Date of birth matches the other documents",
                "fail" if diff else "pass",
                f"Date of birth {dob.isoformat()}"
                + (
                    " differs from " + "; ".join(diff) + "."
                    if diff
                    else " matches the other documents."
                ),
                "admission-rules",
                "date of birth must be the same on all documents",
            )
        )
    return checks


def run_checks(
    doc_type: str,
    fields: dict,
    policy: dict,
    institutions: dict[str, str],
    context: dict | None = None,
    today: date | None = None,
) -> list[RuleCheck]:
    context = context or {}
    today = today or date.today()
    checks = [_missing_fields(doc_type, fields, policy)]
    checks += _dates(fields, today, policy)
    if doc_type in ("degree_certificate", "transcript"):
        checks.append(_institution(fields, institutions))
    if doc_type == "degree_certificate":
        checks.append(_subject(fields))
    if doc_type == "transcript" or (doc_type == "degree_certificate" and fields.get("final_grade")):
        checks.append(_grade(fields, policy))
    if doc_type == "language_certificate":
        checks += _language(fields, today, policy)
    if doc_type == "id_document":
        checks.append(_id_valid(fields, today))
    checks += _consistency(fields, context)
    return checks
