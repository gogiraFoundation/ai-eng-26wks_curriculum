# src/gateway/citations.py
"""Post-generation citation validation and source attachment.

Implements the verifier described in ``Day 50 — Grounding and Citations``
§5 and the response contract in §7.

What this module checks
-----------------------
1. **Syntax**  — recognised ``[n]`` markers, including comma lists and
   numeric ranges.
2. **Bounds**  — every index is between 1 and ``len(chunks)``.
3. **Coverage** — each audited prose unit contains a citation (heuristic).
4. **Source URLs** — each cited chunk has a usable ``http(s)`` URL.

What it does *not* check
------------------------
**Semantic support.** A well-formed, in-bounds ``[2]`` is not proof that
chunk 2 entails the sentence it cites. That requires a separate
claim-to-evidence evaluation stage (§6). This module never claims
otherwise.

Trust boundaries
----------------
* ``invalid_citations`` and ``malformed_citations`` are diagnostics only
  and are never used to index ``chunks``.
* ``source_url`` is attached from the retrieved chunk record, never from
  the answer text.
* Code-fenced regions are ignored for both citation extraction and the
  claim audit, matching the Day 50 test table ("Fenced code → not
  counted as an answer citation").

Validation signals
------------------
Two independent pass/fail booleans are emitted:

``citation_integrity_passed``
    True iff ``invalid_citations``, ``malformed_citations`` and
    ``uncited_claims`` are all empty. This is the **citation-quality**
    signal: did the answer follow the citation protocol?

``validation_passed``
    ``citation_integrity_passed`` AND ``source_url_missing_count == 0``.
    This is the **full provenance** signal: is the answer additionally
    backed by a usable source URL for every cited chunk?

The distinction matters for the Day 51 calibration: the eval corpus in
``eval_recall.py`` has no ``source_url`` metadata, so every answer there
will fail ``validation_passed`` on URLs alone. Filtering the calibration
on ``citation_integrity_passed`` recovers the useful signal.

Logging
-------
Structured diagnostics are emitted on the ``answer_citation_validation``
event. Claim text is truncated to ``_LOG_CLAIM_CHARS`` characters in the
warning log lines; full claim text is returned in the response body for
clients that need it.
"""

from __future__ import annotations

import logging
import re
from typing import Any, Mapping, Sequence
from urllib.parse import urlparse

from src.prompts.grounding import FALLBACK

logger = logging.getLogger(__name__)

__all__ = [
    "CITATION_RE",
    "expand_citation_body",
    "extract_citations",
    "extract_claim_units",
    "mask_code_fences",
    "split_sentences",
    "verify_and_attach_sources",
]

# Accepted examples: [1], [1][2], [1, 2], [1-3], [1, 3-5].
# ASCII digits only for predictable index parsing.
CITATION_RE = re.compile(r"\[([0-9]+(?:\s*(?:,|-)\s*[0-9]+)*)\]")

ABBREVIATIONS = {
    "e.g.", "i.e.", "etc.", "vs.", "mr.", "mrs.", "ms.",
    "dr.", "prof.", "sr.", "jr.", "st.", "no.", "fig.",
    "approx.", "dept.", "inc.", "ltd.", "co.", "u.s.", "u.k.",
    "et al.",
}

_LOG_CLAIM_CHARS = 120


# ---------------------------------------------------------------------------
# Citation parsing
# ---------------------------------------------------------------------------


def expand_citation_body(
    body: str,
) -> tuple[list[int], list[dict[str, str]]]:
    """Expand a citation body like ``'1, 3-5'`` into ``[1, 3, 4, 5]``.

    Returns
    -------
    tuple[list[int], list[dict[str, str]]]
        ``(values, malformed)``. Malformed parts are **not** expanded and
        never contribute to ``values``. Each malformed entry has ``part``
        and ``reason`` keys.
    """
    values: list[int] = []
    malformed: list[dict[str, str]] = []

    for raw_part in re.split(r"\s*,\s*", body.strip()):
        part = raw_part.strip()
        if not part:
            continue

        if "-" in part:
            pieces = re.split(r"\s*-\s*", part)
            if len(pieces) != 2 or not all(p.isdigit() for p in pieces):
                malformed.append({"part": part, "reason": "malformed range"})
                continue
            left, right = int(pieces[0]), int(pieces[1])
            if right < left:
                malformed.append({
                    "part": part,
                    "reason": "descending citation range",
                })
                continue
            values.extend(range(left, right + 1))
        else:
            if not part.isdigit():
                malformed.append({
                    "part": part,
                    "reason": "non-numeric index",
                })
                continue
            values.append(int(part))

    return values, malformed


