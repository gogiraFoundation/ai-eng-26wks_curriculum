#!/usr/bin/env python3
"""Sweep BM25 weight in weighted RRF; print MRR for the problem categories.

Weighted RRF:
    score(d) = w_bm25 * 1/(k + rank_bm25) + 1.0 * 1/(k + rank_dense)

Reconciling with the report: category_breakdown.py runs hybrid with
make_hybrid_retriever(candidate_pool=20, rrf_k=60), while this script defaults
to depth=50. A sanity check at w=1.0 is printed so the discrepancy is visible.

Usage:
    python eval/weighted_rrf.py
    python eval/weighted_rrf.py --depth 20                # match make_hybrid_retriever
    python eval/weighted_rrf.py --weights 1.0 1.5 2.0 2.5 3.0
    python eval/weighted_rrf.py --json-out reports/weighted_rrf.json
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Sequence

sys.path.insert(0, str(Path(__file__).resolve().parent))
import category_breakdown as cb  # noqa: E402

DEFAULT_SHOW = (
    "overall",
    "exact_id",
    "near_duplicate",
    "multi_hop",
    "cross_lingual",
    "paraphrase",
    "negation",
)
DEFAULT_WEIGHTS = (1.0, 1.5, 2.0, 3.0)
DEFAULT_DEPTH = 50
DEFAULT_RRF_K = 60


def make_weighted_rrf_retriever(
    bm25_fn: cb.RetrieveFn,
    dense_fn: cb.RetrieveFn,
    w_bm25: float,
    k_rrf: int = DEFAULT_RRF_K,
    depth: int = DEFAULT_DEPTH,
) -> cb.RetrieveFn:
    if w_bm25 <= 0:
        raise ValueError(f"w_bm25 must be positive, got {w_bm25}")
    if k_rrf < 0:
        raise ValueError(f"k_rrf must be non-negative, got {k_rrf}")

    def retrieve(query: str, top_k: int) -> list[str]:
        if top_k <= 0 or not query.strip():
            return []
        scores: dict[str, float] = {}
        for w, fn in ((w_bm25, bm25_fn), (1.0, dense_fn)):
            for rank, doc_id in enumerate(fn(query, depth), start=1):
                scores[doc_id] = scores.get(doc_id, 0.0) + w / (k_rrf + rank)
        ordered = sorted(scores.items(), key=lambda kv: (-kv[1], kv[0]))
        return [doc_id for doc_id, _ in ordered[:top_k]]

    return retrieve


def _mrr_by_category(
    eval_set: Sequence[dict], retrieve_fn: cb.RetrieveFn
) -> dict[str, float]:
    return {
        label: metrics["MRR"]
        for label, _n, metrics in cb.breakdown(eval_set, retrieve_fn, k=5)
    }


def _format_row(
    weight: float, metrics: dict[str, float], columns: Sequence[str]
) -> str:
    cells = []
    for col in columns:
        if col in metrics:
            cells.append(f"{metrics[col]:>15.3f}")
        else:
            cells.append(f"{'--':>15}")
    return f"{weight:<12}" + "".join(cells)


def _check_against_hybrid(
    eval_set: Sequence[dict],
    base: dict[str, cb.RetrieveFn],
    w1_metrics: dict[str, float],
) -> None:
    hybrid_fn = cb.make_hybrid_retriever(base["dense"], base["bm25"])
    hybrid_mrr = _mrr_by_category(eval_set, hybrid_fn)["overall"]
    w1_mrr = w1_metrics["overall"]
    delta = w1_mrr - hybrid_mrr
    status = "OK" if abs(delta) < 0.005 else "MISMATCH"
    print(
        f"\nSanity check (w=1.0 vs make_hybrid_retriever): "
        f"{w1_mrr:.3f} vs {hybrid_mrr:.3f} "
        f"(delta {delta:+.3f}) [{status}]"
    )
    if status == "MISMATCH":
        print(
            "  Likely cause: depth != candidate_pool=20. "
            "Retry with --depth 20 for a like-for-like comparison."
        )


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Sweep BM25 weight in weighted RRF."
    )
    parser.add_argument(
        "--weights", type=float, nargs="+", default=list(DEFAULT_WEIGHTS),
        help=f"BM25 weights to try (default: {DEFAULT_WEIGHTS}).",
    )
    parser.add_argument(
        "--depth", type=int, default=DEFAULT_DEPTH,
        help=(
            f"Per-leg candidate depth (default: {DEFAULT_DEPTH}). "
            "Set to 20 to match make_hybrid_retriever's candidate_pool."
        ),
    )
    parser.add_argument(
        "--k-rrf", type=int, default=DEFAULT_RRF_K,
        help=f"RRF damping constant (default: {DEFAULT_RRF_K}).",
    )
    parser.add_argument(
        "--show", nargs="+", default=list(DEFAULT_SHOW),
        help="Categories to print (default: the ones that actually fail).",
    )
    parser.add_argument(
        "--eval-set", type=Path, default=cb.EVAL_DIR / "queries.json",
    )
    parser.add_argument(
        "--no-distractors", dest="distractors", action="store_false", default=True,
        help="Grade on CORE_DOCS only.",
    )
    parser.add_argument(
        "--json-out", type=Path, default=None,
        help="Write the sweep grid as JSON.",
    )
    args = parser.parse_args(argv)

    if args.depth < 1:
        parser.error("--depth must be at least 1")
    if args.k_rrf < 0:
        parser.error("--k-rrf must be non-negative")
    if any(w <= 0 for w in args.weights):
        parser.error("all --weights must be positive")

    eval_set = json.loads(args.eval_set.read_text(encoding="utf-8"))

    # build_retrievers returns (retriever_map, corpus_size).
    base, _corpus_size = cb.build_retrievers(
        ["bm25", "dense"], with_distractors=args.distractors
    )

    original_ks = cb.R.RECALL_KS
    cb.R.RECALL_KS = (5, 10)
    try:
        print(
            f"{'bm25 weight':<12}" + "".join(f"{c:>15}" for c in args.show)
        )
        grid: dict[float, dict[str, float]] = {}
        for w in args.weights:
            retrieve_fn = make_weighted_rrf_retriever(
                base["bm25"], base["dense"],
                w_bm25=w, k_rrf=args.k_rrf, depth=args.depth,
            )
            metrics = _mrr_by_category(eval_set, retrieve_fn)
            grid[w] = metrics
            print(_format_row(w, metrics, args.show))
    finally:
        cb.R.RECALL_KS = original_ks

    if 1.0 in grid:
        _check_against_hybrid(eval_set, base, grid[1.0])

    if args.json_out is not None:
        out = {
            "config": {
                "depth": args.depth,
                "k_rrf": args.k_rrf,
                "distractors": args.distractors,
                "weights": list(args.weights),
            },
            "grid": {
                str(w): {k: round(v, 4) for k, v in metrics.items()}
                for w, metrics in grid.items()
            },
        }
        args.json_out.write_text(
            json.dumps(out, indent=2) + "\n", encoding="utf-8"
        )
        print(f"\nWrote {args.json_out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())