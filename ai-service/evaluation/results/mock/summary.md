# Evaluation results

Run: mock · model: mock · embeddings: hash · documents: 27 · check date: 2026-12-15

| Metric | A: Baseline: prompts v1, chunks 800/120, top-k 4 | B: Prompts v2, chunks 800/120, top-k 4 | C: Prompts v2, small chunks 400/60, top-k 6 |
|---|---|---|---|
| Classification accuracy | 100.0 % | 100.0 % | 100.0 % |
| Extraction accuracy (fields) | 94.2 % | 94.2 % | 94.2 % |
| Decision accuracy | 96.3 % | 96.3 % | 96.3 % |
| Decision macro precision | 0.952 | 0.952 | 0.952 |
| Decision macro recall | 0.972 | 0.972 | 0.972 |
| Decision macro F1 | 0.960 | 0.960 | 0.960 |
| F1 verified | 0.957 | 0.957 | 0.957 |
| F1 needs_review | 0.923 | 0.923 | 0.923 |
| F1 rejected | 1.000 | 1.000 | 1.000 |
| False 'verified' (critical) | 0 | 0 | 0 |
| Retrieval Hit@1 | 63.3 % | 63.3 % | 56.7 % |
| Retrieval Hit@k | 90.0 % (k=4) | 90.0 % (k=4) | 96.7 % (k=6) |
| Retrieval section Hit@k | 70.0 % | 70.0 % | 76.7 % |
| Retrieval MRR | 0.742 | 0.742 | 0.716 |
| Hallucination rate (caught) | 0.0 % | 0.0 % | 0.0 % |
| Invalid JSON answers | 0 | 0 | 0 |
| Time per document (mean) | 0.04 s | 0.03 s | 0.03 s |
| Time per document (p95) | 0.33 s | 0.23 s | 0.23 s |
| Tokens per document (in/out) | 0 / 0 | 0 / 0 | 0 / 0 |
| Cost per document | $0.0000 | $0.0000 | $0.0000 |

## Wrong decisions

- **A**: transcript_free_text.pdf (verified → needs_review)
- **B**: transcript_free_text.pdf (verified → needs_review)
- **C**: transcript_free_text.pdf (verified → needs_review)

## Confusion matrices (rows = expected, columns = predicted)

**A**

| expected \ predicted | verified | needs_review | rejected |
|---|---|---|---|
| verified | 11 | 1 | 0 |
| needs_review | 0 | 6 | 0 |
| rejected | 0 | 0 | 9 |

**B**

| expected \ predicted | verified | needs_review | rejected |
|---|---|---|---|
| verified | 11 | 1 | 0 |
| needs_review | 0 | 6 | 0 |
| rejected | 0 | 0 | 9 |

**C**

| expected \ predicted | verified | needs_review | rejected |
|---|---|---|---|
| verified | 11 | 1 | 0 |
| needs_review | 0 | 6 | 0 |
| rejected | 0 | 0 | 9 |

