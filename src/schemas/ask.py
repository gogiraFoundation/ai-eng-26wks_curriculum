# src/schemas/ask.py
"""Request and response schemas for the ``/ask`` endpoint.

This module is the wire contract between the grounded-answering route and
its clients. It encodes the Day 50 provenance rules:

* The model returns ``[n]`` citation indices, never URLs.
* The application resolves each index to a trusted chunk record and its
  ``source_url`` before the response is serialised.
* Out-of-range and malformed citations are reported as diagnostics and are
  never used to select chunks.

See ``Day 50 — Grounding and Citations`` §7 for the response contract and
§6 for the distinction between syntactic citation validation (enforced
here) and semantic evidence support (out of scope for this module).

Trust boundaries
----------------
The schema can only assert *structural* invariants (uniqueness, ordering,
disjointness of valid and invalid indices). It cannot verify that a cited
chunk semantically supports the sentence that cites it. That check belongs
to a separate evaluation stage.
"""

from __future__ import annotations

from pydantic import (
    BaseModel,
    ConfigDict,
    Field,
    field_validator,
    model_validator,
)

__all__ = [
    "AskRequest",
    "AskResponse",
    "CitedChunk",
    "MalformedCitation",
]

#: Default number of retrieved chunks supplied to the generator.
DEFAULT_TOP_K = 5

#: Hard upper bound on ``top_k`` accepted from a client.
MAX_TOP_K = 20


# ---------------------------------------------------------------------------
# Request
# ---------------------------------------------------------------------------


class AskRequest(BaseModel):
    """Incoming ``/ask`` payload.

    Attributes
    ----------
    query:
        The user's question. Leading and trailing whitespace is stripped
        during validation; a whitespace-only query is rejected.
    top_k:
        Number of retrieved chunks to feed the generator as numbered
        context passages. The value is passed unchanged to the retriever;
        it must satisfy ``1 <= top_k <= MAX_TOP_K``.
    """

    model_config = ConfigDict(
        json_schema_extra={
            "example": {
                "query": "How does RAG store and update world knowledge?",
                "top_k": 5,
            }
        }
    )

    query: str = Field(
        ...,
        min_length=1,
        description=(
            "User question. Whitespace is stripped; blank queries are "
            "rejected by the validator below."
        ),
    )
    top_k: int = Field(
        default=DEFAULT_TOP_K,
        ge=1,
        le=MAX_TOP_K,
        description=(
            "Number of top-ranked retrieved chunks to include as numbered "
            "context passages. Must be between 1 and "
            f"{MAX_TOP_K} inclusive."
        ),
    )

    @field_validator("query")
    @classmethod
    def _strip_query(cls, v: str) -> str:
        """Normalise and reject blank queries.

        Pydantic's ``min_length=1`` runs before this validator and only
        catches the empty string. This validator additionally rejects
        whitespace-only input such as ``"   "``.
        """
        v = v.strip()
        if not v:
            raise ValueError("query must not be blank")
        return v


# ---------------------------------------------------------------------------
# Response
# ---------------------------------------------------------------------------


class CitedChunk(BaseModel):
    """A retrieved context passage that the generated answer actually cites.

    Only chunks whose ``id`` appeared as a well-formed, in-bounds ``[n]``
    marker in the answer are included, in first-appearance order. The
    ``text`` and ``source_url`` fields are populated by application code
    from the original retrieved chunk record; they are never trusted to
    come from the model.

    Attributes
    ----------
    id:
        1-based context index used in the prompt and in the answer's
        ``[n]`` markers. Matches the numbering assigned during prompt
        assembly (§4.2).
    text:
        Original retrieved chunk text, verbatim.
    source_url:
        Trusted source URL stored with the chunk, or ``None`` if the
        retrieved record had no URL. Presence of a URL is not guaranteed;
        see ``source_url_missing_count`` on ``AskResponse``.
    """

    model_config = ConfigDict(
        json_schema_extra={
            "example": {
                "id": 1,
                "text": (
                    "RAG models combine a pre-trained parametric seq2seq "
                    "generator with a non-parametric dense vector index."
                ),
                "source_url": "https://arxiv.org/abs/2005.11401",
            }
        }
    )

    id: int = Field(
        ...,
        ge=1,
        description=(
            "1-based context index used in the generation prompt and in "
            "the answer's inline [n] citation markers."
        ),
    )
    text: str = Field(
        ...,
        description="Original retrieved chunk text, verbatim.",
    )
    source_url: str | None = Field(
        default=None,
        description=(
            "Trusted source URL stored with the retrieved chunk. Null when "
            "the chunk record had no URL; never synthesised by the model."
        ),
    )


class MalformedCitation(BaseModel):
    """A citation marker that could not be accepted safely.

    Malformed markers are reported for diagnostics and are *never*
    expanded into indices or used to attach chunks. A marker can be
    malformed because its range is descending (``[3-1]``), because it has
    more than one hyphen (``[1-3-5]``), or because a part is not numeric.

    Attributes
    ----------
    marker:
        The full bracketed marker as it appeared in the answer, e.g.
        ``"[1, 3-1]"``.
    part:
        The specific comma-separated part that failed, e.g. ``"3-1"``.
        ``None`` when the whole body is malformed rather than one part.
    reason:
        Short machine-readable reason. Current values include
        ``"malformed range"``, ``"descending citation range"``, and
        ``"non-numeric index"``.
    start:
        Character offset of the marker in the answer string. Always
        non-negative; useful for highlighting in the client.
    """

    model_config = ConfigDict(
        json_schema_extra={
            "example": {
                "marker": "[3-1]",
                "part": "3-1",
                "reason": "descending citation range",
                "start": 8,
            }
        }
    )

    marker: str = Field(
        ...,
        description="Full bracketed marker as it appeared in the answer.",
    )
    part: str | None = Field(
        default=None,
        description=(
            "Offending comma-separated part, or null when the whole "
            "marker body is malformed."
        ),
    )
    reason: str = Field(
        ...,
        description=(
            "Machine-readable failure reason, e.g. 'descending citation "
            "range' or 'non-numeric index'."
        ),
    )
    start: int = Field(
        ...,
        ge=0,
        description="Character offset of the marker in the answer string.",
    )


