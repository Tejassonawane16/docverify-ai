"""Runs the labelled dataset through the verification pipeline and computes the Phase 4 metrics.

Examples (from the ai-service folder):
  python -m evaluation.run_eval --provider mock                     # fast, offline (CI)
  python -m evaluation.run_eval --provider ollama --model llama3.2:3b \\
         --ollama-url http://localhost:11434 --embedding fastembed     # real local model

Every configuration in configs.json (prompt version, chunk size, top-k) gets its own
knowledge-base index and runs the same documents. LLM answers are cached on disk, so an
interrupted run continues where it stopped, and configurations with the same prompt reuse
the identical calls (the time of the original call is still counted).
"""

import argparse
import hashlib
import json
import os
import shutil
import sys
import tempfile
import time
from datetime import date
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
sys.path.insert(0, str(ROOT))

from app.config import Settings, get_settings  # noqa: E402
from app.embeddings import make_embedder  # noqa: E402
from app.knowledge import KnowledgeBase  # noqa: E402
from app.llm import LLMClient, LLMError, LLMRequest, LLMResult, get_llm  # noqa: E402
from app.pipeline import Pipeline  # noqa: E402
from evaluation import metrics  # noqa: E402

DATASET = HERE / "dataset"
WINDOWS_TESSERACT = Path(r"C:\Program Files\Tesseract-OCR\tesseract.exe")


class CachingLLM(LLMClient):
    """Stores every answer on disk, keyed by model and prompt."""

    def __init__(self, inner: LLMClient, cache_dir: Path):
        self.inner = inner
        self.settings = inner.settings
        self.model = inner.model
        self.provider = inner.provider
        self.dir = cache_dir
        self.actual_ms = 0.0  # time spent waiting for the model in this run
        self.effective_ms = 0.0  # time the calls took originally (cache hits included)
        self.hits = self.misses = 0

    def _key(self, r: LLMRequest) -> str:
        raw = json.dumps(
            [self.provider, self.model, self.settings.llm_temperature, r.task, r.system, r.user]
        )
        return hashlib.sha256(raw.encode()).hexdigest()

    def complete_json(self, request: LLMRequest) -> LLMResult:
        key = self._key(request)
        path = self.dir / key[:2] / f"{key}.json"
        if path.is_file():
            d = json.loads(path.read_text(encoding="utf-8"))
            self.hits += 1
            self.effective_ms += d["ms"]
            if "error" in d:
                raise LLMError(d["error"])
            return LLMResult(d["data"], d["raw"], d["input_tokens"], d["output_tokens"])
        self.misses += 1
        t = time.perf_counter()
        entry: dict
        try:
            res = self.inner.complete_json(request)
            entry = {
                "data": res.data,
                "raw": res.raw,
                "input_tokens": res.input_tokens,
                "output_tokens": res.output_tokens,
            }
        except LLMError as exc:
            if "request failed" in str(exc):  # server not reachable: do not cache
                raise
            entry = {"error": str(exc)}  # the model answered, but not with valid JSON
        ms = (time.perf_counter() - t) * 1000
        self.actual_ms += ms
        self.effective_ms += ms
        entry["ms"] = ms
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(entry, ensure_ascii=False), encoding="utf-8")
        if "error" in entry:
            raise LLMError(entry["error"])
        return res


def find_tesseract() -> str | None:
    if os.environ.get("TESSERACT_CMD"):
        return os.environ["TESSERACT_CMD"]
    if shutil.which("tesseract"):
        return shutil.which("tesseract")
    if WINDOWS_TESSERACT.is_file():
        return str(WINDOWS_TESSERACT)
    return None


def check_ollama(url: str, model: str) -> None:
    import httpx

    try:
        tags = httpx.get(f"{url}/api/tags", timeout=10).json()
    except httpx.HTTPError as exc:
        sys.exit(f"Ollama is not reachable at {url} ({exc}). Start Ollama and try again.")
    names = {m["name"] for m in tags.get("models", [])}
    if model not in names and f"{model}:latest" not in names:
        sys.exit(f"Model {model} is not installed. Run:  ollama pull {model}")


def content_type(name: str) -> str:
    return "application/pdf" if name.endswith(".pdf") else "image/png"


