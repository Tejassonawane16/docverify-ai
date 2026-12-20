# Sprint 5 – Evaluation, testing and prompt optimisation (Phase 4)

**Dates:** 14 – 20 December 2026  
**Sprint goal:** Measure how well DocVerify AI works on labelled data, test the main user journeys automatically in CI,
compare prompt/RAG configurations with the real model and improve the system based on the findings.

## Sprint backlog

| Task | Result |
|---|---|
| Labelled synthetic dataset (valid, invalid, expired, inconsistent, manipulated) | 27 documents + 30 retrieval questions |
| Evaluation harness with all metrics | `ai-service/evaluation/run_eval.py`, `metrics.py` |
| Prompt version v2 and 3 configurations | `prompts/v2`, `evaluation/configs.json` |
| Unit / integration / E2E tests in CI | 92 AI-service, 42 backend, 12 frontend tests; 4 Playwright browser tests + smoke test |
| Real-model run (llama3.2:3b) | `evaluation/results/ollama-llama3.2-3b/` |
| Usability | heuristic evaluation done (8 findings); participant test (≥ 3) prepared, moved to Sprint 6 |
| Improvements | see below |

## Sprint review

- First real run: every document ended in "needs review". Cause: the model answered with plain values instead of
  value + evidence. Fixed by accepting plain values while keeping the evidence guardrail → extraction 100 %.
- v1 misclassified 8 documents because of the sample watermark; v2 fixed 7 of them (classification 96 %).
- v2's extra self-checks made the small model answer "unclear" → 8 valid documents sent to review (A: 2).
- No false "verified" or false "rejected" in any configuration; prompt injection detected and rejected.
- CI: Playwright E2E added; fixed the job for the runner's new Python 3.14 and an accessibility difference of empty tables.
- Heuristic evaluation of the UI: 8 problems, e.g. preselected document type, wrong template cited for transcripts.
- Details: [evaluation-report.md](../evaluation-report.md).

## Retrospective

- **Went well:** the cached harness made re-runs cheap; testing with the real model found problems the mock never shows.
- **To improve:** run the real model earlier (Docker problems on the laptop delayed it); keep prompts for small models
  simpler and avoid example values the model can copy.
- **Next sprint (6):** usability test with 3 participants, fix usability findings 1–4, final README, report with ethics and limits, video.
