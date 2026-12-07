# Day 36 Lab Log: Document Chunking Strategies

**Topic:** Chunking strategies for RAG applications (Fixed-Size vs. Recursive Structure-Aware)  
**Deliverable:** `src/chunking/chunking.py` implementing two chunking strategies with 3 printed chunk examples each  
**Code:** `src/chunking/chunking.py`  
**Theory:** Pinecone chunking guide · LangChain text splitters  
**Depends on:** Week 2 text processing utilities and modular script structure  

---

## Task Status

- [x] Reviewed Pinecone's chunking strategies guide and LangChain's text splitter concepts
- [x] Implemented `fixed_size_chunking` (sliding character window with fixed overlap)
- [x] Implemented `recursive_chunking` (hierarchical splitting across Markdown headings, paragraphs, sentences, and spaces)
- [x] Executed `src/chunking/chunking.py` and verified sample output across 3 chunks per strategy

---

## Experiment Setup & Rules

- **Sample Document:** Multi-section Markdown document covering RAG architecture, chunking trade-offs, and HNSW indexing (`#` and `##` headings + paragraphs).
- **Strategy 1 (`fixed_size_chunking`):** `chunk_size = 220`, `chunk_overlap = 40` (step size = 180 chars).
- **Strategy 2 (`recursive_chunking`):** `chunk_size = 260`, `chunk_overlap = 40`, separator hierarchy `("\n## ", "\n\n", "\n", ". ", " ")`.
- **Execution:** Local Python run via `.venv`.

---

## Layout

```text
src/
  chunking/
    chunking.py
```

---

## Results

### Strategy 1: Fixed-Size Chunking (6 chunks total)

| Chunk Index | Char Count | Content Preview |
| :--- | :--- | :--- |
| **Chunk 0** | 220 | `'# Retrieval-Augmented Generation (RAG) Architecture\n\nRetrieval-Augmented Generation combines dense vector search with large language models so answers stay grounded in private documentation.\n\n## 1. Document Chunking\nBefo'` |
| **Chunk 1** | 220 | `'mentation.\n\n## 1. Document Chunking\nBefore generating embeddings, long documents must be split into smaller passages. If a chunk cuts mid-sentence or separates a heading from its explanation, retrieval accuracy drops sha'` |
| **Chunk 2** | 220 | `'xplanation, retrieval accuracy drops sharply.\n\nA good chunking pipeline balances chunk size against embedding model context windows. For models like all-MiniLM-L6-v2 (256 tokens), chunks around 400 to 600 characters work'` |

### Strategy 2: Recursive Structure-Aware Chunking (5 chunks total)

| Chunk Index | Char Count | Content Preview |
| :--- | :--- | :--- |
| **Chunk 0** | 190 | `'# Retrieval-Augmented Generation (RAG) Architecture\n\nRetrieval-Augmented Generation combines dense vector search with large language models so answers stay grounded in private documentation.'` |
| **Chunk 1** | 257 | `'stay grounded in private documentation. ... ## 1. Document Chunking\nBefore generating embeddings, long documents must be split into smaller passages. If a chunk cuts mid-sentence or separates a heading from its explanation, retrieval accuracy drops sharply.'` |
| **Chunk 2** | 224 | `'ation, retrieval accuracy drops sharply. ... A good chunking pipeline balances chunk size against embedding model context windows. For models like all-MiniLM-L6-v2 (256 tokens), chunks around 400 to 600 characters work well.'` |

---

## Observations & Breakdown

* **Word Shearing & Orphaned Headings:** Fixed-size chunking slices blindly at character 220, shearing words mid-token (`'Befo'`, `'mentation.'`, `'sha'`, `'xplanation'`) and stranding `## 1. Document Chunking` at the bottom of Chunk 0 without its body text. Broken tokens corrupt subword tokenization and degrade embedding quality.
* **Semantic Coherence:** Recursive chunking respects Markdown section boundaries (`\n## `) and paragraph breaks (`\n\n`), keeping every heading attached to its corresponding explanation (`Chunk 0` and `Chunk 1`) and ending every chunk on a clean sentence boundary.
* **Overlap Mechanics:** Carrying 40 characters of trailing context (`...`) into the next chunk preserves cross-paragraph continuity without inflating the total chunk count (`5` chunks vs. `6` chunks).

---

## Status / Correction (7 Dec 2026)

- The counts above reproduce: the fixed-size run gives 6 chunks (220 × 5, then 106) and the recursive run gives 5 (190, 257, 224, 290, 214 characters).
- Recursive chunk 3 is **290 characters, over the 260 limit**: the 40-character overlap prefix and the literal `" ... "` are prepended after the size check. The `" ... "` marker also becomes part of the chunk text, so it will be embedded. Treat `chunk_size` as approximate, or carry overlap without a marker.
- The sample is one synthetic Markdown document, not the 5 real documents in the syllabus, so the observations show the mechanics, not retrieval quality.

## Self-Check

**Why is recursive structure-aware chunking preferred over fixed-size slicing for RAG?**  
Fixed-size chunking ignores document semantics—breaking words mid-token, separating headings from their body text, and splitting sentences across arbitrary character windows. Recursive chunking applies a hierarchical separator priority (`\n## `, `\n\n`, `\n`, `. `, ` `) to preserve natural semantic units, ensuring embeddings capture complete thoughts and section context rather than fragmented text.

---

## Commands

```bash
PYTHONPATH=src .venv/bin/python src/chunking/chunking.py
```