def evaluate_retrieval(kb: KnowledgeBase, queries: list[dict], k: int) -> dict:
    ranked = [(q, [p for _, p in kb.search(q["q"], max(k, 5))]) for q in queries]
    result = metrics.retrieval_metrics(ranked, k)
    result["misses"] = [
        {"q": q["q"], "expected": q["source_id"], "got": hits[0]["source_id"] if hits else None}
        for q, hits in ranked
        if not hits or hits[0]["source_id"] != q["source_id"]
    ]
    return result


def run_config(cid, cfg, args, labels, queries, embedder, out: Path, skip_ocr: bool) -> dict:
    tmp = Path(tempfile.mkdtemp(prefix=f"docverify-eval-{cid}-"))
    settings = Settings(
        llm_provider=args.provider,
        llm_model=args.model,
        ollama_url=args.ollama_url,
        llm_temperature=0.0,
        llm_timeout_seconds=args.timeout,
        embedding_provider=args.embedding,
        embedding_cache_dir=str(HERE / ".cache" / "models"),
        qdrant_url=":memory:",
        qdrant_collection=f"eval_{cid}",
        kb_storage_dir=str(tmp / "kb"),
        prompt_version=cfg["prompt_version"],
        chunk_size=cfg["chunk_size"],
        chunk_overlap=cfg["chunk_overlap"],
        top_k=cfg["top_k"],
        cost_per_1k_input_tokens=args.price_in / 1000,
        cost_per_1k_output_tokens=args.price_out / 1000,
    )
    kb = KnowledgeBase(settings, embedder)
    kb.ensure_indexed()
    chunks = sum(kb.store.sources().values())
    retrieval = evaluate_retrieval(kb, queries, cfg["top_k"])

    llm = get_llm(settings)
    if args.provider != "mock" and not args.no_cache:
        llm = CachingLLM(llm, HERE / ".cache" / "llm")
    today = date.fromisoformat(labels["eval_date"])
    rows = []
    docs = labels["documents"][: args.limit] if args.limit else labels["documents"]
    for i, doc in enumerate(docs, 1):
        if skip_ocr and "ocr" in doc["tags"]:
            print(f"[{cid}] {i}/{len(docs)} {doc['file']}: skipped (Tesseract not installed)")
            continue
        data = (DATASET / "docs" / doc["file"]).read_bytes()
        before = (getattr(llm, "actual_ms", 0.0), getattr(llm, "effective_ms", 0.0))
        t = time.perf_counter()
        result = Pipeline(llm, kb, settings).run(
            data,
            content_type(doc["file"]),
            doc["declared_type"],
            {"applicant_name": doc["applicant_name"]},
            today,
        )
        wall = (time.perf_counter() - t) * 1000
        after = (getattr(llm, "actual_ms", 0.0), getattr(llm, "effective_ms", 0.0))
        ms = wall - (after[0] - before[0]) + (after[1] - before[1])
        exp = doc["expected"]
        predicted_fields = {k: v["value"] for k, v in result["fields"].items()}
        allowed = json.dumps(
            [result["checks"], result["warnings"], result["confidence"], result["threshold"]],
            ensure_ascii=False,
        )
        row = {
            "file": doc["file"],
            "tags": doc["tags"],
            "expected_type": exp["doc_type"],
            "predicted_type": result["predicted_type"],
            "expected_decision": exp["decision"],
            "decision": result["decision"],
            "confidence": result["confidence"],
            "expected_fields": exp["fields"],
            "predicted_fields": {k: predicted_fields.get(k) for k in exp["fields"]},
            "report_numbers": metrics.unsupported_numbers(result["summary"], allowed),
            "summary": result["summary"],
            "checks": [
                {k: c[k] for k in ("name", "status", "origin", "sources")} for c in result["checks"]
            ],
            "suspicious_signs": result["suspicious_signs"],
            "warnings": result["warnings"],
            "tokens": result["meta"]["tokens"],
            "cost_usd": result["meta"]["cost_usd"],
            "guardrails": result["meta"]["guardrails"],
            "ms": round(ms),
        }
        rows.append(row)
        mark = "OK " if row["decision"] == row["expected_decision"] else "XX "
        print(
            f"[{cid}] {i}/{len(docs)} {mark}{doc['file']}: {row['decision']} "
            f"(expected {row['expected_decision']}), {ms / 1000:.1f} s",
            flush=True,
        )
    with (out / f"{cid}.jsonl").open("w", encoding="utf-8") as f:
        for r in rows:
            f.write(json.dumps(r, ensure_ascii=False) + "\n")
    shutil.rmtree(tmp, ignore_errors=True)
    return summarise(cid, cfg, settings, rows, retrieval, chunks)


