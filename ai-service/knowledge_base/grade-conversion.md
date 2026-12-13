---
id: grade-conversion
title: Grade conversion – Modified Bavarian Formula
version: 1.3
category: grades
updated: 2026-12-05
---

# Grade conversion with the Modified Bavarian Formula

## Formula
Foreign grades are converted to the German grade scale (1.0 = best, 4.0 = lowest pass) with
the Modified Bavarian Formula:

German grade = 1 + 3 × (Nmax − Nd) / (Nmax − Nmin)

- Nmax = best possible grade in the foreign system
- Nmin = lowest passing grade in the foreign system
- Nd = grade achieved by the applicant

The result is rounded half up to one decimal place (1.96 becomes 2.0) and is never better than
1.0 or worse than 4.0 for a passed degree. The minimum requirement for the MSc Data Science is 2.5.

## Lowest passing grade (Nmin)
Nmin is the lowest grade with which a course or degree is passed. It is never simply the bottom
of the scale: on a 0–10 scale with a pass mark of 5, Nmin is 5, not 0. Using 0 makes every grade
look better (8.0 out of 10 gives 1.6 instead of the correct 2.2). The pass mark differs between
institutions (for example 4, 5 or 6 on 10-point scales and 40, 50 or 60 on percentage scales),
so the grading legend printed on the transcript is used whenever it states Nmax and Nmin. Only if
it does not, the default for the country below is used, and results close to the cutoff are
checked by a reviewer.

## Boundary cases
- A grade equal to or better than Nmax converts to 1.0. A grade better than Nmax is impossible
  and points to a wrong scale or a reading error; a reviewer must check it.
- A grade worse than Nmin is not a pass. It converts to a value worse than 4.0
  ("nicht ausreichend") and does not meet the requirement.
- Scales where a lower number is better (for example 1.0 best, 4.0 lowest pass) use the same
  formula with Nmax = the best grade and Nmin = the lowest passing grade.

## Rounding and borderline cases
Reviewers see the exact unrounded result as well as the rounded and the truncated value. If
rounding and truncation lead to different results at the 2.5 cutoff (for example 2.57: rounded
2.6, truncated 2.5), the case is decided by a reviewer according to the examination regulations.

## Grade scales by country
Use the scale printed on the transcript if it is given. Otherwise use these defaults:

| Country | Grade system | Nmax | Nmin |
|---|---|---|---|
| India | CGPA out of 10 | 10 | 5 |
| India | Percentage | 100 | 40 |
| Pakistan | CGPA out of 4 | 4 | 2 |
| Nigeria | CGPA out of 5 | 5 | 1.5 |
| Türkiye | GPA out of 4 | 4 | 2 |
| United States | GPA out of 4 | 4 | 1 |

## Worked example
An Indian applicant has a CGPA of 8.1 out of 10, with a minimum pass of 5.
German grade = 1 + 3 × (10 − 8.1) / (10 − 5) = 1 + 3 × 1.9 / 5 = 2.14, rounded 2.1.
2.1 is better than 2.5, so the academic grade requirement is met.
