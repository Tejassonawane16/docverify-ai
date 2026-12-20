# Evaluation results

Run: ollama-llama3.2:3b · model: llama3.2:3b · embeddings: fastembed · documents: 27 · check date: 2026-12-15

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

## Wrong decisions

- **A**: degree_nigeria.pdf (verified → needs_review), degree_scan.png (verified → needs_review)
- **B**: degree_iit.pdf (verified → needs_review), transcript_percentage.pdf (verified → needs_review), transcript_pakistan.pdf (verified → needs_review), ielts_valid.pdf (verified → needs_review), toefl_valid.pdf (verified → needs_review), passport_valid.pdf (verified → needs_review), passport_scan.png (verified → needs_review), degree_scan.png (verified → needs_review)
- **C**: degree_iit.pdf (verified → needs_review), transcript_pakistan.pdf (verified → needs_review), transcript_free_text.pdf (verified → needs_review), ielts_valid.pdf (verified → needs_review), toefl_valid.pdf (verified → needs_review), passport_valid.pdf (verified → needs_review), passport_scan.png (verified → needs_review), degree_scan.png (verified → needs_review)

## Confusion matrices (rows = expected, columns = predicted)

**A**

| expected \ predicted | verified | needs_review | rejected |
|---|---|---|---|
| verified | 10 | 2 | 0 |
| needs_review | 0 | 6 | 0 |
| rejected | 0 | 0 | 9 |

**B**

| expected \ predicted | verified | needs_review | rejected |
|---|---|---|---|
| verified | 4 | 8 | 0 |
| needs_review | 0 | 6 | 0 |
| rejected | 0 | 0 | 9 |

**C**

| expected \ predicted | verified | needs_review | rejected |
|---|---|---|---|
| verified | 4 | 8 | 0 |
| needs_review | 0 | 6 | 0 |
| rejected | 0 | 0 | 9 |

