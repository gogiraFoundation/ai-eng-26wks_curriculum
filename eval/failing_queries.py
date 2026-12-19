#!/usr/bin/env python3
"""List queries where the gold doc is not ranked #1, per retriever.

A companion to ``category_breakdown.py``: instead of aggregates, print the
specific failing queries so they can be copied into the report's failure
analysis section.

Usage:
    python eval/failing_queries.py                          # bm25 + dense + hybrid
    python eval/failing_queries.py --category exact_id version_conflict
    python eval/failing_queries.py --retriever all bedrock  # include Bedrock column
    python eval/failing_queries.py --top-k 20 --json-out reports/failures.json
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any, Sequence

sys.path.insert(0, str(Path(__file__).resolve().parent))
import category_breakdown as cb  # noqa: E402

# The categories where the day-48 analysis already found failure modes. Override
# with --category to widen the view (e.g. include ``paraphrase`` or ``negation``).
DEFAULT_CATEGORIES = (
    "exact_id",
    "version_conflict",
    "near_duplicate",
    "multi_hop",
    "cross_lingual",
)


# ---------------------------------------------------------------------------
# Core
# ---------------------------------------------------------------------------

def gold_ids(item: dict[str, Any]) -> set[str]:
    """Return the gold doc-id set for an eval-set item.

    Handles both list-shaped ``relevant_ids`` (multi-hop, multi-gold) and the
    single-string shorthand. A missing field yields an empty set rather than
    crashing, so a data problem shows up as a failure to review.
    """
    v = item.get("relevant_ids")
    if v is None:
        return set()
    if isinstance(v, (list, tuple, set)):
        return {str(x) for x in v if x is not None}
    return {str(v)}


def first_gold_rank(top: Sequence[str], gold: set[str]) -> int | None:
    """1-indexed rank of the first gold hit in ``top``; ``None`` if absent."""
    for i, doc_id in enumerate(top, start=1):
        if doc_id in gold:
            return i
    return None


def collect_failures(
    eval_set: Sequence[dict],
    retrieve_fn: cb.RetrieveFn,
    categories: set[str],
    top_k: int,
) -> list[dict[str, Any]]:
    """Return one record per failing query (gold not ranked #1)."""
    failures: list[dict[str, Any]] = []
    for idx, item in enumerate(eval_set):
        cat = str(item.get("category") or cb.UNTAGGED)
        if categories and cat not in categories:
            continue
        gold = gold_ids(item)
        top = [str(d) for d in retrieve_fn(item["query"], top_k)]
        rank = first_gold_rank(top, gold)
        if rank == 1:
            continue
        failures.append(
            {
                "eval_index": idx,
                "category": cat,
                "query": str(item["query"]),
                "gold": sorted(gold),
                "top": top,
                "top1": top[0] if top else None,
                "rank": rank,
            }
        )
    return failures


# ---------------------------------------------------------------------------
# Formatting
# ---------------------------------------------------------------------------

def format_failures(name: str, failures: Sequence[dict], top_k: int) -> str:
    """Human-readable block for one retriever."""
    lines = [f"== {name} =="]
    if not failures:
        lines.append("  (no failures — gold ranked #1 for every query in scope)")
        return "\n".join(lines)

    # Sort by category, then eval index — stable across retrievers so you can
    # eyeball "which retrievers fail the same query".
    ordered = sorted(failures, key=lambda f: (f["category"], f["eval_index"]))
    for f in ordered:
        rank = f["rank"]
        rank_str = str(rank) if rank is not None else f">{top_k}"
        top1 = f["top1"] if f["top1"] is not None else "<empty>"
        lines.append(f"[{f['category']}] #{f['eval_index']} rank={rank_str}")
        lines.append(f"   q:     {f['query'][:90]}")
        lines.append(f"   gold:  {f['gold']}")
        lines.append(f"   top-1: {top1}")
    return "\n".join(lines)


def summarize(
    failures_by_retriever: dict[str, list[dict]],
    eval_set: Sequence[dict],
    categories: set[str],
) -> str:
    """Cross-retriever summary: per-retriever totals and shared failures."""
    in_scope = sum(
        1
        for item in eval_set
        if not categories or str(item.get("category") or cb.UNTAGGED) in categories
    )
    lines = ["", f"Summary ({in_scope} queries in scope):"]
    for name, fails in failures_by_retriever.items():
        lines.append(f"  {name:<10} {len(fails):>3} failures / {in_scope}")

    if len(failures_by_retriever) > 1:
        index_sets = [
            {f["eval_index"] for f in fails}
            for fails in failures_by_retriever.values()
        ]
        common = set.intersection(*index_sets)
        lines.append(
            f"  failing in all {len(failures_by_retriever)} retrievers: {len(common)}"
        )
        if common:
            lines.append(
                "    eval indices: " + ", ".join(f"#{i}" for i in sorted(common))
            )
    return "\n".join(lines)


# ---------------------------------------------------------------------------
# CLI
# ---------------------------------------------------------------------------

def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="List queries where the gold doc is not ranked #1."
    )
    parser.add_argument(
        "--retriever",
        nargs="+",
        choices=(*cb.RETRIEVERS, "all"),
        default=["all"],
        help=(
            "Retriever(s) to inspect. 'all' expands to "
            f"{'+'.join(cb.DEFAULT_RETRIEVERS)} (bedrock is opt-in)."
        ),
    )
    parser.add_argument(
        "--category",
        nargs="+",
        default=list(DEFAULT_CATEGORIES),
        help=(
            "Categories to inspect. Default: "
            f"{', '.join(DEFAULT_CATEGORIES)}."
        ),
    )
    parser.add_argument(
        "--top-k", type=int, default=10,
        help="Depth to search for the gold doc (default: 10).",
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
    parser.add_argument("--dense-model", default=cb.DEFAULT_DENSE_MODEL)
    parser.add_argument(
        "--bedrock-kb-id", default=None,
        help="Bedrock Knowledge Base ID (defaults to BEDROCK_KB_ID env var).",
    )
    parser.add_argument(
        "--bedrock-map", type=Path, default=cb.DEFAULT_BEDROCK_MAP,
        help="Path to the S3 URI -> doc_id JSON map for Bedrock KB.",
    )
    parser.add_argument(
        "--eval-set", type=Path, default=cb.EVAL_DIR / "queries.json",
    )
    parser.add_argument(
        "--json-out", type=Path, default=None,
        help="Write the failures as JSON for report cross-referencing.",
    )
    args = parser.parse_args(argv)

    if args.top_k < 1:
        parser.error("--top-k must be at least 1")

    eval_set = json.loads(args.eval_set.read_text(encoding="utf-8"))
    categories = set(args.category)
    names = cb._resolve_retriever_names(args.retriever)

    # NOTE: build_retrievers returns (retriever_map, corpus_size) after the
    # 2026-12-12 category_breakdown refactor. Unpack, don't assign the tuple.
    retrievers, _corpus_size = cb.build_retrievers(
        names,
        args.distractors,
        dense_model=args.dense_model,
        bedrock_kb_id=args.bedrock_kb_id,
        bedrock_map=args.bedrock_map,
    )

    failures_by_retriever: dict[str, list[dict]] = {}
    for name, fn in retrievers.items():
        fails = collect_failures(eval_set, fn, categories, args.top_k)
        failures_by_retriever[name] = fails
        print(format_failures(name, fails, args.top_k))
        print()

    print(summarize(failures_by_retriever, eval_set, categories))

    if args.json_out is not None:
        args.json_out.write_text(
            json.dumps(failures_by_retriever, indent=2) + "\n", encoding="utf-8"
        )
        print(f"\nWrote {args.json_out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())