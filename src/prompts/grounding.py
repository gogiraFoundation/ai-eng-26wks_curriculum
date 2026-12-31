# src/prompts/grounding.py
"""Grounded-answering prompt construction for the ``/ask`` endpoint.

Implements the context-only system prompt and numbered-context assembly
described in ``Day 50 — Grounding and Citations`` §4. The contract is:

* Chunks are numbered 1-based in the order supplied. That numbering is
  the *only* mapping between prompt text and citation indices.
* The exact same ``chunks`` sequence must be passed to the citation
  verifier after generation, so ``[n]`` in the answer resolves to
  ``chunks[n - 1]`` without reordering.
* The model returns indices, never source URLs. URLs are attached by
  application code from the retrieved chunk records (§4.2).

Non-goals
---------
This module does not enforce token budgets. Per §4.2, truncation happens
*before* numbering, so the numbering map seen by the model and by the
verifier is identical. Callers must trim chunks and then call
``build_grounded_prompt`` with the trimmed list.

Known limitation
----------------
Chunk text is passed through verbatim. If a retrieved passage contains
literal ``[n]`` markers (for example, a quotation of this document), the
model may reproduce them and the verifier will treat them as citations.
This is documented behaviour, not a bug; mitigation belongs in the
retriever or a pre-processing step, not here.
"""

from __future__ import annotations

import logging
from typing import Any, Mapping, Sequence

logger = logging.getLogger(__name__)

__all__ = [
    "FALLBACK",
    "build_grounded_prompt",
    "system_prompt",
]

#: Exact refusal string returned when the context is insufficient.
#:
#: This constant is the single source of truth for the refusal. The
#: citation verifier (``verify_and_attach_sources``) compares the
#: stripped answer against this value, so both modules must import it
#: from here rather than redeclaring it.
FALLBACK = "I cannot answer this based on the provided context."

_SYSTEM_PROMPT_TEMPLATE = """You are a grounded question-answering assistant.

Answer the user's question using ONLY the numbered context passages \
provided in the Context section of the user message.

Rules:
1. Do not use outside knowledge, assumptions, or unsupported extrapolations.
2. Every factual claim must be supported by one or more supplied passages.
3. Put the supporting passage number in square brackets at the end of the sentence or claim, for example [1] or [1][2].
4. You may cite only passage numbers that appear in the supplied context.
5. Do not invent sources, URLs, passage numbers, quotations, or facts.
6. Do not output source URLs. Cite only by passage number.
7. If the context does not contain enough information to answer the question, reply with exactly this string and nothing else: "{fallback}"
8. If only part of the question can be answered, state only the supported part and make the limitation clear, with citations.
9. Keep citations adjacent to the claims they support.
10. Do not add a citation unless the cited passage actually supports the claim."""


def system_prompt(fallback: str = FALLBACK) -> str:
    """Return the context-only system prompt with ``fallback`` inlined.

    Exposed as a function rather than a module-level constant so a change
    to ``FALLBACK`` cannot leave a stale copy in the prompt, and so the
    fallback is quoted on a single line (whitespace-safe for the verifier
    comparison).
    """
    return _SYSTEM_PROMPT_TEMPLATE.format(fallback=fallback)


def build_grounded_prompt(
    query: str,
    chunks: Sequence[Mapping[str, Any]],
) -> tuple[str, str]:
    """Build ``(system_prompt, user_prompt)`` for grounded generation.

    Parameters
    ----------
    query:
        The user's question. Surrounding whitespace is stripped.
    chunks:
        Retrieved chunk records in the order they should be numbered.
        Each record must have a ``"text"`` key (string). ``"source_url"``
        and other keys are ignored here; the verifier attaches them
        after generation. Index ``n`` in the prompt corresponds to
        ``chunks[n - 1]``.

    Returns
    -------
    tuple[str, str]
        ``(system_prompt, user_prompt)``. The user prompt contains a
        ``Context:`` block of numbered passages followed by the
        ``Question:`` block.

    Notes
    -----
    * Callers must pass the *same* ``chunks`` sequence to
      ``verify_and_attach_sources``. Reordering or truncating between
      this call and verification will misalign citation indices.
    * An empty ``chunks`` sequence produces a placeholder context block.
      Combined with rule 7, the model should return ``FALLBACK``; the
      verifier does not fabricate citations for that case.
    * Chunk text is stripped of leading and trailing whitespace so
      numbering lines up consistently across models.
    """
    numbered_blocks: list[str] = []

    for idx, chunk in enumerate(chunks, start=1):
        text = chunk.get("text")
        if not isinstance(text, str):
            logger.warning(
                "Chunk %s has missing or non-string 'text'; "
                "rendering empty passage",
                idx,
            )
            text = ""
        numbered_blocks.append(f"[{idx}] {text.strip()}")

    if numbered_blocks:
        context_block = "\n\n".join(numbered_blocks)
    else:
        context_block = "(No context passages retrieved.)"

    user_prompt = (
        f"Context:\n{context_block}\n\nQuestion:\n{query.strip()}"
    )

    logger.debug(
        "Built grounded prompt: chunk_count=%s query_chars=%s",
        len(numbered_blocks),
        len(query.strip()),
    )

    return system_prompt(), user_prompt