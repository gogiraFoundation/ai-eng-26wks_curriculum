# Day 50: Grounding and Citations

- **Duration:** 75 min
- **Primary Reference:** [RAG Paper (Lewis et al., 2020)](https://arxiv.org/abs/2005.11401)
- **Core Objective:** Enforce strict context-only generation with `[n]` inline citations, validate citation integrity post-generation, log uncited claims, and return cited chunks with source URLs via `/ask`.

---

## 1. Reading Notes: RAG Paper Introduction

The foundational RAG paper (*Retrieval-Augmented Generation for Knowledge-Intensive NLP Tasks*, NeurIPS 2020) identifies why standalone large language models struggle on factual tasks and proposes a hybrid memory design:

- **Limitations of Parametric-Only Models:** Standard pre-trained models store facts inside network weights (parametric memory). While strong on general tasks, they cannot easily inspect, edit, or precisely manipulate stored knowledge, leading to hallucinations and stale facts.
- **Lack of Provenance:** Purely parametric models offer no transparent trail showing *which* source text justified an output.
- **Hybrid Memory Architecture:** RAG pairs a pre-trained sequence-to-sequence generator (parametric memory) with an external dense vector index of Wikipedia passages accessed via a neural retriever (non-parametric memory).
- **Why Grounding & Citations Matter:** Because retrieved passages condition generation directly, systems can expose the exact supporting chunks as provenance—turning black-box answers into verifiable, auditable responses whose underlying index can be updated without retraining.

---

## 2. Grounding & Citation System Prompt

Use a strict system prompt that binds every factual claim to a numbered source block `[n]` and forces an explicit fallback when evidence is missing.

```text
You are a grounded question-answering assistant. Answer the user's question using ONLY the numbered context passages below.

Rules:
1. Do not use outside knowledge, assumptions, or extrapolations.
2. Cite the supporting passage number in square brackets—such as [1] or [2][3]—at the end of every factual sentence.
3. Only cite passage numbers that appear in the provided context.
4. If the context does not contain enough information to answer the question, reply exactly with: "I cannot answer this based on the provided context."

Context:
[1] {chunk_1_text}
[2] {chunk_2_text}
...

Question: {user_query}
```

---

## 3. Post-Generation Citation Verification & Logging

After receiving the model's output, run a lightweight verification pass before returning the `/ask` payload:

1. **Extract Citation Numbers:** Match all `[n]` tags with `re.findall(r"\[(\d+)\]", answer)` and verify `1 <= int(n) <= len(retrieved_chunks)`. Flag any out-of-range index as a hallucinated citation.
2. **Audit Sentence Coverage:** Split the response into sentences (`re.split(r"(?<=[.!?])\s+", answer.strip())`). Skip the standard refusal message, then log a warning for any sentence lacking a `[n]` marker.
3. **Filter Cited Chunks:** Collect the unique, valid cited indices in order of appearance and attach each chunk's text and `source_url`.

```python
import logging, re

def verify_and_attach_sources(answer: str, chunks: list[dict]) -> dict:
    fallback = "I cannot answer this based on the provided context."
    cited_nums = [int(m) for m in re.findall(r"\[(\d+)\]", answer)]
    invalid = sorted({n for n in cited_nums if n < 1 or n > len(chunks)})
    valid = list(dict.fromkeys(n for n in cited_nums if 1 <= n <= len(chunks)))

    if answer.strip() != fallback:
        for sent in re.split(r"(?<=[.!?])\s+", answer.strip()):
            if sent and not re.search(r"\[\d+\]", sent):
                logging.warning("Uncited sentence detected: %s", sent)

    cited_chunks = [
        {"id": n, "text": chunks[n - 1]["text"], "source_url": chunks[n - 1]["source_url"]}
        for n in valid
    ]
    return {"answer": answer, "cited_chunks": cited_chunks, "invalid_citations": invalid}
```

---

## 4. `/ask` Endpoint Response Contract

The `/ask` endpoint returns the grounded answer alongside only the passages actually cited by the model, complete with source URLs for UI rendering or audit trails.

```json
{
  "query": "How does RAG store and update world knowledge?",
  "answer": "RAG combines parametric memory in a seq2seq model with non-parametric memory in a dense Wikipedia index [1]. Developers can update world knowledge without retraining by swapping the external document index [2].",
  "cited_chunks": [
    {
      "id": 1,
      "text": "RAG models combine a pre-trained parametric seq2seq generator with a non-parametric dense vector index of Wikipedia.",
      "source_url": "https://arxiv.org/abs/2005.11401"
    },
    {
      "id": 2,
      "text": "Non-parametric memory can be replaced to update the model's knowledge as the world changes.",
      "source_url": "https://arxiv.org/abs/2005.11401"
    }
  ],
  "invalid_citations": []
}
```

---

## 5. Session Completion Checklist

- [x] Read the introduction of [arXiv:2005.11401](https://arxiv.org/abs/2005.11401) and summarize parametric vs. non-parametric memory and provenance.
- [x] Write a strict context-only prompt enforcing `[n]` inline citations and an explicit refusal fallback.
- [x] Implement post-generation checks for out-of-bounds `[n]` citations and log uncited sentences.
- [x] Return `answer` + `cited_chunks` (with `source_url`) from `/ask`.
```` [0.1.2, 1.2.4, 1.3.4]
• Upgrade the citation verification script to handle edge cases like multi-citation ranges ([1-3]), markdown lists, or abbreviations (e.g., et al.) that trip up simple regex sentence splitters.
• Expand the reading notes with deeper technical details from the RAG paper (such as RAG-Sequence vs. RAG-Token marginalization).