def extract_citations(
    answer: str,
) -> tuple[list[int], list[dict[str, Any]]]:
    """Return citation indices in appearance order and malformed markers.

    Only well-formed markers contribute to the returned index list.
    Malformed parts are reported with ``marker``, ``part``, ``reason``,
    and ``start`` for diagnostics.
    """
    found: list[int] = []
    malformed: list[dict[str, Any]] = []

    for match in CITATION_RE.finditer(answer):
        values, bad = expand_citation_body(match.group(1))
        found.extend(values)
        for item in bad:
            malformed.append({
                "marker": match.group(0),
                "part": item["part"],
                "reason": item["reason"],
                "start": match.start(),
            })

    return found, malformed


# ---------------------------------------------------------------------------
# Text normalisation
# ---------------------------------------------------------------------------


def mask_code_fences(text: str, *, keep_offsets: bool = False) -> str:
    """Blank out fenced code blocks.

    With ``keep_offsets=True`` the fence is replaced by spaces of the same
    length, so character offsets into the masked text remain valid for
    the original string. That matters because ``extract_citations``
    reports ``start`` offsets relative to the masked text.
    """

    def _repl(match: re.Match[str]) -> str:
        return " " * len(match.group(0)) if keep_offsets else ""

    return re.sub(
        r"(?ms)^[ \t]*(```|~~~).*?^[ \t]*\1[ \t]*$",
        _repl,
        text,
    )


def split_sentences(text: str) -> list[str]:
    """Conservative sentence splitter.

    Protects common abbreviations and decimal points, and splits before a
    citation marker so ``"Claim. [1]"`` yields two units. Heuristic, not
    a linguistic parser.
    """
    protected = text
    for abbreviation in sorted(ABBREVIATIONS, key=len, reverse=True):
        protected = re.sub(
            re.escape(abbreviation),
            abbreviation.replace(".", "<DOT>"),
            protected,
            flags=re.IGNORECASE,
        )

    protected = re.sub(r"(?<=\d)\.(?=\d)", "<DOT>", protected)
    pieces = re.split(
        r"(?<=[.!?])\s+(?=[A-Z0-9(\"'`\[])",
        protected,
    )
    return [
        piece.replace("<DOT>", ".").strip()
        for piece in pieces
        if piece.strip()
    ]


def extract_claim_units(answer: str) -> list[str]:
    """Produce prose sentences and Markdown list items for citation audit.

    Headings, fenced code blocks, horizontal rules, and Markdown table
    header rows are excluded. Table body rows are audited.
    """
    text = mask_code_fences(answer)
    lines = [line.strip() for line in text.splitlines()]
    units: list[str] = []

    for i, line in enumerate(lines):
        if not line or re.match(r"^#{1,6}\s+", line):
            continue

        line = re.sub(r"^(?:[-*+]|\d+[.)])\s+", "", line)
        if re.fullmatch(r"[-*_]{3,}", line):
            continue

        if line.startswith("|"):
            # Separator row: |---|---|
            if re.fullmatch(r"\|?[\s:|-]+\|?", line):
                continue
            # Header row: a table row immediately followed by a separator.
            next_line = lines[i + 1] if i + 1 < len(lines) else ""
            if re.fullmatch(r"\|?[\s:|-]+\|?", next_line):
                continue
            units.append(line)
            continue

        units.extend(split_sentences(line))

    return units


# ---------------------------------------------------------------------------
# Verification and attachment
# ---------------------------------------------------------------------------


def _is_usable_url(url: str | None) -> bool:
    """Return True for an absolute http(s) URL with a non-empty host."""
    if not url:
        return False
    parsed = urlparse(url)
    return parsed.scheme in {"http", "https"} and bool(parsed.netloc)


def _truncate(text: str, limit: int = _LOG_CLAIM_CHARS) -> str:
    return text if len(text) <= limit else text[: limit - 3] + "..."


