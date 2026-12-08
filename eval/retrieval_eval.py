#!/usr/bin/env python3
"""Grade a dense retriever with recall@k, MRR and nDCG@k.

Location: eval/retrieval_eval.py

Invariant: metrics are computed over de-duplicated, rank-ordered doc ids, so a
repeated id can never be counted as a second hit (recall stays within [0, 1]).

With one relevant document per query (as in eval/queries.json), recall@k is
binary: 1.0 if that doc_id is in the top k, else 0.0.

Usage:
    # Seed core docs, then grade the live FastAPI dense retriever
    python eval/retrieval_eval.py --seed
    python eval/retrieval_eval.py

    # Seed core docs plus 280 distractors (harder recall)
    python eval/retrieval_eval.py --seed --with-distractors
    python eval/retrieval_eval.py

    # Offline demo with the built-in stub retriever and sample queries
    python eval/retrieval_eval.py --stub
"""

from __future__ import annotations

import argparse
import json
import math
import sys
import urllib.error
import urllib.request
from dataclasses import dataclass
from pathlib import Path
from typing import Callable, Iterable, Sequence

RECALL_KS = (5, 10)
NDCG_K = 10
API_MAX_TOP_K = 50  # SearchRequest.top_k upper bound in search_api.py
DEFAULT_ENDPOINT = "http://localhost:8000/search"
DAY43_METRICS = ("recall@5", "recall@10", "MRR")

REPO_ROOT = Path(__file__).resolve().parent.parent
DEFAULT_EVAL_SET = Path(__file__).resolve().parent / "queries.json"


# ---------------------------------------------------------------------------
# Metric primitives (expect de-duplicated, rank-ordered ids)
# ---------------------------------------------------------------------------

def recall_at_k(retrieved: Sequence[str], relevant: set[str], k: int) -> float:
    """Fraction of relevant documents found in the top-k retrieved results."""
    if not relevant or k <= 0:
        return 0.0
    hits = sum(1 for doc_id in retrieved[:k] if doc_id in relevant)
    return hits / len(relevant)


def reciprocal_rank(retrieved: Sequence[str], relevant: set[str]) -> float:
    """1 / position of the first relevant document (0.0 if none found)."""
    for rank, doc_id in enumerate(retrieved, start=1):
        if doc_id in relevant:
            return 1.0 / rank
    return 0.0


def ndcg_at_k(retrieved: Sequence[str], relevant: set[str], k: int) -> float:
    """Normalised Discounted Cumulative Gain at k (binary relevance)."""
    if not relevant or k <= 0:
        return 0.0

    dcg = sum(
        1.0 / math.log2(rank + 1)
        for rank, doc_id in enumerate(retrieved[:k], start=1)
        if doc_id in relevant
    )
    ideal_hits = min(len(relevant), k)
    idcg = sum(1.0 / math.log2(rank + 1) for rank in range(1, ideal_hits + 1))
    return dcg / idcg


def _unique(ids: Iterable[str]) -> list[str]:
    """Drop repeated ids, keeping the first (best-ranked) occurrence."""
    return list(dict.fromkeys(ids))


def _mean(values: Sequence[float]) -> float:
    return sum(values) / len(values)


# ---------------------------------------------------------------------------
# Evaluation loop
# ---------------------------------------------------------------------------

@dataclass(frozen=True)
class EvalItem:
    query: str
    relevant_ids: frozenset[str]

    @classmethod
    def from_dict(cls, d: dict) -> "EvalItem":
        query = d.get("query")
        relevant = d.get("relevant_ids")
        if not isinstance(query, str) or not query.strip():
            raise ValueError(f"Eval item needs a non-empty 'query': {d!r}")
        if not relevant:
            raise ValueError(f"Eval item needs a non-empty 'relevant_ids': {d!r}")
        return cls(query=query, relevant_ids=frozenset(relevant))


