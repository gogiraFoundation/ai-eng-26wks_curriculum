#!/usr/bin/env python3
"""Per-category breakdown of recall@k, MRR and nDCG for BM25, dense and hybrid retrieval.

Location: eval/category_breakdown.py

Grades the same corpus and the same query file as eval/retrieval_eval.py, but
prints one row per query ``category`` (the tag added to eval/queries.json on
2026-12-10) as well as an overall row. Every retriever runs in-process, so no
API, database or AWS is needed:

    bm25    eval/lexical_search.BM25Retriever
    dense   local all-MiniLM-L6-v2 exact cosine search (src/embeddings.Embeddings)
    hybrid  dense + BM25 fused with RRF (eval/lexical_search.make_hybrid_retriever)

The dense retriever here is an in-process exact scan, not the FastAPI/pgvector
service that ``retrieval_eval.py --backend dense`` calls. Its numbers are a
close proxy for that service, not the same measurement.

Usage:
    python eval/category_breakdown.py                          # all retrievers, with distractors
    python eval/category_breakdown.py --retriever bm25 --no-distractors
    python eval/category_breakdown.py --k 20 --json-out reports/breakdown.json
"""

from __future__ import annotations

import argparse
import collections
import json
import sys
from pathlib import Path
from typing import Callable, Sequence

EVAL_DIR = Path(__file__).resolve().parent
REPO_ROOT = EVAL_DIR.parent
for _p in (str(REPO_ROOT), str(REPO_ROOT / "src"), str(EVAL_DIR)):
    if _p not in sys.path:
        sys.path.insert(0, _p)

import retrieval_eval as R  # noqa: E402  (eval/retrieval_eval.py)
from lexical_search import BM25Retriever, make_bm25_fn, make_hybrid_retriever  # noqa: E402

RETRIEVERS = ("bm25", "dense", "hybrid")
DEFAULT_DENSE_MODEL = "all-MiniLM-L6-v2"
UNTAGGED = "untagged"

RetrieveFn = Callable[[str, int], list[str]]


# ---------------------------------------------------------------------------
# Retrievers (in-process)
# ---------------------------------------------------------------------------

def load_corpus(with_distractors: bool) -> list[dict]:
    return R._load_corpus(with_distractors)


def make_local_dense(docs: Sequence[dict], model_name: str = DEFAULT_DENSE_MODEL) -> RetrieveFn:
    """Exact cosine-similarity retriever over ``docs`` using a local embedding model."""
    import numpy as np

    from embeddings.embeddings import Embeddings

    embedder = Embeddings(model_name)
    doc_ids = [str(d.get("doc_id", d.get("id"))) for d in docs]
    matrix = np.asarray(embedder.embed_documents([str(d["content"]) for d in docs]))

    def retrieve(query: str, top_k: int) -> list[str]:
        scores = matrix @ np.asarray(embedder.embed_query(query))
        order = np.argsort(-scores)[:top_k]
        return [doc_ids[i] for i in order]

    return retrieve


def build_retrievers(
    names: Sequence[str], with_distractors: bool, dense_model: str = DEFAULT_DENSE_MODEL
) -> dict[str, RetrieveFn]:
    docs = load_corpus(with_distractors)
    built: dict[str, RetrieveFn] = {}
    bm25_fn: RetrieveFn | None = None
    dense_fn: RetrieveFn | None = None
    if "bm25" in names or "hybrid" in names:
        bm25_fn = make_bm25_fn(BM25Retriever(docs))
    if "dense" in names or "hybrid" in names:
        dense_fn = make_local_dense(docs, dense_model)
    for name in names:
        if name == "bm25":
            built[name] = bm25_fn  # type: ignore[assignment]
        elif name == "dense":
            built[name] = dense_fn  # type: ignore[assignment]
        elif name == "hybrid":
            built[name] = make_hybrid_retriever(dense_fn, bm25_fn)  # type: ignore[arg-type]
        else:
            raise ValueError(f"unknown retriever {name!r}")
    return built