def verify_and_attach_sources(
    answer: str,
    chunks: Sequence[Mapping[str, Any]],
    request_id: str | None = None,
) -> dict[str, Any]:
    """Validate citations, audit claim coverage, attach trusted chunks.

    Parameters
    ----------
    answer:
        Raw generated answer text.
    chunks:
        Retrieved chunk records in the **same order** passed to
        ``build_grounded_prompt``. Index ``n`` in a ``[n]`` marker maps
        to ``chunks[n - 1]``.
    request_id:
        Optional correlation id included in structured log records.

    Returns
    -------
    dict[str, Any]
        ``answer``, ``cited_chunks``, ``invalid_citations``,
        ``malformed_citations``, ``uncited_claims``, and
        ``source_url_missing_count``. Matches ``AskResponse``.
    """
    cleaned_answer = answer.strip()

    # Exact refusal: no chunks, no diagnostics, no fabrication. Emit the
    # same field set as the non-refusal branch so metrics pipelines can
    # filter uniformly on ``citation_integrity_passed`` /
    # ``validation_passed`` regardless of branch.
    if cleaned_answer == FALLBACK:
        logger.info(
            "answer_citation_validation",
            extra={
                "request_id": request_id,
                "refusal": True,
                "invalid_citations": [],
                "malformed_citation_count": 0,
                "uncited_claim_count": 0,
                "cited_chunk_ids": [],
                "source_url_missing_count": 0,
                "citation_integrity_passed": True,
                "validation_passed": True,
            },
        )
        return {
            "answer": cleaned_answer,
            "cited_chunks": [],
            "invalid_citations": [],
            "malformed_citations": [],
            "uncited_claims": [],
            "source_url_missing_count": 0,
        }

    # Mask fenced code for BOTH citation extraction and claim audit.
    # keep_offsets=True so reported `start` offsets still refer to the
    # original answer string.
    audit_text = mask_code_fences(cleaned_answer, keep_offsets=True)

    citation_numbers, malformed = extract_citations(audit_text)

    invalid = sorted({
        number for number in citation_numbers
        if number < 1 or number > len(chunks)
    })

    valid_in_order = list(dict.fromkeys(
        number for number in citation_numbers
        if 1 <= number <= len(chunks)
    ))

    uncited_claims: list[str] = []
    for unit in extract_claim_units(cleaned_answer):
        if not CITATION_RE.search(unit):
            uncited_claims.append(unit)
            logger.warning(
                "Uncited claim detected [req=%s]: %s",
                request_id,
                _truncate(unit),
            )

    for number in invalid:
        logger.warning(
            "Invalid citation index [%s] (chunk_count=%s) [req=%s]",
            number,
            len(chunks),
            request_id,
        )

    for item in malformed:
        logger.warning(
            "Malformed citation marker [req=%s]: %s", request_id, item
        )

    cited_chunks: list[dict[str, Any]] = []
    source_url_missing_count = 0
    for number in valid_in_order:
        chunk = chunks[number - 1]
        source_url = chunk.get("source_url")
        if not _is_usable_url(source_url):
            source_url_missing_count += 1
            logger.warning(
                "Cited chunk [%s] missing usable source_url [req=%s]",
                number,
                request_id,
            )
        cited_chunks.append({
            "id": number,
            "text": chunk["text"],
            "source_url": source_url,
        })

    # Two independent signals:
    #   * citation_integrity_passed — the citation protocol was followed
    #     (no invalid / malformed / uncited)
    #   * validation_passed — integrity AND every cited chunk has a
    #     usable source URL
    # The Day 51 calibration filters on citation_integrity_passed,
    # because the eval corpus has no source_url metadata.
    citation_integrity_passed = not (
        invalid or malformed or uncited_claims
    )
    validation_passed = (
        citation_integrity_passed and source_url_missing_count == 0
    )

    logger.info(
        "answer_citation_validation",
        extra={
            "request_id": request_id,
            "invalid_citations": invalid,
            "malformed_citation_count": len(malformed),
            "uncited_claim_count": len(uncited_claims),
            "cited_chunk_ids": valid_in_order,
            "source_url_missing_count": source_url_missing_count,
            "citation_integrity_passed": citation_integrity_passed,
            "validation_passed": validation_passed,
        },
    )

    return {
        "answer": cleaned_answer,
        "cited_chunks": cited_chunks,
        "invalid_citations": invalid,
        "malformed_citations": malformed,
        "uncited_claims": uncited_claims,
        "source_url_missing_count": source_url_missing_count,
    }