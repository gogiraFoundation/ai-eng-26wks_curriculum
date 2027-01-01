# src/app/ask.py
"""``/ask`` route: grounded, citation-validated question answering.

Implements the endpoint flow from ``Day 50 — Grounding and Citations``
§7.3, extended with the Day 51 two-stage abstain gate:

    query -> retrieve -> [score gate] -> number -> prompt -> generate -> verify -> respond

Abstain paths
-------------
Three paths can return the exact fallback string. They are logged under
distinct event names so the Day 51 eval can attribute abstains to the
right stage:

``ask_request_empty_retrieval``
    Retriever returned zero chunks. Stage 1a — nothing to answer from.

``ask_request_below_threshold``
    Retriever returned chunks, but none passed the score gate
    (``score >= MIN_RETRIEVAL_SCORE`` OR ``bm25_hit``). Stage 1b —
    something was retrieved but it wasn't close enough.

``ask_request_complete`` with ``cited_chunk_count: 0``
    Chunks passed the gate, the LLM was called, and the model chose to
    emit ``FALLBACK``. Stage 2 — the model refused despite topically
    close context.

Trust boundaries (Day 50 §7.4):

* The model returns ``[n]`` indices. ``source_url`` is attached by the
  verifier from the retrieved chunk records, never from the answer.
* The same ordered ``chunks`` sequence is passed to prompt construction
  and to the verifier.
* Invalid and malformed citations are diagnostics only.

Policy
------
``warn`` mode: answers with diagnostics are returned with warnings. A
stricter deployment can flip to regenerate or reject once that policy is
implemented and tested.
"""

from __future__ import annotations

import logging
import os
import uuid
from typing import Annotated, Any, Mapping, Protocol, Sequence

from fastapi import APIRouter, Depends, Response as FastAPIResponse

from src.gateway.citations import verify_and_attach_sources
from src.prompts.grounding import FALLBACK, build_grounded_prompt
from src.schemas.ask import AskRequest, AskResponse

logger = logging.getLogger(__name__)

router = APIRouter()


# ---------------------------------------------------------------------------
# Day 51 configuration
# ---------------------------------------------------------------------------

#: Minimum dense cosine similarity for a chunk to pass the retrieval gate.
#:
#: Read once at import. Provisional default — calibrate empirically from
#: the 104-query answerable set (5th percentile of ``top_score``). See
#: Day 51 lab log: run with ``MIN_RETRIEVAL_SCORE=0.0`` to capture the
#: distribution, then set the constant to ``p5``.
#:
#: A chunk passes if ``score >= MIN_RETRIEVAL_SCORE`` OR ``bm25_hit`` is
#: true. The BM25 OR-branch protects ``exact_id`` queries (invoice
#: numbers, lot IDs) where cosine similarity is naturally low but the
#: lexical match is strong.
MIN_RETRIEVAL_SCORE = float(os.getenv("MIN_RETRIEVAL_SCORE", "0.45"))


# ---------------------------------------------------------------------------
# Dependency protocols
# ---------------------------------------------------------------------------


class Retriever(Protocol):
    """Returns retrieved chunk records in deterministic rank order.

    Records must include ``text`` and ``source_url`` (Day 50 contract)
    and, for Day 51, ``score`` (cosine similarity in [0, 1]) and
    ``bm25_hit`` (bool). See ``src/app/deps.py`` for the concrete shape.
    """

    async def retrieve(
        self, query: str, *, top_k: int
    ) -> Sequence[Mapping[str, Any]]:
        ...


class LLMClient(Protocol):
    """Generates text from a system prompt and a user prompt."""

    async def generate(
        self, *, system_prompt: str, user_prompt: str
    ) -> str:
        ...


def get_retriever() -> Retriever:  # pragma: no cover - wired in deps
    raise NotImplementedError("Override get_retriever via dependency_overrides")


def get_llm_client() -> LLMClient:  # pragma: no cover - wired in deps
    raise NotImplementedError("Override get_llm_client via dependency_overrides")


RetrieverDep = Annotated[Retriever, Depends(get_retriever)]
LLMClientDep = Annotated[LLMClient, Depends(get_llm_client)]


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------


def _apply_score_gate(
    chunks: Sequence[Mapping[str, Any]],
    min_score: float,
) -> tuple[list[Mapping[str, Any]], float]:
    """Filter chunks by the Day 51 retrieval gate.

    A chunk passes if its dense cosine similarity meets ``min_score`` **or**
    it was a BM25 hit. Returns ``(passing_chunks, top_score)`` where
    ``top_score`` is the highest cosine similarity across the *input*
    chunks (logged for threshold calibration, regardless of pass/fail).

    The ``bm25_hit`` OR-branch exists so ``exact_id`` queries (invoice
    numbers, lot codes, alarm names) survive even when cosine similarity
    is below the threshold — their lexical match is the signal.

    Empty input returns ``([], 0.0)``. Callers should check for empty
    retrieval before calling this (stage 1a is a distinct event from 1b).

    ``score`` is read defensively: a missing key or a ``None`` value is
    treated as 0.0 so the gate never raises on a malformed record.
    """
    if not chunks:
        return [], 0.0

    top_score = max((c.get("score") or 0.0) for c in chunks)
    passing = [
        c for c in chunks
        if (c.get("score") or 0.0) >= min_score or c.get("bm25_hit")
    ]
    return passing, top_score


