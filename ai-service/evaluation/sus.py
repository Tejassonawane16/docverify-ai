"""System Usability Scale (SUS) score from a CSV of answers (usability test, Phase 4).

CSV columns: participant,q1,...,q10 with answers 1 (strongly disagree) to 5 (strongly agree).
Odd statements are positive (score = answer - 1), even ones negative (score = 5 - answer);
the sum is multiplied by 2.5, giving 0-100.

Run:  python -m evaluation.sus ../docs/usability/sus_responses.csv
"""

import csv
import statistics
import sys


def sus_score(answers: list[int]) -> float:
    if len(answers) != 10 or any(a not in (1, 2, 3, 4, 5) for a in answers):
        raise ValueError("SUS needs 10 answers between 1 and 5")
    total = sum((a - 1) if i % 2 == 0 else (5 - a) for i, a in enumerate(answers))
    return total * 2.5


def main(path: str) -> None:
    with open(path, newline="", encoding="utf-8") as f:
        rows = list(csv.DictReader(f))
    scores = {r["participant"]: sus_score([int(r[f"q{i}"]) for i in range(1, 11)]) for r in rows}
    for p, s in scores.items():
        print(f"{p}: {s:.1f}")
    if scores:
        print(f"Mean SUS: {statistics.mean(scores.values()):.1f} (n={len(scores)})")


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else "../docs/usability/sus_responses.csv")
