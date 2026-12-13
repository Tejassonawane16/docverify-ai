from datetime import date

import pytest

from app.rules import (
    bavarian,
    compare_names,
    find_institution,
    grade_scale,
    parse_date,
    parse_institutions,
    parse_number,
    run_checks,
)

POLICY = {
    "min_german_grade": 2.5,
    "certificate_validity_years": 2,
    "min_age_years": 16,
    "language_tests": {
        "ielts": {"label": "IELTS Academic", "min_overall": 6.5, "min_section": 6.0}
    },
    "grade_scales": {
        "india_cgpa": {"country": "india", "max": 10, "min": 5},
        "india_percentage": {"country": "india", "max": 100, "min": 40},
        "pakistan": {"country": "pakistan", "max": 4, "min": 2},
    },
    "required_fields": {"language_certificate": ["full_name", "test_date", "overall_score"]},
}
TODAY = date(2026, 12, 5)


@pytest.mark.parametrize(
    ("nmax", "nmin", "nd", "expected"),
    [(10, 5, 8.1, 2.1), (10, 5, 6.2, 3.3), (10, 5, 10, 1.0), (100, 40, 75, 2.3), (4, 2, 3.5, 1.8)],
)
def test_bavarian_formula(nmax, nmin, nd, expected):
    assert bavarian(nmax, nmin, nd) == expected


def test_bavarian_is_limited_to_german_scale():
    assert bavarian(10, 5, 4) == 4.0  # below the pass mark is capped at 4.0
    with pytest.raises(ValueError):
        bavarian(5, 5, 4)


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        ("2024-03-12", date(2024, 3, 12)),
        ("12/03/2024", date(2024, 3, 12)),
        ("12.03.2024", date(2024, 3, 12)),
        ("15 June 2023", date(2023, 6, 15)),
        ("June 15, 2023", date(2023, 6, 15)),
        ("March 2024", date(2024, 3, 1)),
        ("not a date", None),
        (None, None),
    ],
)
def test_parse_date(text, expected):
    assert parse_date(text) == expected


def test_parse_number():
    assert parse_number("CGPA 8.1") == 8.1
    assert parse_number("78,5 %") == 78.5
    assert parse_number(None) is None


def test_compare_names():
    assert compare_names("Arjun Sanjay Mehta", "arjun sanjay mehta") == "same"
    assert compare_names("Mehta Arjun S.", "Arjun Sanjay Mehta") == "similar"
    assert compare_names("Arjun Mehta", "Priya Nair") == "different"


def test_grade_scale_from_document_or_country_default():
    assert grade_scale(
        {"final_grade": "8.1", "grade_scale_max": "10", "grade_scale_min_pass": "5"}, POLICY
    )[:2] == (10, 5)
    assert grade_scale({"final_grade": "78 %", "country": "India"}, POLICY)[:2] == (100, 40)
    assert grade_scale({"final_grade": "3.2", "country": "Pakistan"}, POLICY)[:2] == (4, 2)
    assert grade_scale({"final_grade": "3.2"}, POLICY) is None  # unknown 4-point scale


def test_institution_list_parsing():
    md = "## India (status H+)\n- University of Mumbai, Mumbai\n## Not recognised (status H-)\n- Fake Online University\n"
    inst = parse_institutions(md)
    assert inst == {"university of mumbai": "H+", "fake online university": "H-"}
    assert find_institution("UNIVERSITY OF MUMBAI, India", inst)[1] == "H+"
    assert find_institution("Unknown College", inst) == (None, None)


def _status(checks, name):
    return next(c.status for c in checks if c.name == name)


def test_language_certificate_expired_and_score():
    fields = {
        "full_name": "A B",
        "test_name": "IELTS Academic",
        "test_date": "10 May 2023",
        "overall_score": "7.0",
        "lowest_band": "5.5",
    }
    checks = run_checks("language_certificate", fields, POLICY, {}, {}, TODAY)
    assert _status(checks, "certificate_valid") == "fail"
    assert _status(checks, "score_requirement") == "fail"  # one band below 6.0
    assert _status(checks, "test_accepted") == "pass"


def test_missing_fields_and_future_dates():
    checks = run_checks(
        "language_certificate",
        {"test_name": "IELTS", "test_date": "2027-01-01"},
        POLICY,
        {},
        {},
        TODAY,
    )
    assert _status(checks, "required_fields") == "unclear"
    assert _status(checks, "no_future_dates") == "fail"


def test_cross_document_consistency():
    ctx = {
        "applicant_name": "Arjun Sanjay Mehta",
        "other_documents": [
            {
                "doc_type": "id_document",
                "fields": {"full_name": "Arjun Sanjay Mehta", "date_of_birth": "14/02/2001"},
            }
        ],
    }
    checks = run_checks(
        "transcript",
        {"full_name": "Mehta Arjun S.", "date_of_birth": "2001-02-15"},
        POLICY,
        {},
        ctx,
        TODAY,
    )
    assert _status(checks, "name_consistency") == "unclear"
    assert _status(checks, "dob_consistency") == "fail"
