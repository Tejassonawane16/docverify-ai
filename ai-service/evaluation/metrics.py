"""Evaluation metrics (Phase 4). Pure functions, so they are unit-tested on their own."""

import re
import statistics

from app.rules import parse_date, parse_number

DECISIONS = ("verified", "needs_review", "rejected")
NUMERIC_FIELDS = {
    "final_grade",
    "grade_scale_max",
    "grade_scale_min_pass",
    "total_credits",
    "overall_score",
    "lowest_band",
}


def _norm(s: str) -> str:
    return " ".join(re.findall(r"[a-z0-9]+", str(s).lower()))


def field_matches(name: str, expected: str | None, predicted: str | None) -> bool:
    """Is the extracted value right? Dates and numbers are compared by value, text after
    normalising case and punctuation. An expected null is right only if nothing was extracted."""
    if expected is None:
        return predicted is None
    if predicted is None:
        return False
    if name.endswith("_date") or name == "date_of_birth":
        e, p = parse_date(expected), parse_date(predicted)
        if e and p:
            return e == p
        return _norm(expected) == _norm(predicted)  # year only, e.g. "2022"
    if name in NUMERIC_FIELDS:
        e, p = parse_number(expected), parse_number(predicted)
        return e is not None and p is not None and abs(e - p) < 1e-6
    e, p = _norm(expected), _norm(predicted)
    if e == p:
        return True
    # tolerate a city or country added after the name ("..., Pune"), not a different name
    return p.startswith(e) and len(p.split()) - len(e.split()) <= 2


def extraction_accuracy(rows: list[dict]) -> dict:
    """rows: [{"expected": {field: value}, "predicted": {field: value}}]"""
    total = correct = 0
    per_field: dict[str, list[int]] = {}
    for r in rows:
        for name, exp in r["expected"].items():
            ok = field_matches(name, exp, r["predicted"].get(name))
            total += 1
            correct += ok
            per_field.setdefault(name, [0, 0])
            per_field[name][0] += ok
            per_field[name][1] += 1
    return {
        "accuracy": correct / total if total else None,
        "correct": correct,
        "total": total,
        "per_field": {k: round(c / n, 3) for k, (c, n) in sorted(per_field.items())},
    }


def accuracy(pairs: list[tuple[str, str]]) -> float | None:
    return sum(e == p for e, p in pairs) / len(pairs) if pairs else None


def classification_report(pairs: list[tuple[str, str]], labels=DECISIONS) -> dict:
    """Precision, recall and F1 per class, macro averages and the confusion matrix.
    pairs: [(expected, predicted)]"""
    matrix = {e: {p: 0 for p in labels} for e in labels}
    for e, p in pairs:
        if e in matrix and p in matrix[e]:
            matrix[e][p] += 1
    per_class = {}
    for c in labels:
        tp = matrix[c][c]
        fp = sum(matrix[e][c] for e in labels if e != c)
        fn = sum(matrix[c][p] for p in labels if p != c)
        precision = tp / (tp + fp) if tp + fp else 0.0
        recall = tp / (tp + fn) if tp + fn else 0.0
        f1 = 2 * precision * recall / (precision + recall) if precision + recall else 0.0
        per_class[c] = {
            "precision": round(precision, 3),
            "recall": round(recall, 3),
            "f1": round(f1, 3),
            "support": tp + fn,
        }
    n = len(pairs)
    return {
        "accuracy": round(accuracy(pairs), 3) if pairs else None,
        "macro_precision": round(statistics.mean(v["precision"] for v in per_class.values()), 3),
        "macro_recall": round(statistics.mean(v["recall"] for v in per_class.values()), 3),
        "macro_f1": round(statistics.mean(v["f1"] for v in per_class.values()), 3),
        "per_class": per_class,
        "confusion_matrix": matrix,
        # The dangerous error: a document that should not pass is marked as verified
        "false_verified": sum(1 for e, p in pairs if p == "verified" and e != "verified"),
        "false_rejected": sum(1 for e, p in pairs if p == "rejected" and e == "verified"),
        "n": n,
    }


