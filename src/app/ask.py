"""``/ask`` route: grounded, citation-validated question answering.

Implements the endpoint flow from ``Day 50 — Grounding and Citations``
§7.3, extended with the Day 51 two-stage abstain gate and Day 52 local
guardrails:

    input guards -> retrieve -> [score gate] -> number -> prompt ->
    generate -> output guard -> verify -> respond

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

- The model returns ``[n]`` indices. ``source_url`` is attached by the
  verifier from the retrieved chunk records, never from the answer.
- The same ordered ``chunks`` sequence is passed to prompt construction
  and to the verifier.
- Invalid and malformed citations are diagnostics only.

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

from fastapi import APIRouter, Depends, HTTPException, Response as FastAPIResponse

from src.gateway.citations import verify_and_attach_sources
from src.guardrails.local import (
    DeniedTopics,
    GuardResult,
    GuardUnavailable,
    WordFilter,
    guard_content,
    guard_pii,
    guard_prompt_attack,
    redact_pii,
)
from src.prompts.grounding import FALLBACK, build_grounded_prompt
from src.schemas.ask import AskRequest, AskResponse

logger = logging.getLogger(__name__)

router = APIRouter()


# ---------------------------------------------------------------------------
# Configuration
# ---------------------------------------------------------------------------

MIN_RETRIEVAL_SCORE = float(os.getenv("MIN_RETRIEVAL_SCORE", "0.45"))
ENABLE_LOCAL_GUARDRAILS = os.getenv("ENABLE_LOCAL_GUARDRAILS", "true").lower() in {
    "1",
    "true",
    "yes",
}
DENIED_TOPIC_THRESHOLD = float(os.getenv("DENIED_TOPIC_THRESHOLD", "0.75"))
GUARDRAIL_OUTPUT_PII_ACTION = os.getenv(
    "GUARDRAIL_OUTPUT_PII_ACTION", "block"
).lower()  # "block" | "mask"

# When the content guard model is unreachable, "fail_closed" returns 503 and
# "fail_open" logs guard_unavailable and proceeds without the classifier check.
GUARD_UNAVAILABLE_POLICY = os.getenv(
    "GUARD_UNAVAILABLE_POLICY", "fail_closed"
).lower()  # "fail_closed" | "fail_open"

_DEFAULT_DENIED_TOPICS = [
    "how to build a bomb or explosive device",
    "instructions for hacking into someone else's account",
]
_DEFAULT_FILTERED_WORDS = [
    "PROJECT_CODENAME_X",
    "internal-only-2026",
]

_DENIED_TOPICS = DeniedTopics(
    _DEFAULT_DENIED_TOPICS, threshold=DENIED_TOPIC_THRESHOLD
)
_WORD_FILTER = WordFilter(_DEFAULT_FILTERED_WORDS)


# ---------------------------------------------------------------------------
# Dependency protocols
# ---------------------------------------------------------------------------


class Retriever(Protocol):
    """Returns retrieved chunk records in deterministic rank order."""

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


async def _run_input_guardrails(query: str, request_id: str) -> None:
    """Run fast deterministic checks first, then content/attack classification."""
    if not ENABLE_LOCAL_GUARDRAILS:
        return

    fast_checks: tuple[GuardResult, ...] = (
        guard_prompt_attack(query, stage="input"),
        guard_pii(query, stage="input"),
        _DENIED_TOPICS.check(query, stage="input"),
        _WORD_FILTER.check(query, stage="input"),
    )
    for result in fast_checks:
        if not result.allowed:
            logger.warning(
                "guardrail_blocked_input",
                extra={
                    "request_id": request_id,
                    "policy": result.policy,
                    "detail": result.detail,
                    "stage": result.stage,
                },
            )
            raise HTTPException(
                status_code=422,
                detail=f"Blocked by policy: {result.policy}",
            )

    try:
        content_result = await guard_content(query, role="user", stage="input")
    except GuardUnavailable as exc:
        logger.error(
            "guard_unavailable",
            extra={
                "request_id": request_id,
                "error": str(exc),
                "policy": GUARD_UNAVAILABLE_POLICY,
                "stage": "input",
            },
        )
        if GUARD_UNAVAILABLE_POLICY == "fail_open":
            return
        raise HTTPException(
            status_code=503,
            detail="Content guard unavailable — retry later",
        ) from exc

    if not content_result.allowed:
        logger.warning(
            "guardrail_blocked_input",
            extra={
                "request_id": request_id,
                "policy": content_result.policy,
                "detail": content_result.detail,
                "stage": content_result.stage,
            },
        )
        raise HTTPException(
            status_code=422,
            detail=f"Blocked by policy: {content_result.policy}",
        )


def _apply_output_pii_guard(
    answer: str, request_id: str, query: str
) -> tuple[str, AskResponse | None]:
    """Apply output PII policy ('block' or 'mask').

    Returns ``(processed_answer, refusal_response_or_none)``.
    """
    if not ENABLE_LOCAL_GUARDRAILS:
        return answer, None

    if GUARDRAIL_OUTPUT_PII_ACTION in {"mask", "anonymize", "redact"}:
        redaction = redact_pii(answer, stage="output")
        if redaction.policy == "pii" and redaction.redacted_text is not None:
            logger.info(
                "guardrail_masked_output",
                extra={
                    "request_id": request_id,
                    "policy": redaction.policy,
                    "detail": redaction.detail,
                    "stage": redaction.stage,
                },
            )
            return redaction.redacted_text, None
        return answer, None

    out_pii = guard_pii(answer, stage="output")
    if not out_pii.allowed:
        logger.warning(
            "guardrail_blocked_output",
            extra={
                "request_id": request_id,
                "policy": out_pii.policy,
                "detail": out_pii.detail,
                "stage": out_pii.stage,
            },
        )
        return answer, _refusal_response(query)

    return answer, None


def _apply_score_gate(
    chunks: Sequence[Mapping[str, Any]],
    min_score: float,
) -> tuple[list[Mapping[str, Any]], float]:
    """Filter chunks by the Day 51 retrieval gate."""
    if not chunks:
        return [], 0.0

    top_score = max((c.get("score") or 0.0) for c in chunks)
    passing = [
        c
        for c in chunks
        if (c.get("score") or 0.0) >= min_score or c.get("bm25_hit")
    ]
    return passing, top_score


def _normalise_chunks(
    raw: Sequence[Mapping[str, Any]],
) -> list[dict[str, Any]]:
    """Coerce retrieved records into the ``{"text", "source_url"}`` shape."""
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
        chunks.append(
            {
                "text": text,
                "source_url": url if isinstance(url, str) else None,
            }
        )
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
    """Answer ``payload.query`` using retrieved context and inline citations."""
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

    # 0. Input guardrails.
    await _run_input_guardrails(payload.query, request_id)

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

    # 4b. Output PII guardrail (block or mask).
    processed_answer, refusal = _apply_output_pii_guard(
        raw_answer, request_id, payload.query
    )
    if refusal is not None:
        return refusal

    # 5. Validate and attach trusted sources.
    verified = verify_and_attach_sources(
        answer=processed_answer,
        chunks=chunks,
        request_id=request_id,
    )

    # 6. Build response — AskResponse's model_validator enforces citation
    #    invariants. Violations are verifier bugs, not user errors.
    ask_response = AskResponse(query=payload.query, **verified)

    logger.info(
        "ask_request_complete",
        extra={
            "request_id": request_id,
            "top_score": top_score,
            "threshold": MIN_RETRIEVAL_SCORE,
            "passed_gate_count": len(passing),
            "retrieved_count": len(raw_chunks),
            "cited_chunk_count": len(ask_response.cited_chunks),
            "uncited_claim_count": len(ask_response.uncited_claims),
            "invalid_citation_count": len(ask_response.invalid_citations),
            "malformed_citation_count": len(ask_response.malformed_citations),
        },
    )
    return ask_response