def evaluate_retriever(
    eval_dataset: Sequence[dict | EvalItem],
    retrieve_fn: Callable[[str, int], list[str]],
    max_k: int = 10,
) -> dict[str, float]:
    """Grade a retriever over {'query': str, 'relevant_ids': list[str]} items.

    The retriever is called once per query with ``max_k``; every metric is
    computed from that single call.
    """
    if not eval_dataset:
        raise ValueError("Eval dataset is empty; nothing to score.")
    needed_k = max(*RECALL_KS, NDCG_K)
    if max_k < needed_k:
        raise ValueError(f"max_k={max_k} is below the largest metric cutoff ({needed_k}).")

    items = [EvalItem.from_dict(x) if isinstance(x, dict) else x for x in eval_dataset]

    scores: dict[str, list[float]] = {f"recall@{k}": [] for k in RECALL_KS}
    scores["MRR"] = []
    scores[f"nDCG@{NDCG_K}"] = []

    for item in items:
        retrieved = _unique(retrieve_fn(item.query, max_k))
        relevant = set(item.relevant_ids)
        for k in RECALL_KS:
            scores[f"recall@{k}"].append(recall_at_k(retrieved, relevant, k))
        scores["MRR"].append(reciprocal_rank(retrieved, relevant))
        scores[f"nDCG@{NDCG_K}"].append(ndcg_at_k(retrieved, relevant, NDCG_K))

    return {name: _mean(values) for name, values in scores.items()}


# ---------------------------------------------------------------------------
# Retrievers and seeding
# ---------------------------------------------------------------------------