def _normalise_chunks(
    raw: Sequence[Mapping[str, Any]],
) -> list[dict[str, Any]]:
    """Coerce retrieved records into the ``{"text", "source_url"}`` shape.

    The verifier and prompt builder both rely on this shape. Malformed
    records are replaced with an empty-text placeholder so numbering and
    index alignment are preserved.

    NOTE: this function **drops** the Day 51 score fields
    (``score``, ``bm25_hit``, ``rrf_score``). The score gate must run
    before this function. See ``ask_endpoint``.
    """
    chunks: list[dict[str, Any]] = []
    for i, item in enumerate(raw, start=1):
        text = item.get("text") if isinstance(item, Mapping) else None
        url = item.get("source_url") if isinstance(item, Mapping) else None
        if not isinstance(text, str):
            logger.warning(
                "Chunk %s has missing or non-string 'text'; "
                "substituting empty passage",
                i,
            )
            text = ""
        chunks.append({
            "text": text,
            "source_url": url if isinstance(url, str) else None,
        })
    return chunks


def _refusal_response(query: str) -> AskResponse:
    """Response for any abstain path (empty retrieval, gate, or model fallback)."""
    return AskResponse(
        query=query,
        answer=FALLBACK,
        cited_chunks=[],
        invalid_citations=[],
        malformed_citations=[],
        uncited_claims=[],
        source_url_missing_count=0,
    )


# ---------------------------------------------------------------------------
# Route
# ---------------------------------------------------------------------------


@router.post("/ask", response_model=AskResponse)
async def ask_endpoint(
    payload: AskRequest,
    retriever: RetrieverDep,
    llm_client: LLMClientDep,
    response: FastAPIResponse,
) -> AskResponse:
    """Answer ``payload.query`` using retrieved context and inline citations.

    Steps
    -----
    1. Retrieve ``payload.top_k`` chunks in deterministic order.
    2a. Empty retrieval → log ``ask_request_empty_retrieval``, return
        fallback. No model call.
    2b. Score gate → filter chunks by ``MIN_RETRIEVAL_SCORE`` OR
        ``bm25_hit``. If nothing passes, log
        ``ask_request_below_threshold``, return fallback. No model call.
    3. Number the passing chunks 1-based and build the context-only prompt.
    4. Generate the answer.
    5. Validate citation syntax/bounds, audit uncited claims, attach chunks.
    6. Return the answer, cited chunks, and diagnostics.

    A ``request_id`` is generated per call and included in every log
    record. It is not part of ``AskResponse``; correlate via logs.
    """
    request_id = str(uuid.uuid4())
    response.headers["X-Request-ID"] = request_id
    logger.info(
        "ask_request_start",
        extra={
            "request_id": request_id,
            "top_k": payload.top_k,
            "query_chars": len(payload.query),
            "min_retrieval_score": MIN_RETRIEVAL_SCORE,
        },
    )

    # 1. Retrieve.
    try:
        raw_chunks = await retriever.retrieve(
            payload.query, top_k=payload.top_k
        )
    except Exception:
        logger.exception(
            "retriever_failed", extra={"request_id": request_id}
        )
        raise

    # 2a. Empty retrieval — stage 1a. No model call.
    if not raw_chunks:
        logger.info(
            "ask_request_empty_retrieval",
            extra={"request_id": request_id, "validation_passed": True},
        )
        return _refusal_response(payload.query)

    # 2b. Score gate — stage 1b. Filter before normalisation so the
    #     score fields are still present.
    passing, top_score = _apply_score_gate(
        raw_chunks, MIN_RETRIEVAL_SCORE
    )
    if not passing:
        logger.info(
            "ask_request_below_threshold",
            extra={
                "request_id": request_id,
                "retrieved_count": len(raw_chunks),
                "top_score": top_score,
                "threshold": MIN_RETRIEVAL_SCORE,
                "validation_passed": True,
            },
        )
        return _refusal_response(payload.query)

    # 3. Normalise passing chunks (drops score fields) and number 1-based.
    chunks = _normalise_chunks(passing)
    system_prompt, user_prompt = build_grounded_prompt(
        payload.query, chunks
    )

    # 4. Generate.
    try:
        raw_answer = await llm_client.generate(
            system_prompt=system_prompt,
            user_prompt=user_prompt,
        )
    except Exception:
        logger.exception(
            "llm_generation_failed", extra={"request_id": request_id}
        )
        raise

    # 5. Validate and attach trusted sources.
    verified = verify_and_attach_sources(
        answer=raw_answer,
        chunks=chunks,
        request_id=request_id,
    )

    # 6. Build response — AskResponse's model_validator enforces citation
    #    invariants. Violations are verifier bugs, not user errors.
    response = AskResponse(query=payload.query, **verified)

    logger.info(
        "ask_request_complete",
        extra={
            "request_id": request_id,
            "top_score": top_score,
            "threshold": MIN_RETRIEVAL_SCORE,
            "passed_gate_count": len(passing),
            "retrieved_count": len(raw_chunks),
            "cited_chunk_count": len(response.cited_chunks),
            "uncited_claim_count": len(response.uncited_claims),
            "invalid_citation_count": len(response.invalid_citations),
            "malformed_citation_count": len(response.malformed_citations),
        },
    )
    return response