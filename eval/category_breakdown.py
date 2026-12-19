#!/usr/bin/env python3
"""Per-category breakdown of recall@k, MRR and nDCG for BM25, dense, hybrid and Bedrock retrieval.

Location: eval/category_breakdown.py

Grades the same corpus and the same query file as eval/retrieval_eval.py, but
prints one row per query ``category`` (the tag added to eval/queries.json on
2026-12-10) as well as an overall row. Every retriever runs in-process, so no
database or AWS is needed unless ``bedrock`` is selected:

    bm25    eval/lexical_search.BM25Retriever
    dense   local all-MiniLM-L6-v2 exact cosine search (src/embeddings.Embeddings)
    hybrid  dense + BM25 fused with RRF (eval/lexical_search.make_hybrid_retriever)
    bedrock Amazon Bedrock Knowledge Base (needs AWS creds + BEDROCK_KB_ID)

The dense retriever here is an in-process exact scan, not the FastAPI/pgvector
service that ``retrieval_eval.py --backend dense`` calls. Its numbers are a
close proxy for that service, not the same measurement.

Usage:
    python eval/category_breakdown.py                          # bm25 + dense + hybrid, with distractors
    python eval/category_breakdown.py --retriever bm25 --no-distractors
    python eval/category_breakdown.py --retriever bm25 dense   # two of the three local retrievers
    python eval/category_breakdown.py --retriever bedrock --bedrock-kb-id ABC123
    python eval/category_breakdown.py --retriever all bedrock  # 3 local + bedrock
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

import retrieval_eval as R  # noqa: E402
from lexical_search import (  # noqa: E402
    BedrockKBRetriever,
    BM25Retriever,
    make_bedrock_fn,
    make_bm25_fn,
    make_hybrid_retriever,
)

# All retriever names the CLI accepts.
RETRIEVERS = ("bm25", "dense", "hybrid", "bedrock")
# What ``--retriever all`` expands to. Bedrock is deliberately excluded so
# ``--retriever all`` works without AWS creds; pass ``bedrock`` explicitly to
# add that column.
DEFAULT_RETRIEVERS = ("bm25", "dense", "hybrid")

DEFAULT_DENSE_MODEL = "all-MiniLM-L6-v2"
DEFAULT_BEDROCK_MAP = REPO_ROOT / "reports" / "s3_uri_map.json"
UNTAGGED = "untagged"

RetrieveFn = Callable[[str, int], list[str]]


# ---------------------------------------------------------------------------
# Corpus + retrievers
# ---------------------------------------------------------------------------

def load_corpus(with_distractors: bool) -> list[dict]:
    return R._load_corpus(with_distractors)


def make_local_dense(
    docs: Sequence[dict], model_name: str = DEFAULT_DENSE_MODEL
) -> RetrieveFn:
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


def _require(name: str, fn: RetrieveFn | None) -> RetrieveFn:
    if fn is None:
        raise RuntimeError(
            f"Internal error: {name} was requested but not built. "
            "Check build_retrievers() dependency wiring."
        )
    return fn


def build_retrievers(
    names: Sequence[str],
    with_distractors: bool,
    dense_model: str = DEFAULT_DENSE_MODEL,
    bedrock_kb_id: str | None = None,
    bedrock_map: Path = DEFAULT_BEDROCK_MAP,
) -> tuple[dict[str, RetrieveFn], int]:
    """Build the requested retrievers.

    Returns ``(retriever_map, corpus_size)``. The corpus is loaded **once** if
    any retriever needs it (``bm25`` / ``dense`` / ``hybrid``). A bedrock-only
    run skips corpus load entirely and returns ``corpus_size = 0``.
    """
    needs_local = any(n in names for n in ("bm25", "dense", "hybrid"))
    docs = load_corpus(with_distractors) if needs_local else []
    corpus_size = len(docs)

    bm25_fn: RetrieveFn | None = None
    dense_fn: RetrieveFn | None = None

    if "bm25" in names or "hybrid" in names:
        bm25_fn = make_bm25_fn(BM25Retriever(docs))
    if "dense" in names or "hybrid" in names:
        dense_fn = make_local_dense(docs, dense_model)

    built: dict[str, RetrieveFn] = {}
    for name in names:
        if name == "bm25":
            built[name] = _require("bm25_fn", bm25_fn)
        elif name == "dense":
            built[name] = _require("dense_fn", dense_fn)
        elif name == "hybrid":
            built[name] = make_hybrid_retriever(
                _require("dense_fn", dense_fn),
                _require("bm25_fn", bm25_fn),
            )
        elif name == "bedrock":
            bedrock = BedrockKBRetriever.from_mapping_file(
                bedrock_map, knowledge_base_id=bedrock_kb_id
            )
            built[name] = make_bedrock_fn(bedrock)
        else:
            raise ValueError(f"unknown retriever {name!r}")

    return built, corpus_size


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
    """Rows of ``(label, n_queries, metrics)``; the first row is ``overall``."""
    max_k = max(k, 10)
    overall = R.evaluate_retriever(eval_set, retrieve_fn, max_k=max_k)
    rows: list[tuple[str, int, dict[str, float]]] = [("overall", len(eval_set), overall)]
    for category, items in group_by_category(eval_set).items():
        rows.append(
            (category, len(items), R.evaluate_retriever(items, retrieve_fn, max_k=max_k))
        )
    return rows


def format_table(
    name: str, rows: Sequence[tuple[str, int, dict[str, float]]], k: int
) -> str:
    cols = metric_names(k)
    header = f"{'category':<18}{'n':>4}" + "".join(f"{c:>12}" for c in cols)
    lines = [f"== {name} ==", header, "-" * len(header)]
    for label, n, metrics in rows:
        lines.append(f"{label:<18}{n:>4}" + "".join(f"{metrics[c]:>12.3f}" for c in cols))
    return "\n".join(lines)


# ---------------------------------------------------------------------------
# CLI
# ---------------------------------------------------------------------------

def _resolve_retriever_names(selection: Sequence[str]) -> list[str]:
    """Expand ``all`` and dedupe, preserving first-seen order."""
    expanded: list[str] = []
    for name in selection:
        if name == "all":
            expanded.extend(DEFAULT_RETRIEVERS)
        else:
            expanded.append(name)
    return list(dict.fromkeys(expanded))


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Per-category recall/MRR/nDCG breakdown."
    )
    parser.add_argument(
        "--retriever",
        nargs="+",
        choices=(*RETRIEVERS, "all"),
        default=["all"],
        help=(
            "Retriever(s) to grade. 'all' expands to "
            f"{'+'.join(DEFAULT_RETRIEVERS)} (bedrock is opt-in). "
            "Pass multiple names to grade several, e.g. --retriever bm25 dense."
        ),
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
    parser.add_argument(
        "--bedrock-kb-id", default=None,
        help="Bedrock Knowledge Base ID (defaults to BEDROCK_KB_ID env var).",
    )
    parser.add_argument(
        "--bedrock-map", type=Path, default=DEFAULT_BEDROCK_MAP,
        help="Path to S3 URI -> doc_id JSON map for Bedrock KB.",
    )
    parser.add_argument(
        "--json-out", type=Path, default=None,
        help="Also write the tables as JSON.",
    )
    args = parser.parse_args(argv)

    if args.k < 1:
        parser.error("--k must be at least 1")

    names = _resolve_retriever_names(args.retriever)
    eval_set = json.loads(args.eval_set.read_text(encoding="utf-8"))

    original_ks = R.RECALL_KS
    R.RECALL_KS = tuple(sorted({args.k, 5, 10}))
    try:
        retrievers, corpus_size = build_retrievers(
            names,
            args.distractors,
            dense_model=args.dense_model,
            bedrock_kb_id=args.bedrock_kb_id,
            bedrock_map=args.bedrock_map,
        )

        if corpus_size:
            corpus_msg = (
                f"Corpus: {corpus_size} docs "
                f"({'with' if args.distractors else 'no'} distractors)"
            )
        else:
            corpus_msg = "Corpus: not loaded (bedrock-only run)"
        print(f"{corpus_msg}; queries: {len(eval_set)}; retrievers run in-process")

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
        R.RECALL_KS = original_ks

    if args.json_out is not None:
        args.json_out.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
        print(f"\nWrote {args.json_out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())