# ---------------------------------------------------------------------------
# Breakdown
# ---------------------------------------------------------------------------

def metric_names(k: int) -> list[str]:
    return [f"recall@{x}" for x in sorted({k, 5, 10})] + ["MRR", "nDCG@10"]


def group_by_category(eval_set: Sequence[dict]) -> dict[str, list[dict]]:
    groups: dict[str, list[dict]] = collections.defaultdict(list)
    for item in eval_set:
        groups[str(item.get("category") or UNTAGGED)].append(item)
    return dict(sorted(groups.items()))


def breakdown(
    eval_set: Sequence[dict], retrieve_fn: RetrieveFn, k: int = 5
) -> list[tuple[str, int, dict[str, float]]]:
    """Rows of (label, n_queries, metrics); the first row is ``overall``."""
    rows = [("overall", len(eval_set), R.evaluate_retriever(eval_set, retrieve_fn, max_k=max(k, 10)))]
    for category, items in group_by_category(eval_set).items():
        rows.append((category, len(items), R.evaluate_retriever(items, retrieve_fn, max_k=max(k, 10))))
    return rows


def format_table(name: str, rows: Sequence[tuple[str, int, dict[str, float]]], k: int) -> str:
    cols = metric_names(k)
    header = f"{'category':<18}{'n':>4}" + "".join(f"{c:>12}" for c in cols)
    lines = [f"== {name} ==", header, "-" * len(header)]
    for label, n, metrics in rows:
        lines.append(f"{label:<18}{n:>4}" + "".join(f"{metrics[c]:>12.3f}" for c in cols))
    return "\n".join(lines)


# ---------------------------------------------------------------------------
# CLI
# ---------------------------------------------------------------------------

def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Per-category recall/MRR/nDCG breakdown.")
    parser.add_argument(
        "--retriever", choices=(*RETRIEVERS, "all"), default="all",
        help="Which retriever to grade (default: all).",
    )
    parser.add_argument(
        "--k", type=int, default=5,
        help="Recall cutoff (recall@k). recall@10 and nDCG@10 are always shown too (default: 5).",
    )
    distract = parser.add_mutually_exclusive_group()
    distract.add_argument(
        "--distractors", dest="distractors", action="store_true", default=True,
        help="Include the 280 generated distractors (default).",
    )
    distract.add_argument(
        "--no-distractors", dest="distractors", action="store_false",
        help="Grade on CORE_DOCS only.",
    )
    parser.add_argument("--eval-set", type=Path, default=EVAL_DIR / "queries.json")
    parser.add_argument("--dense-model", default=DEFAULT_DENSE_MODEL)
    parser.add_argument("--json-out", type=Path, default=None, help="Also write the tables as JSON.")
    args = parser.parse_args(argv)

    if args.k < 1:
        parser.error("--k must be at least 1")

    original = (R.RECALL_KS, R.NDCG_K)
    R.RECALL_KS = tuple(sorted({args.k, 5, 10}))
    try:
        eval_set = json.loads(args.eval_set.read_text(encoding="utf-8"))
        names = list(RETRIEVERS) if args.retriever == "all" else [args.retriever]
        corpus_size = len(load_corpus(args.distractors))
        retrievers = build_retrievers(names, args.distractors, args.dense_model)

        print(
            f"Corpus: {corpus_size} docs ({'with' if args.distractors else 'no'} distractors); "
            f"queries: {len(eval_set)}; retrievers run in-process"
        )
        report: dict[str, list[dict]] = {}
        for name, fn in retrievers.items():
            rows = breakdown(eval_set, fn, args.k)
            print()
            print(format_table(name, rows, args.k))
            report[name] = [
                {"category": label, "n": n, **{m: round(v, 4) for m, v in metrics.items()}}
                for label, n, metrics in rows
            ]
    finally:
        R.RECALL_KS = original

    if args.json_out is not None:
        args.json_out.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
        print(f"\nWrote {args.json_out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
