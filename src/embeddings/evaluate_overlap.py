#!/usr/bin/env python3
"""Compare two sentence-embedding models on a small corpus.

Measures top-k overlap, reports disagreements, and visualizes the
per-document cosine scores for one query.

Run:  python compare_models.py
"""

from __future__ import annotations

import inspect

import matplotlib.pyplot as plt
import numpy as np
import torch

from sentence_transformers import SentenceTransformer
from embeddings import Embeddings  # your wrapper class


# ---------------------------------------------------------------------------
# 1. Corpus & queries
# ---------------------------------------------------------------------------
CORPUS = [
    "Vector databases store high-dimensional embeddings for fast similarity search.",
    "Cosine similarity measures the angle between two normalized vectors.",
    "L2 distance calculates the straight-line Euclidean distance between points.",
    "Chunking splits long documents into smaller segments before embedding.",
    "Amazon Titan Text Embeddings V2 supports up to 8,192 input tokens.",
    "Matryoshka representation learning allows truncating embedding dimensions.",
    "Apple Silicon Macs use unified memory to accelerate local PyTorch models.",
    "Quantization reduces model precision from float32 to int8 to save RAM.",
    "Asymmetric search matches short user queries against longer document passages.",
    "Tokenization breaks raw text into subword units before neural network processing.",
    "Retrieval-augmented generation combines vector search with a language model.",
    "Cross-encoders score query-document pairs jointly for higher reranking accuracy.",
    "Dense retrievers map text to low-dimensional continuous vector spaces.",
    "Sparse retrieval methods like BM25 rely on exact keyword frequency matching.",
    "Fine-tuning domain-specific embedding models improves retrieval relevance.",
    "Context windows define the maximum token limit a model can process at once.",
    "Hugging Face MTEB benchmarks embedding models across diverse evaluation tasks.",
    "Vector normalization scales vectors to unit length so dot product equals cosine.",
    "Batch processing speeds up embedding generation for large document collections.",
    "Semantic caching stores previous query results to minimize redundant computations.",
]

QUERIES = [
    "How do I measure distance between vectors?",
    "Running embedding models locally on a MacBook",
    "Splitting large files for RAG pipelines",
    "Reducing vector storage size without losing accuracy",
    "What is the maximum token limit for retrieval models?",
]

K = 5


# ---------------------------------------------------------------------------
# 2. Helpers
# ---------------------------------------------------------------------------
def print_signature_check() -> None:
    """Confirm the installed sentence-transformers supports encode_document."""
    try:
        sig = inspect.signature(SentenceTransformer.encode_document)
        print(f"encode_document signature: {sig}\n")
    except AttributeError:
        print("This sentence-transformers build has no encode_document(); "
              "the Embeddings fallback uses encode().\n")


def analyze(
    queries: list[str],
    corpus: list[str],
    scores_a: np.ndarray,
    scores_b: np.ndarray,
    name_a: str = "MiniLM",
    name_b: str = "MPNet",
    k: int = K,
) -> dict:
    """Report top-k overlap and per-query disagreements. Returns summary stats."""
    overlaps: list[float] = []
    rank_of_top1: list[tuple[int, int]] = []

    print("=" * 60)
    print(f"RESULTS: TOP-{k} OVERLAP & DISAGREEMENT ANALYSIS")
    print("=" * 60 + "\n")

    for i, query in enumerate(queries):
        rank_a = np.argsort(scores_a[i])[::-1]
        rank_b = np.argsort(scores_b[i])[::-1]

        top_k_a = set(rank_a[:k])
        top_k_b = set(rank_b[:k])
        shared = top_k_a & top_k_b
        overlap = len(shared) / k
        overlaps.append(overlap)

        # Rank (1-indexed) each model assigned to the other model's top-1 doc
        rank_of_top1.append((
            int(np.where(rank_a == rank_b[0])[0][0]) + 1,
            int(np.where(rank_b == rank_a[0])[0][0]) + 1,
        ))

        print(f"Query {i + 1}: '{query}'")
        print(f"  Overlap@{k} : {overlap:.2f}  ({len(shared)}/{k} shared)")
        print(f"  {name_a} top-3 :",
              [(int(j), f"{scores_a[i, j]:.3f}") for j in rank_a[:3]])
        print(f"  {name_b} top-3 :",
              [(int(j), f"{scores_b[i, j]:.3f}") for j in rank_b[:3]])

        disagree = top_k_a ^ top_k_b
        if disagree:
            print("  Disagreements (in top-5 for only one model):")
            for idx in sorted(disagree):
                source = f"{name_a} only" if idx in top_k_a else f"{name_b} only"
                print(f"    - [{source}] (doc {idx}): {corpus[idx]}")
        else:
            print("  Complete agreement across top-5!")
        print("-" * 60 + "\n")

    avg_overlap = float(np.mean(overlaps))
    mean_a_to_b = float(np.mean([a for a, _ in rank_of_top1]))
    mean_b_to_a = float(np.mean([b for _, b in rank_of_top1]))

    print("=" * 60)
    print(f"Average Overlap@{k}: {avg_overlap:.2f}")
    print(f"Mean cross-rank of top-1 doc: "
          f"{name_a}→{name_b} {mean_a_to_b:.1f}, "
          f"{name_b}→{name_a} {mean_b_to_a:.1f}")
    print("=" * 60 + "\n")

    return {
        "overlaps": overlaps,
        "avg_overlap": avg_overlap,
        "mean_a_to_b": mean_a_to_b,
        "mean_b_to_a": mean_b_to_a,
    }


