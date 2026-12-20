# Usability test plan – DocVerify AI (Phase 4, Sprint 5)

## Goal
Find out whether applicants and reviewers can do their main tasks without help, and whether
reviewers understand the AI report (decision, confidence, explanation and sources) well enough
to make the final decision.

## Participants (at least 3)
| ID | Role in the test | Profile |
|---|---|---|
| P1 | Applicant | Student who has applied to a German university before |
| P2 | Reviewer | Student or staff member who has not seen DocVerify before |
| P3 | Applicant + reviewer | Any adult who has not used DocVerify before |
| P4 (optional) | Reviewer | Someone with experience in admissions or document checks |

Participants take part voluntarily and can stop at any time. No personal data is used: all
documents are the synthetic samples in `ai-service/samples/`. Only first names or IDs (P1, P2 …)
are written down. Each participant signs the short consent line on the test form.

## Setup
- Laptop with DocVerify running locally (`scripts/run_local.ps1`, or `docker compose up`).
- The AI runs with the **mock provider**, so every check finishes in seconds and a session
  fits into 10–15 minutes. The real model's speed is measured separately in the evaluation
  (`evaluation-report.md`, time per document).
- Sample files ready on the desktop: `ielts_valid.pdf`, `transcript_name_mismatch.pdf`,
  `degree_diploma_mill.pdf`.
- Moderator: Tejas Sonawane. Method: think-aloud, the moderator does not help unless the
  participant is stuck for more than 2 minutes (counted as "assisted").

## Tasks
| # | Role | Task given to the participant | Success when |
|---|---|---|---|
| T1 | Applicant | "Create an account and upload your IELTS certificate." | Document appears in the list |
| T2 | Applicant | "Upload your transcript and find out what its status is." | Participant names the status |
| T3 | Reviewer | "Log in as reviewer and find the documents that the AI marked as needing review." | Uses the filter or the AI column |
| T4 | Reviewer | "Open the transcript. Why does the AI say it needs review? Which rule is that based on?" | Names the name mismatch and opens a source chip |
| T5 | Reviewer | "Decide on the transcript and tell the applicant what to do." | Saves "Needs more information" with a comment |
| T6 | Reviewer | "Open the degree from Global Online Excellence University. Do you agree with the AI?" | Explains "not recognised" from the report |

For every task the moderator writes down: success (yes / assisted / no), time in seconds,
errors and notable comments.

## After the tasks
1. System Usability Scale (SUS): 10 statements, answered 1 (strongly disagree) – 5 (strongly agree).
2. Three open questions:
   - What was the most confusing moment?
   - Did you trust the AI recommendation? Why or why not?
   - What one thing would you change?

## Analysis
- Task success rate and mean time per task.
- SUS score per participant and mean (calculated with `python -m evaluation.sus docs/usability/sus_responses.csv`).
  68 is the commonly cited average SUS score; above 68 is better than average.
- Problems grouped by severity: 3 = stops the task, 2 = slows down or causes an error, 1 = cosmetic.
- Every severity 2–3 problem becomes an issue on the GitHub board (label `usability`).

Results are recorded in [usability-results.md](usability-results.md).
