# Scenarios

---

# Scenario 1 — Submitting an Application
**Written by:** Tejas Sonawane

## Objective
Submit all documents once and fix a problem before the deadline.

## Actor
- Arjun Mehta — Applicant

## Activities
1. Arjun registers on the DocVerify AI portal with his email address.
2. He uploads his degree certificate, transcript and IELTS certificate and selects the document type for each.
3. The documents show the status *Processing* while the AI checks them, then *In review*.
4. Two days later the degree certificate and transcript are *Verified*.
5. The IELTS certificate is marked *Needs more information* with the reviewer's comment that it is older than two years.
6. Arjun books a new test and uploads the new certificate as version 2.
7. After the admission decision he deletes his account and documents.

## Problem / Gap
Without the portal, Arjun would wait weeks for vague feedback by email and might find out about the expired certificate too late.

## Resolution
DocVerify AI gives Arjun a clear status and a specific reason per document, so he can fix problems early.

---

# Scenario 2 — Working Through the Review Queue
**Written by:** Tejas Sonawane

## Objective
Process the daily queue quickly while making correct decisions.

## Actor
- Katrin Weber — Admissions Reviewer

## Activities
1. Katrin logs in and opens the review queue; overnight, 46 documents were checked by the AI.
2. She filters for *Needs review* and sorts by confidence, lowest first.
3. A transcript is rated *Needs review* (confidence 52): the name is written "Mehta Arjun S." while the passport says "Arjun Sanjay Mehta".
4. The report shows the grade conversion: CGPA 8.1 of 10 = German grade 2.1, citing the grade conversion rules.
5. Katrin checks the documents, decides the name difference is only formatting, overrides the AI to *Verified* and writes a comment.
6. She confirms the routine high-confidence cases quickly.

## Problem / Gap
Without DocVerify AI, Katrin would retype data, convert grades by hand and search several sources for the rules.

## Resolution
The AI does the reading, calculating and rule lookup; Katrin focuses on the uncertain cases and makes the final decision.

---

# Scenario 3 — Catching a Manipulated Certificate
**Written by:** Tejas Sonawane

## Objective
Detect a document that does not meet the rules or looks manipulated.

## Actor
- Katrin Weber — Admissions Reviewer

## Activities
1. A degree certificate is rated *Rejected* with high confidence.
2. The report lists the failed checks with their sources: the institution is on the list of not recognised institutions, and the graduation date is before the enrolment date.
3. Katrin opens the cited rules and compares them with the original document.
4. She confirms the rejection with a comment; the decision is stored in the audit log.

## Problem / Gap
Diploma-mill degrees and inconsistent dates are easy to miss when checking hundreds of documents by hand.

## Resolution
Rule checks in code and cited sources make suspicious documents visible and every rejection defensible.

---

# Scenario 4 — Preparing a New Intake
**Written by:** Tejas Sonawane

## Objective
Keep the system and its rules up to date without a developer.

## Actor
- Daniel Hoffmann — System Administrator

## Activities
1. Daniel starts the latest version with `docker compose up` and checks the AI status on the admin page.
2. He creates accounts for two new reviewers and deactivates a colleague who has left.
3. The English requirement changed from IELTS 6.0 to 6.5: he uploads the new language-requirements document to the knowledge base; it is re-indexed automatically.
4. He opens the Langflow editor (port 7860) to check that the LLM flow is running.
5. After a week he checks the statistics: reviewers override the AI in 18 % of language-certificate cases, so he raises top-k in `.env`.
6. He reviews the audit log after a complaint from an applicant.

## Problem / Gap
Rule changes and AI tuning usually need a developer, and decisions are hard to trace.

## Resolution
Knowledge-base management, configuration in `.env`, the visible Langflow flow and the audit log keep the system current, tunable and traceable.

---
