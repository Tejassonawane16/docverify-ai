# Evaluation report – Phase 4 (Sprint 5)

Full report with method, dataset, discussion and improvements:
[DocVerify_AI_Phase4_Evaluation_Report.pdf](DocVerify_AI_Phase4_Evaluation_Report.pdf)

## How to reproduce

```powershell
# Windows, real local model (no Docker needed)
powershell -ExecutionPolicy Bypass -File scripts\run_evaluation.ps1
```
```bash
# Any OS, offline mock baseline (also runs in CI)
cd ai-service && python -m evaluation.run_eval --provider mock
```

- Dataset: `ai-service/evaluation/dataset/` – 27 synthetic documents with ground truth (`labels.json`)
  and 30 labelled retrieval questions (`retrieval_queries.json`); generator `generate.py`
- Configurations: `ai-service/evaluation/configs.json`
- Results: `ai-service/evaluation/results/ollama-llama3.2-3b/` (real model) and `.../mock/` (CI baseline)

## Results with llama3.2:3b (Ollama, laptop CPU) and bge-small embeddings

| Metric | A: Baseline: prompts v1, chunks 800/120, top-k 4 | B: Prompts v2, chunks 800/120, top-k 4 | C: Prompts v2, small chunks 400/60, top-k 6 |
|---|---|---|---|
| Classification accuracy | 70.4 % | 96.3 % | 96.3 % |
| Extraction accuracy (fields) | 100.0 % | 100.0 % | 100.0 % |
| Decision accuracy | 92.6 % | 70.4 % | 70.4 % |
| Decision macro precision | 0.917 | 0.810 | 0.810 |
| Decision macro recall | 0.944 | 0.778 | 0.778 |
| Decision macro F1 | 0.922 | 0.700 | 0.700 |
| F1 verified | 0.909 | 0.500 | 0.500 |
| F1 needs_review | 0.857 | 0.600 | 0.600 |
| F1 rejected | 1.000 | 1.000 | 1.000 |
| False 'verified' (critical) | 0 | 0 | 0 |
| Retrieval Hit@1 | 90.0 % | 90.0 % | 90.0 % |
| Retrieval Hit@k | 100.0 % (k=4) | 100.0 % (k=4) | 100.0 % (k=6) |
| Retrieval section Hit@k | 100.0 % | 100.0 % | 100.0 % |
| Retrieval MRR | 0.933 | 0.933 | 0.936 |
| Hallucination rate (caught) | 0.4 % | 0.3 % | 0.5 % |
| Invalid JSON answers | 47 | 24 | 25 |
| Time per document (mean) | 61.23 s | 53.32 s | 49.31 s |
| Time per document (p95) | 66.22 s | 68.92 s | 60.75 s |
| Tokens per document (in/out) | 4068 / 743 | 4758 / 713 | 4515 / 689 |
| Cost per document | $0.0000 | $0.0000 | $0.0000 |

## Findings

- **Prompt v2** improves classification from 70 % to 96 % (the model no longer treats the "sample" watermark as a
  reason to call a document "other") and halves invalid JSON answers (47 → 24).
- **But** v2's example self-checks make the 3B model answer "unclear" on valid documents, so 8 valid documents go to
  human review instead of 2 – decision accuracy falls from 93 % (A) to 70 % (B, C). **Best measured: A.**
- **No configuration wrongly verified or wrongly rejected a document.** All fraud cases (diploma mill, future date,
  wrong date order, prompt injection) and rule failures were rejected by the rules in code.
- Field extraction is 100 % (121/121) in all configurations after accepting the model's plain-value format.
- Retrieval with real embeddings: Hit@1 90 %, Hit@4 100 %, MRR 0.93 (hash embeddings in CI: Hit@1 63 %).
- Hallucination rate 0.3–0.5 %, every case caught by the guardrails.
- 50–60 s and about 5,200 tokens per document on a laptop CPU; no cost with the local model.

## Next step

Keep v2's classification and extraction prompts, remove the example check names from the verify prompt and tell it that
watermarks are not manipulation signs; re-run only the verify and report calls (cached harness).

## Usability evaluation

Sprint 5 used a **heuristic evaluation** (expert review against Nielsen's 10 heuristics, no participants):
8 problems found, 4 of medium severity, none blocking – see [usability/heuristic-evaluation.md](usability/heuristic-evaluation.md).
The test with at least 3 participants is prepared ([plan](usability/usability-test-plan.md),
[form](usability/Usability_Test_Form.pdf)) and scheduled for Sprint 6.
