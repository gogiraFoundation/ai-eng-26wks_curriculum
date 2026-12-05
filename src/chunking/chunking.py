# src/chunking/chunking.py
"""Comparison of Fixed-Size and Recursive Structure-Aware Chunking strategies for RAG applications."""

import re
from dataclasses import dataclass

@dataclass
class Chunk:
    index: int
    strategy: str
    char_count: int
    text: str


SAMPLE_DOC = """# Retrieval-Augmented Generation (RAG) Architecture

Retrieval-Augmented Generation combines dense vector search with large language models so answers stay grounded in private documentation.

## 1. Document Chunking
Before generating embeddings, long documents must be split into smaller passages. If a chunk cuts mid-sentence or separates a heading from its explanation, retrieval accuracy drops sharply.

A good chunking pipeline balances chunk size against embedding model context windows. For models like all-MiniLM-L6-v2 (256 tokens), chunks around 400 to 600 characters work well.

## 2. Vector Indexing with HNSW
Hierarchical Navigable Small World (HNSW) graphs organize vectors into multi-layer proximity graphs. Searches start at the sparse top layer for fast long-range jumps and zoom into layer 0 for exact local neighbors.

Key parameters include m (max links per node) and ef_search (candidate queue size at query time). Higher values improve Recall@10 at the cost of memory and query latency."""


def fixed_size_chunking(text: str, chunk_size: int = 220, chunk_overlap: int = 40) -> list[Chunk]:
    """Splits strictly by character window with fixed overlap (mirrors CharacterTextSplitter)."""
    if chunk_overlap >= chunk_size:
        raise ValueError("chunk_overlap must be smaller than chunk_size")

    chunks: list[Chunk] = []
    step = chunk_size - chunk_overlap
    for idx, start in enumerate(range(0, len(text), step)):
        piece = text[start : start + chunk_size]
        if not piece.strip():
            continue
        chunks.append(Chunk(index=idx, strategy="Fixed-Size", char_count=len(piece), text=piece))
        if start + chunk_size >= len(text):
            break
    return chunks


def recursive_chunking(
    text: str,
    chunk_size: int = 260,
    chunk_overlap: int = 40,
    separators: tuple[str, ...] = ("\n## ", "\n\n", "\n", ". ", " "),
) -> list[Chunk]:
    """Splits recursively along structural and natural boundaries (mirrors RecursiveCharacterTextSplitter)."""
    
    def _split_text(segment: str, seps: tuple[str, ...]) -> list[str]:
        if len(segment) <= chunk_size or not seps:
            return [segment]

        sep = seps[0]
        parts = re.split(r"(?=\n## )", segment) if sep == "\n## " else segment.split(sep)

        pieces: list[str] = []
        for part in parts:
            part = part.strip()
            if not part:
                continue
            if len(part) <= chunk_size:
                pieces.append(part)
            else:
                pieces.extend(_split_text(part, seps[1:]))
        return pieces

    atomic_units = _split_text(text.strip(), separators)

    merged: list[str] = []
    current = ""
    for unit in atomic_units:
        candidate = f"{current}\n\n{unit}".strip() if current else unit
        if len(candidate) <= chunk_size:
            current = candidate
        else:
            if current:
                merged.append(current)
            overlap_prefix = current[-chunk_overlap:].strip() if current and chunk_overlap > 0 else ""
            current = f"{overlap_prefix} ... {unit}".strip() if overlap_prefix else unit

    if current:
        merged.append(current)

    return [
        Chunk(index=i, strategy="Recursive-Structure", char_count=len(c), text=c)
        for i, c in enumerate(merged) if c.strip()
    ]


if __name__ == "__main__":
    fixed_chunks = fixed_size_chunking(SAMPLE_DOC, chunk_size=220, chunk_overlap=40)
    recursive_chunks = recursive_chunking(SAMPLE_DOC, chunk_size=260, chunk_overlap=40)

    for label, chunk_list in [
        ("STRATEGY 1: FIXED-SIZE CHUNKING (size=220, overlap=40)", fixed_chunks),
        ("STRATEGY 2: RECURSIVE STRUCTURE-AWARE CHUNKING (size=260, overlap=40)", recursive_chunks),
    ]:
        print("=" * 78)
        print(f"{label} | Total Chunks: {len(chunk_list)}")
        print("=" * 78)
        for c in chunk_list[:3]:
            print(f"\n--- Chunk {c.index} ({c.char_count} chars) ---")
            print(repr(c.text))
        print("\n")