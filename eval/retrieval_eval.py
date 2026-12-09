#!/usr/bin/env python3
"""Grade a retriever with recall@k, MRR and nDCG@k, with optional rerank + latency.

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

    # Grade the in-process BM25 retriever (no HTTP)
    python eval/retrieval_eval.py --backend bm25 --with-distractors --all-metrics

    # Grade the dense + BM25 hybrid via RRF
    python eval/retrieval_eval.py --backend hybrid --with-distractors --all-metrics

    # Hybrid + cross-encoder rerank, with p50/p95 latency
    python eval/retrieval_eval.py --backend hybrid --rerank --with-distractors --all-metrics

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
BACKENDS = ("dense", "bm25", "hybrid")
DEFAULT_RERANK_POOL = 20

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
    """Grade a retriever over {'query': str, 'relevant_ids': list[str]} items."""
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
# Corpus loading (shared by BM25, reranker, and seeding)
# ---------------------------------------------------------------------------

def _load_corpus(with_distractors: bool) -> list[dict]:
    """Returns CORE_DOCS (plus optional distractors) from eval_recall.py.

    Imported lazily so ``--stub`` runs never require the corpus module.
    """
    if str(REPO_ROOT) not in sys.path:
        sys.path.insert(0, str(REPO_ROOT))
    from src.vectors_search.eval_recall import CORE_DOCS, generate_distractors

    docs = list(CORE_DOCS)
    if with_distractors:
        docs.extend(generate_distractors(280))
    return docs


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
        except json.JSONDecodeError as exc:
            raise RuntimeError(f"Search endpoint returned non-JSON for {query!r}: {exc}") from exc
        if "results" not in body:
            raise RuntimeError(f"Search response missing 'results' key: {body!r}")
        return [hit["doc_id"] for hit in body["results"]]

    return retrieve


def make_bm25_retriever(with_distractors: bool = False) -> Callable[[str, int], list[str]]:
    """In-process BM25 ``retrieve_fn`` over the same corpus used by --seed."""
    from lexical_search import BM25Retriever, make_bm25_fn

    return make_bm25_fn(BM25Retriever(_load_corpus(with_distractors)))


def stub_dense_retriever(query: str, top_k: int) -> list[str]:
    """Offline stub for demos and tests; returns [] for unknown queries."""
    mock_index = {
        "How does dense retrieval work?": ["doc_2", "doc_5", "doc_1", "doc_8", "doc_9"],
        "What is reciprocal rank fusion?": ["doc_4", "doc_7", "doc_3", "doc_1", "doc_2"],
    }
    return mock_index.get(query, [])[:top_k]


def _ingest_url(search_endpoint: str) -> str:
    return search_endpoint.rsplit("/", 1)[0] + "/ingest"


def seed_index(
    endpoint: str, with_distractors: bool = False, timeout: float = 120.0
) -> int:
    """POST core docs (and optional distractors) under a {"docs": [...]} envelope."""
    url = _ingest_url(endpoint)
    request = urllib.request.Request(
        url,
        data=json.dumps({"docs": _load_corpus(with_distractors)}).encode("utf-8"),
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    try:
        with urllib.request.urlopen(request, timeout=timeout) as response:
            body = json.load(response)
    except urllib.error.URLError as exc:
        raise RuntimeError(f"Ingest failed at {url}: {exc}") from exc
    except json.JSONDecodeError as exc:
        raise RuntimeError(f"Ingest endpoint returned non-JSON: {exc}") from exc

    ingested = int(body.get("ingested", 0))
    print(f"Seeded {ingested} documents into the search index.")
    return ingested


# ---------------------------------------------------------------------------
# Reranking and latency
# ---------------------------------------------------------------------------

def _wrap_with_reranker(
    base_fn: Callable[[str, int], list[str]],
    with_distractors: bool,
    candidate_pool: int = DEFAULT_RERANK_POOL,
) -> Callable[[str, int], list[str]]:
    """Wraps a first-stage retriever with cross-encoder reranking.

    ``reranker`` is imported lazily so non-rerank runs don't pay the
    ``sentence-transformers`` import cost.
    """
    from reranker import CrossEncoderReranker, make_reranked_retriever

    reranker = CrossEncoderReranker(_load_corpus(with_distractors))
    return make_reranked_retriever(base_fn, reranker, candidate_pool=candidate_pool)


def _time(fn: Callable[[str, int], list[str]]) -> tuple[
    Callable[[str, int], list[str]], Callable[[], dict[str, float]]
]:
    """Wraps ``fn`` with a per-call latency tracker.

    Returns ``(timed_fn, summary_fn)``. ``LatencyTracker`` lives in ``reranker.py``
    today, but importing it only inside this helper keeps ``--backend bm25`` and
    ``--backend dense`` free of the ``sentence-transformers`` dependency chain.
    """
    from reranker import LatencyTracker

    tracker = LatencyTracker(fn)
    return tracker, tracker.summary


# ---------------------------------------------------------------------------
# Retriever construction
# ---------------------------------------------------------------------------

def _build_retriever(args: argparse.Namespace) -> Callable[[str, int], list[str]]:
    """Constructs the ``(query, top_k) -> list[str]`` callable for the chosen backend."""
    if args.stub:
        return stub_dense_retriever

    if args.backend == "bm25":
        return make_bm25_retriever(with_distractors=args.with_distractors)

    dense_fn = make_http_retriever(args.endpoint, exact_scan=args.exact_scan)
    if args.backend == "dense":
        return dense_fn

    # hybrid: dense over HTTP + in-process BM25, fused via RRF
    from lexical_search import make_hybrid_retriever

    bm25_fn = make_bm25_retriever(with_distractors=args.with_distractors)
    return make_hybrid_retriever(dense_fn, bm25_fn)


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


def _resolve_eval_set_or_exit(args: argparse.Namespace, parser: argparse.ArgumentParser) -> list[dict]:
    if args.stub:
        return _load_eval_set(args.eval_set) if args.eval_set else _sample_eval_set()

    eval_path = _resolve_eval_set(args.eval_set)
    if eval_path is None:
        parser.error(
            f"--eval-set is required unless --stub is used "
            f"(expected default at {DEFAULT_EVAL_SET})"
        )
    return _load_eval_set(eval_path)


def _validate_args(args: argparse.Namespace, parser: argparse.ArgumentParser) -> None:
    if not 10 <= args.max_k <= API_MAX_TOP_K:
        parser.error(f"--max-k must be between 10 and {API_MAX_TOP_K}")
    if args.with_distractors and not args.seed and args.backend == "dense":
        parser.error("--with-distractors requires --seed when --backend dense")
    if args.seed and args.stub:
        parser.error("--seed cannot be combined with --stub")
    if args.backend == "hybrid" and args.stub:
        parser.error("--stub cannot be combined with --backend hybrid")
    if args.rerank and args.stub:
        parser.error("--rerank cannot be combined with --stub")
    if args.rerank and args.candidate_pool <= 0:
        parser.error("--candidate-pool must be positive")
    if not args.stub and args.backend in ("dense", "hybrid"):
        if not args.endpoint.startswith(("http://", "https://")):
            parser.error("--endpoint must start with http:// or https://")


def _print_results(
    metrics: dict[str, float],
    latency: dict[str, float] | None,
    label: str,
    n_queries: int,
    all_metrics: bool,
) -> None:
    to_print = metrics if all_metrics else {k: metrics[k] for k in DAY43_METRICS}
    print(f"--- Retriever evaluation ({label}, {n_queries} queries) ---")
    for name, score in to_print.items():
        print(f"{name:<10}: {score:.4f}")
    if latency is not None:
        print(f"{'p50 (ms)':<10}: {latency['p50_ms']:.1f}")
        print(f"{'p95 (ms)':<10}: {latency['p95_ms']:.1f}")


def main(argv: Sequence[str] | None = None) -> None:
    parser = argparse.ArgumentParser(
        description="Grade a retriever with recall@k, MRR and nDCG."
    )
    parser.add_argument(
        "--eval-set",
        type=Path,
        default=None,
        help="JSON file: [{'query': ..., 'relevant_ids': [...]}, ...]. "
             f"Defaults to {DEFAULT_EVAL_SET} when present. Required for live eval unless --stub.",
    )
    parser.add_argument(
        "--backend",
        choices=BACKENDS,
        default="dense",
        help="Which retriever to grade (default: dense).",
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
        help="Include 280 distractor chunks in the corpus (harder recall). "
             "With --seed, also ingests them.",
    )
    parser.add_argument(
        "--rerank",
        action="store_true",
        help="Cross-encoder rerank the stage-1 candidates (adds model load + N-pair scoring latency).",
    )
    parser.add_argument(
        "--candidate-pool",
        type=int,
        default=DEFAULT_RERANK_POOL,
        help=f"Stage-1 candidate count passed to the reranker (default: {DEFAULT_RERANK_POOL}).",
    )
    parser.add_argument(
        "--all-metrics",
        action="store_true",
        help="Also print nDCG@10 (Day 43 defaults to recall@5, recall@10, MRR only).",
    )
    parser.add_argument("--max-k", type=int, default=10)
    args = parser.parse_args(argv)

    _validate_args(args, parser)

    if args.seed:
        seed_index(args.endpoint, with_distractors=args.with_distractors)

    eval_set = _resolve_eval_set_or_exit(args, parser)

    retrieve_fn = _build_retriever(args)
    if args.rerank:
        retrieve_fn = _wrap_with_reranker(
            retrieve_fn, args.with_distractors, candidate_pool=args.candidate_pool
        )

    timed_fn, latency_summary = _time(retrieve_fn)

    # Warm-up: pay model-load / cold-start cost once, outside the timed loop.
    # Only meaningful for --rerank (cross-encoder load); harmless otherwise.
    if args.rerank:
        _ = retrieve_fn(eval_set[0]["query"], args.max_k)

    metrics = evaluate_retriever(eval_set, timed_fn, max_k=args.max_k)
    latency = latency_summary()

    label = "stub" if args.stub else args.backend
    if args.rerank:
        label += "+rerank"
    _print_results(metrics, latency, label, len(eval_set), args.all_metrics)


if __name__ == "__main__":
    main()