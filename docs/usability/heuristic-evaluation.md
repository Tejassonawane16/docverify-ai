# Heuristic evaluation – DocVerify AI (Phase 4, Sprint 5)

**Method:** expert review (heuristic evaluation) by the author against Nielsen's 10 usability heuristics.
The six tasks of the [usability test plan](usability-test-plan.md) were walked through on the running system
(mock AI, synthetic samples) on 20 Dec 2026, with screenshots of each step.
**This is not a user test.** No participants took part; the test with at least 3 participants
([plan](usability-test-plan.md), [form](Usability_Test_Form.pdf), [results template](usability-results.md)) is
scheduled for Sprint 6 (Phase 5).

Severity: 3 = stops the task · 2 = slows the user down or leads to an error · 1 = cosmetic.

## Findings

| # | Task | Problem | Heuristic | Sev. | Proposed change |
|---|---|---|---|---|---|
| 1 | T1 | The document type is preselected as "Degree certificate". An IELTS certificate uploaded without changing it is accepted with the wrong type; the applicant is not told. | H5 Error prevention | 2 | Empty default ("Choose a type…") that must be selected; warn the applicant when the AI detects another type. |
| 2 | T4 | The check "Required information present" of a **transcript** cites S8, the **degree-certificate** template. The source is from the right document but the wrong section, which weakens trust in the citations. | H2 Match with the real world | 2 | Filter the template retrieval by document type (section), not only by source document. |
| 3 | T2, T3 | Three similar status words: applicant status "In review", AI recommendation "Needs review" and reviewer decision "Needs more information". | H4 Consistency | 2 | One glossary; rename the AI label to "Check needed" or show it with an icon; tooltip on each status. |
| 4 | T3 | The queue can be filtered by status only; documents the AI marked "needs review" have to be found by scanning the column or sorting by confidence. | H7 Flexibility and efficiency | 2 | Filter chips for the AI recommendation (Verified / Needs review / Rejected). |
| 5 | T2 | The applicant only sees "In review", with no expected time and no next step. | H1 Visibility of system status | 1 | Short text under the status: "A reviewer checks your document, usually within 3 working days." |
| 6 | T4 | Technical footer in the AI report ("mock/mock · prompts v1 · top-k 4 · pdf-text · 0.0 s") means nothing to reviewers. | H8 Aesthetic and minimalist design | 1 | Move it into a collapsed "Technical details" section. |
| 7 | T5 | The final-decision buttons are preselected with the AI's recommendation. This saves a click but may anchor the reviewer on the AI. | H3 User control and freedom | 1 | Keep, but show "suggested by AI" next to the preselected button. |
| 8 | T4 | Source chips (S1, S2 …) are small (about 20 px high) and only a short code; their purpose is not obvious on first use. | H6 Recognition rather than recall | 1 | Larger chips with a tooltip "Show the rule this check is based on". |

## What works well
- The report states clearly that it is "a recommendation only – the final decision is yours" (H10, responsible AI).
- Each check shows the rule, the values and the calculation, e.g. the full grade-conversion formula (H1, H2).
- Failed and unclear checks stand out by colour and icon; passed checks are green (H1).
- Sources open in place, so the reviewer does not lose the context (H6).
- Destructive actions are protected: deleting the account needs the word DELETE (H5); a comment is required for each decision.

## Screenshots
- [Upload with preselected type](he-upload.png) · [Review queue](he-queue.png) · [AI report with an opened source](he-report.png)