def summarise(cid, cfg, settings, rows, retrieval, chunks) -> dict:
    tokens_in = [r["tokens"]["input"] for r in rows]
    tokens_out = [r["tokens"]["output"] for r in rows]
    n = len(rows) or 1
    return {
        "config": cid,
        "name": cfg["name"],
        "settings": {
            "provider": settings.llm_provider,
            "model": settings.llm_model if settings.llm_provider != "mock" else "mock",
            "embedding": settings.embedding_provider,
            **{k: cfg[k] for k in ("prompt_version", "chunk_size", "chunk_overlap", "top_k")},
            "chunks": chunks,
        },
        "documents": len(rows),
        "classification_accuracy": metrics.accuracy(
            [(r["expected_type"], r["predicted_type"]) for r in rows]
        ),
        "extraction": metrics.extraction_accuracy(
            [{"expected": r["expected_fields"], "predicted": r["predicted_fields"]} for r in rows]
        ),
        "decision": metrics.classification_report(
            [(r["expected_decision"], r["decision"]) for r in rows]
        ),
        "retrieval": retrieval,
        "hallucination": metrics.hallucination(
            [r["guardrails"] for r in rows], [tuple(r["report_numbers"]) for r in rows]
        ),
        "time": metrics.timing([r["ms"] for r in rows]),
        "tokens_per_doc": {
            "input": round(sum(tokens_in) / n),
            "output": round(sum(tokens_out) / n),
        },
        "cost_per_doc_usd": round(sum(r["cost_usd"] for r in rows) / n, 6),
        "errors": [
            {"file": r["file"], "expected": r["expected_decision"], "got": r["decision"]}
            for r in rows
            if r["decision"] != r["expected_decision"]
        ],
    }


def pct(v) -> str:
    return "–" if v is None else f"{100 * v:.1f} %"