def make_http_retriever(
    endpoint: str, timeout: float = 30.0, exact_scan: bool = False
) -> Callable[[str, int], list[str]]:
    """Retriever backed by POST /search on src/vectors_search/search_api.py."""

    def retrieve(query: str, top_k: int) -> list[str]:
        payload = {
            "query": query,
            "top_k": top_k,
            # The API rejects ef_search < top_k for HNSW scans.
            "ef_search": max(40, top_k),
            "exact_scan": exact_scan,
        }
        request = urllib.request.Request(
            endpoint,
            data=json.dumps(payload).encode("utf-8"),
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        try:
            with urllib.request.urlopen(request, timeout=timeout) as response:
                body = json.load(response)
        except urllib.error.URLError as exc:
            raise RuntimeError(f"Search call failed for {query!r}: {exc}") from exc
        return [hit["doc_id"] for hit in body["results"]]

    return retrieve


def stub_dense_retriever(query: str, top_k: int) -> list[str]:
    """Offline stub for demos and tests; returns [] for unknown queries."""
    mock_index = {
        "How does dense retrieval work?": ["doc_2", "doc_5", "doc_1", "doc_8", "doc_9"],
        "What is reciprocal rank fusion?": ["doc_4", "doc_7", "doc_3", "doc_1", "doc_2"],
    }
    return mock_index.get(query, [])[:top_k]


def _ingest_url(search_endpoint: str) -> str:
    return search_endpoint.rsplit("/", 1)[0] + "/ingest"


def seed_index(endpoint: str, with_distractors: bool = False, timeout: float = 120.0) -> int:
    """POST core docs (and optional distractors) with the correct {"docs": [...]} envelope."""
    if str(REPO_ROOT) not in sys.path:
        sys.path.insert(0, str(REPO_ROOT))
    from src.vectors_search.eval_recall import CORE_DOCS, generate_distractors

    docs = list(CORE_DOCS)
    if with_distractors:
        docs.extend(generate_distractors(280))

    payload = {"docs": docs}
    request = urllib.request.Request(
        _ingest_url(endpoint),
        data=json.dumps(payload).encode("utf-8"),
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    try:
        with urllib.request.urlopen(request, timeout=timeout) as response:
            body = json.load(response)
    except urllib.error.URLError as exc:
        raise RuntimeError(f"Ingest failed at {_ingest_url(endpoint)}: {exc}") from exc

    ingested = int(body.get("ingested", 0))
    print(f"Seeded {ingested} documents into the search index.")
    return ingested


# ---------------------------------------------------------------------------
# CLI
# ---------------------------------------------------------------------------

def _load_eval_set(path: Path) -> list[dict]:
    with path.open(encoding="utf-8") as f:
        data = json.load(f)
    if not isinstance(data, list):
        raise ValueError(f"Expected a JSON list in {path}, got {type(data).__name__}")
    return data


def _sample_eval_set() -> list[dict]:
    """Sample queries that match the stub retriever only."""
    return [
        {"query": "How does dense retrieval work?", "relevant_ids": ["doc_1", "doc_2"]},
        {"query": "What is reciprocal rank fusion?", "relevant_ids": ["doc_3"]},
    ]


def _resolve_eval_set(path: Path | None) -> Path | None:
    if path is not None:
        return path
    if DEFAULT_EVAL_SET.is_file():
        return DEFAULT_EVAL_SET
    return None


def main(argv: Sequence[str] | None = None) -> None:
    parser = argparse.ArgumentParser(
        description="Grade a dense retriever with recall@k, MRR and nDCG."
    )
    parser.add_argument(
        "--eval-set",
        type=Path,
        default=None,
        help="JSON file: [{'query': ..., 'relevant_ids': [...]}, ...]. "
             f"Defaults to {DEFAULT_EVAL_SET} when present. Required for live eval unless --stub.",
    )
    parser.add_argument("--endpoint", default=DEFAULT_ENDPOINT, help="POST /search URL.")
    parser.add_argument("--exact-scan", action="store_true", help="Use exact scan (ground-truth mode).")
    parser.add_argument("--stub", action="store_true", help="Use the offline stub retriever and sample queries.")
    parser.add_argument(
        "--seed",
        action="store_true",
        help="Ingest CORE_DOCS from eval_recall.py via POST /ingest before evaluating.",
    )
    parser.add_argument(
        "--with-distractors",
        action="store_true",
        help="With --seed, also ingest 280 distractor chunks (harder recall).",
    )
    parser.add_argument(
        "--all-metrics",
        action="store_true",
        help="Also print nDCG@10 (Day 43 defaults to recall@5, recall@10, MRR only).",
    )
    parser.add_argument("--max-k", type=int, default=10)
    args = parser.parse_args(argv)

    if not 10 <= args.max_k <= API_MAX_TOP_K:
        parser.error(f"--max-k must be between 10 and {API_MAX_TOP_K}")

    if args.with_distractors and not args.seed:
        parser.error("--with-distractors requires --seed")

    if args.seed:
        if args.stub:
            parser.error("--seed cannot be combined with --stub")
        if not args.endpoint.startswith(("http://", "https://")):
            parser.error("--endpoint must start with http:// or https://")
        seed_index(args.endpoint, with_distractors=args.with_distractors)

    if args.stub:
        retrieve_fn = stub_dense_retriever
        eval_set = _load_eval_set(args.eval_set) if args.eval_set else _sample_eval_set()
    else:
        eval_path = _resolve_eval_set(args.eval_set)
        if eval_path is None:
            parser.error(
                f"--eval-set is required unless --stub is used "
                f"(expected default at {DEFAULT_EVAL_SET})"
            )
        if not args.endpoint.startswith(("http://", "https://")):
            parser.error("--endpoint must start with http:// or https://")
        retrieve_fn = make_http_retriever(args.endpoint, exact_scan=args.exact_scan)
        eval_set = _load_eval_set(eval_path)

    metrics = evaluate_retriever(eval_set, retrieve_fn, max_k=args.max_k)
    to_print = metrics if args.all_metrics else {k: metrics[k] for k in DAY43_METRICS}

    print(f"--- Dense retriever evaluation ({len(eval_set)} queries) ---")
    for name, score in to_print.items():
        print(f"{name:<10}: {score:.4f}")


if __name__ == "__main__":
    main()