def plot_comparison(
    corpus: list[str],
    queries: list[str],
    scores_a: np.ndarray,
    scores_b: np.ndarray,
    qidx: int = 0,
    k: int = K,
    name_a: str = "MiniLM",
    name_b: str = "MPNet",
) -> None:
    """Bar chart with the SAME document IDs on the x-axis for both models."""
    union = list(set(np.argsort(scores_a[qidx])[::-1][:k])
                 | set(np.argsort(scores_b[qidx])[::-1][:k]))
    union.sort(key=lambda j: scores_a[qidx, j], reverse=True)

    x = np.arange(len(union))
    width = 0.38

    fig, ax = plt.subplots(figsize=(11, 5))
    ax.bar(x - width / 2, [scores_a[qidx, j] for j in union], width,
           label=name_a, color="skyblue")
    ax.bar(x + width / 2, [scores_b[qidx, j] for j in union], width,
           label=name_b, color="salmon")

    short = [corpus[j][:30] + ("…" if len(corpus[j]) > 30 else "") for j in union]
    ax.set_xticks(x)
    ax.set_xticklabels([f"doc {j}\n{s}" for j, s in zip(union, short)],
                       rotation=30, ha="right", fontsize=8)
    ax.set_ylabel("Cosine similarity")
    ax.set_title(f'Model comparison — query: "{queries[qidx]}"')
    ax.legend()
    plt.tight_layout()
    plt.show()


# ---------------------------------------------------------------------------
# 3. Main
# ---------------------------------------------------------------------------
def main() -> None:
    print(f"Loaded {len(CORPUS)} corpus documents and {len(QUERIES)} queries.\n")
    print_signature_check()

    # Device
    device = "mps" if torch.backends.mps.is_available() else "cpu"
    print(f"Device: {device}\n")

    # Load wrappers
    emb_mini = Embeddings("all-MiniLM-L6-v2", device=device)
    emb_mpnet = Embeddings("sentence-transformers/all-mpnet-base-v2", device=device)

    # Encode corpus ONCE per model; reuse for every query
    corpus_mini = emb_mini.embed_documents(CORPUS)
    corpus_mpnet = emb_mpnet.embed_documents(CORPUS)

    # Encode queries (symmetric models here → embed() is fine)
    query_mini = emb_mini.embed(QUERIES)
    query_mpnet = emb_mpnet.embed(QUERIES)

    # Cosine (== dot product, vectors normalized by wrapper)
    scores_mini = query_mini @ corpus_mini.T     # (5, 20)
    scores_mpnet = query_mpnet @ corpus_mpnet.T  # (5, 20)

    # Analysis
    analyze(QUERIES, CORPUS, scores_mini, scores_mpnet)

    # Visualization
    plot_comparison(CORPUS, QUERIES, scores_mini, scores_mpnet, qidx=0)


if __name__ == "__main__":
    main()