def markdown(summaries: list[dict], meta: dict) -> str:
    k = lambda s: s["retrieval"]["k"]  # noqa: E731
    lines = [
        "# Evaluation results",
        "",
        f"Run: {meta['run']} · model: {meta['model']} · embeddings: {meta['embedding']} · "
        f"documents: {summaries[0]['documents'] if summaries else 0} · check date: {meta['eval_date']}",
        "",
        "| Metric | " + " | ".join(f"{s['config']}: {s['name']}" for s in summaries) + " |",
        "|---|" + "---|" * len(summaries),
    ]

    def row(label, fn):
        lines.append(f"| {label} | " + " | ".join(fn(s) for s in summaries) + " |")

    row("Classification accuracy", lambda s: pct(s["classification_accuracy"]))
    row("Extraction accuracy (fields)", lambda s: pct(s["extraction"]["accuracy"]))
    row("Decision accuracy", lambda s: pct(s["decision"]["accuracy"]))
    row("Decision macro precision", lambda s: f"{s['decision']['macro_precision']:.3f}")
    row("Decision macro recall", lambda s: f"{s['decision']['macro_recall']:.3f}")
    row("Decision macro F1", lambda s: f"{s['decision']['macro_f1']:.3f}")
    for c in metrics.DECISIONS:
        row(f"F1 {c}", lambda s, c=c: f"{s['decision']['per_class'][c]['f1']:.3f}")
    row("False 'verified' (critical)", lambda s: str(s["decision"]["false_verified"]))
    row("Retrieval Hit@1", lambda s: pct(s["retrieval"]["hit_at_1"]))
    row("Retrieval Hit@k", lambda s: f"{pct(s['retrieval'][f'hit_at_{k(s)}'])} (k={k(s)})")
    row("Retrieval section Hit@k", lambda s: pct(s["retrieval"][f"section_hit_at_{k(s)}"]))
    row("Retrieval MRR", lambda s: f"{s['retrieval']['mrr']:.3f}")
    row("Hallucination rate (caught)", lambda s: pct(s["hallucination"]["rate"]))
    row("Invalid JSON answers", lambda s: str(s["hallucination"]["invalid_answers"]))
    row("Time per document (mean)", lambda s: f"{s['time'].get('mean_s', 0)} s")
    row("Time per document (p95)", lambda s: f"{s['time'].get('p95_s', 0)} s")
    row(
        "Tokens per document (in/out)",
        lambda s: f"{s['tokens_per_doc']['input']} / {s['tokens_per_doc']['output']}",
    )
    row("Cost per document", lambda s: f"${s['cost_per_doc_usd']:.4f}")
    lines += ["", "## Wrong decisions", ""]
    for s in summaries:
        errs = ", ".join(f"{e['file']} ({e['expected']} → {e['got']})" for e in s["errors"])
        lines.append(f"- **{s['config']}**: {errs or 'none'}")
    lines += ["", "## Confusion matrices (rows = expected, columns = predicted)", ""]
    for s in summaries:
        m = s["decision"]["confusion_matrix"]
        lines += [
            f"**{s['config']}**",
            "",
            "| expected \\ predicted | " + " | ".join(metrics.DECISIONS) + " |",
            "|---|---|---|---|",
        ]
        lines += [
            f"| {e} | " + " | ".join(str(m[e][p]) for p in metrics.DECISIONS) + " |" for e in m
        ]
        lines.append("")
    return "\n".join(lines) + "\n"


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawTextHelpFormatter)
    ap.add_argument("--provider", default="mock", help="mock, ollama, langflow, anthropic, openai")
    ap.add_argument("--model", default="llama3.2:3b")
    ap.add_argument("--ollama-url", default="http://localhost:11434")
    ap.add_argument("--embedding", default=None, help="fastembed or hash (default: hash for mock)")
    ap.add_argument("--configs", default="A,B,C")
    ap.add_argument("--limit", type=int, default=0, help="only the first N documents")
    ap.add_argument("--out", default=None, help="output folder (default evaluation/results/<run>)")
    ap.add_argument("--no-cache", action="store_true")
    ap.add_argument("--timeout", type=float, default=600, help="seconds per LLM call")
    ap.add_argument("--price-in", type=float, default=0.0, help="USD per 1M input tokens")
    ap.add_argument("--price-out", type=float, default=0.0, help="USD per 1M output tokens")
    args = ap.parse_args(argv)
    args.embedding = args.embedding or ("hash" if args.provider == "mock" else "fastembed")

    tess = find_tesseract()
    if tess:
        os.environ["TESSERACT_CMD"] = tess
    os.environ.setdefault("OCR_LANGUAGES", "eng")
    get_settings.cache_clear()
    if args.provider == "ollama":
        check_ollama(args.ollama_url, args.model)

    labels = json.loads((DATASET / "labels.json").read_text(encoding="utf-8"))
    queries = json.loads((DATASET / "retrieval_queries.json").read_text(encoding="utf-8"))[
        "queries"
    ]
    configs = json.loads((HERE / "configs.json").read_text(encoding="utf-8"))["configs"]
    run = args.provider if args.provider == "mock" else f"{args.provider}-{args.model}"
    out = Path(args.out) if args.out else HERE / "results" / run.replace(":", "-")
    out.mkdir(parents=True, exist_ok=True)

    embedder = make_embedder(
        Settings(
            embedding_provider=args.embedding,
            embedding_cache_dir=str(HERE / ".cache" / "models"),
        )
    )
    if not tess:
        print("Tesseract OCR not found: the scanned documents are skipped.")
    summaries = []
    for cid in [c.strip() for c in args.configs.split(",") if c.strip()]:
        print(f"\n=== Configuration {cid}: {configs[cid]['name']} ===")
        summaries.append(
            run_config(cid, configs[cid], args, labels, queries, embedder, out, not tess)
        )
    meta = {
        "run": run,
        "model": summaries[0]["settings"]["model"] if summaries else args.model,
        "embedding": args.embedding,
        "eval_date": labels["eval_date"],
        "ocr": bool(tess),
    }
    (out / "summary.json").write_text(
        json.dumps({"meta": meta, "configs": summaries}, indent=2, ensure_ascii=False) + "\n",
        encoding="utf-8",
    )
    (out / "summary.md").write_text(markdown(summaries, meta), encoding="utf-8")
    print(f"\nResults written to {out}")
    print(markdown(summaries, meta))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