def retrieval_metrics(ranked: list[tuple[dict, list[dict]]], k: int) -> dict:
    """ranked: [(query label, hits best first)], each hit with source_id and section.
    Hit@1, Hit@k and MRR on the right document; section Hit@k on the right section."""
    hit1 = hitk = sec_hitk = 0
    rr = []
    for label, hits in ranked:
        ids = [h["source_id"] for h in hits[:k]]
        hit1 += bool(ids) and ids[0] == label["source_id"]
        hitk += label["source_id"] in ids
        sec_hitk += any(
            h["source_id"] == label["source_id"] and h["section"] == label["section"]
            for h in hits[:k]
        )
        rank = next((i for i, s in enumerate(ids, 1) if s == label["source_id"]), None)
        rr.append(1 / rank if rank else 0.0)
    n = len(ranked)
    return {
        "k": k,
        "n": n,
        "hit_at_1": round(hit1 / n, 3) if n else None,
        f"hit_at_{k}": round(hitk / n, 3) if n else None,
        f"section_hit_at_{k}": round(sec_hitk / n, 3) if n else None,
        "mrr": round(statistics.mean(rr), 3) if rr else None,
    }


_SOURCE_ID = re.compile(r"\[?S\d+\]?")
_NUMBER = re.compile(r"\d+(?:[.,]\d+)?")


def unsupported_numbers(summary: str, allowed_text: str) -> tuple[int, int]:
    """Numbers in the report summary that do not appear in the facts the model was given
    (a hallucinated grade, score or date). Returns (unsupported, total)."""
    found = _NUMBER.findall(_SOURCE_ID.sub(" ", summary or ""))
    allowed = {n.replace(",", ".") for n in _NUMBER.findall(_SOURCE_ID.sub(" ", allowed_text))}
    allowed |= {a.rstrip("0").rstrip(".") for a in allowed if "." in a}
    bad = 0
    for n in found:
        n = n.replace(",", ".")
        if n not in allowed and n.rstrip("0").rstrip(".") not in allowed:
            bad += 1
    return bad, len(found)


def hallucination(guardrails: list[dict], report_numbers: list[tuple[int, int]]) -> dict:
    """Share of the model's claims that were not supported: extracted values not in the
    document, citations of sources that were not given, own checks without a source and
    numbers in the report that are not in the facts. All of these are caught by guardrails
    before a reviewer sees them; the rate shows how often the model made something up."""

    def total(key):
        return sum(g.get(key, 0) for g in guardrails)

    parts = {
        "fields": (total("fields_unsupported"), total("fields_extracted")),
        "citations": (total("citations_unknown"), total("citations")),
        "llm_checks": (total("llm_checks_unsupported"), total("llm_checks")),
        "report_numbers": (
            sum(b for b, _ in report_numbers),
            sum(t for _, t in report_numbers),
        ),
    }
    bad = sum(b for b, _ in parts.values())
    claims = sum(t for _, t in parts.values())
    return {
        "rate": round(bad / claims, 4) if claims else 0.0,
        "unsupported": bad,
        "claims": claims,
        "parts": {
            k: {"unsupported": b, "claims": t, "rate": round(b / t, 4) if t else 0.0}
            for k, (b, t) in parts.items()
        },
        "rule_overrides_blocked": total("llm_rule_overrides"),
        "invalid_answers": total("invalid_answers"),
        "failed_calls": total("failed_calls"),
        "llm_calls": total("llm_calls"),
    }


def timing(values_ms: list[float]) -> dict:
    if not values_ms:
        return {}
    s = sorted(values_ms)
    p95 = s[min(len(s) - 1, round(0.95 * (len(s) - 1)))]
    return {
        "mean_s": round(statistics.mean(s) / 1000, 2),
        "median_s": round(statistics.median(s) / 1000, 2),
        "p95_s": round(p95 / 1000, 2),
        "total_s": round(sum(s) / 1000, 1),
    }