class AskResponse(BaseModel):
    """``/ask`` response payload.

    Carries the grounded answer, the chunks it actually cited, and
    diagnostics for any validation problems found after generation. The
    full contract is defined in Day 50 §7.

    Invariants enforced by the ``_citation_invariants`` validator:

    * ``invalid_citations`` is sorted and unique.
    * ``cited_chunks`` ids are unique.
    * ``cited_chunks`` ids and ``invalid_citations`` are disjoint.
    * ``source_url_missing_count`` is non-negative.

    Note that ``cited_chunks`` ids are *not* required to be ascending;
    they are emitted in first-appearance order, which can differ from
    ascending when a later citation appears before an earlier one.

    Attributes
    ----------
    query:
        The user query echoed back. This is the stripped form produced by
        ``AskRequest``, not the raw HTTP body.
    answer:
        Generated answer text including inline ``[n]`` markers, or the
        exact insufficient-context fallback string. Never empty.
    cited_chunks:
        Unique valid cited chunks in first-appearance order. Empty when
        the answer is the exact fallback.
    invalid_citations:
        Sorted, unique out-of-range indices found in the answer. May
        include ``0`` for a ``[0]`` marker; is never empty for a malformed
        marker that parsed as an integer.
    malformed_citations:
        Markers that could not be expanded safely. Never used to attach
        chunks.
    uncited_claims:
        Prose sentences and Markdown list items that contained no
        recognised citation marker. Heuristic; see Day 50 §5.3.
    source_url_missing_count:
        Number of cited chunks whose stored ``source_url`` was missing or
        not a usable ``http(s)`` URL. Counted for monitoring (§9); does
        not remove the chunk from ``cited_chunks``.
    """

    model_config = ConfigDict(
        json_schema_extra={
            "example": {
                "query": "How does RAG store and update world knowledge?",
                "answer": (
                    "RAG combines a parametric sequence-to-sequence "
                    "generator with a non-parametric dense passage index "
                    "[1]. The external index can be replaced to update the "
                    "system's available knowledge without retraining the "
                    "generator [2]."
                ),
                "cited_chunks": [
                    {
                        "id": 1,
                        "text": (
                            "RAG models combine a pre-trained parametric "
                            "seq2seq generator with a non-parametric dense "
                            "vector index."
                        ),
                        "source_url": "https://arxiv.org/abs/2005.11401",
                    },
                    {
                        "id": 2,
                        "text": (
                            "The non-parametric memory can be replaced to "
                            "update the model's knowledge as the world "
                            "changes."
                        ),
                        "source_url": "https://arxiv.org/abs/2005.11401",
                    },
                ],
                "invalid_citations": [],
                "malformed_citations": [],
                "uncited_claims": [],
                "source_url_missing_count": 0,
            }
        }
    )

    query: str = Field(
        ...,
        description="Original user query, stripped of surrounding whitespace.",
    )
    answer: str = Field(
        ...,
        min_length=1,
        description=(
            "Generated answer with inline [n] citation markers, or the "
            "exact insufficient-context fallback string."
        ),
    )
    cited_chunks: list[CitedChunk] = Field(
        default_factory=list,
        description=(
            "Unique valid cited chunks in first-appearance order. Empty "
            "when the answer is the exact fallback."
        ),
    )
    invalid_citations: list[int] = Field(
        default_factory=list,
        description=(
            "Sorted, unique out-of-range citation indices. May include 0."
        ),
    )
    malformed_citations: list[MalformedCitation] = Field(
        default_factory=list,
        description=(
            "Citation markers that could not be accepted safely. Never "
            "used to attach chunks."
        ),
    )
    uncited_claims: list[str] = Field(
        default_factory=list,
        description=(
            "Heuristically audited answer units with no citation marker."
        ),
    )
    source_url_missing_count: int = Field(
        default=0,
        ge=0,
        description=(
            "Number of cited chunks without a usable http(s) source URL."
        ),
    )

    @model_validator(mode="after")
    def _citation_invariants(self) -> "AskResponse":
        """Assert structural provenance invariants.

        These mirror guarantees made by the citation verifier
        (``verify_and_attach_sources``). Re-asserting them at the schema
        boundary catches refactors that would otherwise silently weaken
        the trust boundary.
        """
        if self.invalid_citations != sorted(set(self.invalid_citations)):
            raise ValueError(
                "invalid_citations must be sorted and unique"
            )

        cited_ids = [chunk.id for chunk in self.cited_chunks]
        if len(cited_ids) != len(set(cited_ids)):
            raise ValueError("cited_chunks ids must be unique")

        overlap = set(cited_ids) & set(self.invalid_citations)
        if overlap:
            raise ValueError(
                "cited_chunks ids overlap invalid_citations: "
                f"{sorted(overlap)}"
            )

        return self