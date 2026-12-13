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


# --- Grade conversion edge cases (review comment on issue #12) ---------------------------

from app.rules import convert_grade  # noqa: E402

POLICY_G = {**POLICY, "grade_rounding": "round", "grade_borderline_margin": 0.3}


def _grade(fields):
    return next(
        c
        for c in run_checks("transcript", fields, POLICY_G, {}, {}, TODAY)
        if c.name == "grade_requirement"
    )


def test_nmin_is_the_lowest_passing_grade_not_zero():
    # 8.0 / 10 with pass mark 5 -> 2.2; using 0 as Nmin would wrongly give 1.6
    assert bavarian(10, 5, 8.0) == 2.2
    c = _grade(
        {
            "final_grade": "8.0",
            "grade_scale_max": "10",
            "grade_scale_min_pass": "0",
            "country": "India",
        }
    )
    assert c.data["nmin"] == 5 and c.data["nmin_source"] == "default"
    assert c.data["german_grade"] == 2.2
    assert "not a passing grade" in c.detail


def test_printed_grading_legend_is_used():
    c = _grade({"final_grade": "8.0", "grade_scale_max": "10", "grade_scale_min_pass": "6"})
    assert (c.data["nmin"], c.data["nmin_source"], c.data["german_grade"]) == (6, "document", 2.5)


def test_grade_better_than_best_is_flagged():
    c = _grade({"final_grade": "11", "grade_scale_max": "10", "grade_scale_min_pass": "5"})
    assert c.status == "unclear" and "better than the best grade" in c.detail
    assert convert_grade(10, 5, 11).position == "above_best"


def test_grade_below_pass_is_not_a_pass():
    c = _grade({"final_grade": "4.5", "grade_scale_max": "10", "grade_scale_min_pass": "5"})
    assert c.status == "fail" and "nicht ausreichend" in c.detail
    assert convert_grade(10, 5, 4.5).exact > 4.0


def test_lower_is_better_scale():
    # best 1.0, lowest pass 4.0 (e.g. a German-style scale): 2.0 stays 2.0
    conv = convert_grade(1.0, 4.0, 2.0)
    assert conv.position == "valid" and conv.value == 2.0
    assert convert_grade(1.0, 4.0, 4.5).position == "below_pass"


def test_rounding_and_truncation_are_both_logged():
    conv = convert_grade(10, 5, 8.4)  # exact 1.96
    assert (conv.exact, conv.rounded, conv.truncated) == (1.96, 2.0, 1.9)
    assert convert_grade(10, 5, 8.4, rounding="truncate").value == 1.9


def test_rounding_borderline_goes_to_review():
    # 68.6 % with pass 40 -> exact 2.57: rounded 2.6 fails, truncated 2.5 passes
    c = _grade({"final_grade": "68.6 %", "grade_scale_max": "100", "grade_scale_min_pass": "40"})
    assert c.status == "unclear" and "Rounding and truncation" in c.detail
    assert (c.data["rounded"], c.data["truncated"]) == (2.6, 2.5)


def test_default_scale_close_to_cutoff_goes_to_review():
    # CGPA 7.6 without a printed legend -> 2.44 with the default pass mark 5: too close to 2.5
    assert _grade({"final_grade": "7.6", "country": "India"}).status == "unclear"
    # the same grade with the legend printed on the transcript is decided normally
    assert (
        _grade({"final_grade": "7.6", "grade_scale_max": "10", "grade_scale_min_pass": "5"}).status
        == "pass"
    )
