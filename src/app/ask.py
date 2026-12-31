# src/app/ask.py
"""``/ask`` route: grounded, citation-validated question answering.

Implements the endpoint flow from ``Day 50 — Grounding and Citations``
§7.3:

    query -> retrieve -> number -> prompt -> generate -> verify -> respond

Trust boundaries (see §7.4):

* The model returns ``[n]`` indices. ``source_url`` is attached by the
  verifier from the retrieved chunk records, never from the answer.
* The same ordered ``chunks`` sequence is passed to prompt construction
  and to the verifier; any reordering between those calls would misalign
  citation indices.
* Invalid and malformed citations are diagnostics only and are never
  used to select chunks.

This route uses the default ``warn`` policy: answers with diagnostics are
returned with warnings. A stricter deployment can flip to regenerate or
reject once that policy is implemented and tested.
"""

from __future__ import annotations

import logging
import uuid
from typing import Annotated, Any, Mapping, Protocol, Sequence

from fastapi import APIRouter, Depends

from src.gateway.citations import verify_and_attach_sources
from src.prompts.grounding import FALLBACK, build_grounded_prompt
from src.schemas.ask import AskRequest, AskResponse

logger = logging.getLogger(__name__)

router = APIRouter()


# ---------------------------------------------------------------------------
# Dependency protocols
#
# Replace the concrete implementations in ``src/app/deps.py``. The route
# depends on these protocols, not on concrete classes, so tests can inject
# fakes without patching.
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


def _normalise_chunks(
    raw: Sequence[Mapping[str, Any]],
) -> list[dict[str, Any]]:
    """Coerce retrieved records into the ``{"text", "source_url"}`` shape.

    The verifier and prompt builder both rely on this shape. Malformed
    records are replaced with an empty-text placeholder so numbering and
    index alignment are preserved; the placeholder will be flagged as a
    missing-URL chunk at attach time.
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
    """Response for the insufficient-context case."""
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
) -> AskResponse:
    """Answer ``payload.query`` using retrieved context and inline citations.

    Steps
    -----
    1. Retrieve ``payload.top_k`` chunks in deterministic order.
    2. If retrieval returned nothing, return the exact refusal string with
       no citations. No model call is made.
    3. Number the chunks 1-based and build the context-only prompt.
    4. Generate the answer.
    5. Validate citation syntax/bounds, audit uncited claims, and attach
       only the chunks actually cited.
    6. Return the answer, cited chunks, and diagnostics.

    A ``request_id`` is generated per call and included in every log
    record. It is not part of ``AskResponse``; correlate via logs.
    """
    request_id = str(uuid.uuid4())
    logger.info(
        "ask_request_start",
        extra={
            "request_id": request_id,
            "top_k": payload.top_k,
            "query_chars": len(payload.query),
        },
    )

    # 1. Retrieve. Normalise before numbering so prompt and verifier see
    #    the same shape and order.
    try:
        raw_chunks = await retriever.retrieve(
            payload.query, top_k=payload.top_k
        )
    except Exception:
        logger.exception(
            "retriever_failed", extra={"request_id": request_id}
        )
        raise

    chunks = _normalise_chunks(raw_chunks)

    # 2. Insufficient-context short-circuit: no model call, no citations.
    if not chunks:
        logger.info(
            "ask_request_empty_retrieval",
            extra={"request_id": request_id, "validation_passed": True},
        )
        return _refusal_response(payload.query)

    # Note (§4.2): token-budget truncation, if any, must happen here —
    # before numbering — so the numbering map is identical for prompt
    # assembly and citation validation. This route assumes the retriever
    # has already applied its budget.

    # 3. Number chunks and assemble the context-only prompt. Pass the
    #    exact `chunks` list to the verifier in step 5.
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

    # 5. Validate and attach trusted sources. The verifier returns a dict
    #    whose keys align with AskResponse fields (excluding `query`).
    verified = verify_and_attach_sources(
        answer=raw_answer,
        chunks=chunks,
        request_id=request_id,
    )

    # 6. Build the response. AskResponse's model_validator enforces the
    #    citation invariants (sorted/unique invalid, unique cited ids,
    #    disjoint invalid vs cited). A violation here is a verifier bug,
    #    not a user error; let it propagate and rely on the exception
    #    handler.
    response = AskResponse(query=payload.query, **verified)

    logger.info(
        "ask_request_complete",
        extra={
            "request_id": request_id,
            "cited_chunk_count": len(response.cited_chunks),
            "uncited_claim_count": len(response.uncited_claims),
            "invalid_citation_count": len(response.invalid_citations),
            "malformed_citation_count": len(response.malformed_citations),
        },
    )
    return response