# src/app/app.py
"""FastAPI application for the ai-eng API.

Mounts two routers:

* ``src.app.ask`` (Day 50 / Day 51) — grounded QA with inline citations,
  score-gate abstain, and post-generation citation verification.
* ``/extract`` (Day 11) — invoice extraction with retry semantics.

Logging
-------
``src.app.ask`` and ``src.gateway.citations`` are configured with a JSON
formatter so their ``extra={...}`` fields appear in the log line. This is
required for the Day 51 threshold-calibration run, which extracts
``top_score`` per request:

    jq -r 'select(.event=="ask_request_complete") | .top_score' ask.log \\
        | sort -n | head -6

Without the JSON formatter, the default uvicorn formatter prints only the
message — ``top_score`` would be invisible and calibration impossible.

The extract logger keeps its existing behaviour (message is a JSON
string, formatted by the root handler) to avoid changing Day 11 output.
"""

from __future__ import annotations

import json
import logging
import uuid

from fastapi import FastAPI, HTTPException
from pydantic import BaseModel, Field

from src.app.ask import get_llm_client, get_retriever, router as ask_router
from src.app.deps import get_gateway_llm_client, get_pgvector_retriever
from src.extract.invoice_retry import extract_with_retry
from src.schemas.invoice import Invoice

# ---------------------------------------------------------------------------
# Logging setup
# ---------------------------------------------------------------------------

# Root config: uvicorn / httpx / general INFO lines. Unchanged from before.
logging.basicConfig(level=logging.INFO)
log = logging.getLogger("extract")


class _JsonFormatter(logging.Formatter):
    """Emit each log record as one JSON object per line.

    ``record.__dict__`` carries the ``extra={...}`` fields from the
    ``logger.info("event", extra={...})`` calls in ``src.app.ask`` and
    ``src.gateway.citations``. Fields starting with ``_`` and the standard
    logging attributes are skipped; everything else is emitted verbatim.
    """

    # Standard LogRecord attributes — not user data, don't emit them.
    _SKIP = frozenset({
        "name", "msg", "args", "levelname", "levelno", "pathname",
        "filename", "module", "exc_info", "exc_text", "stack_info",
        "lineno", "funcName", "created", "msecs", "relativeCreated",
        "thread", "threadName", "processName", "process", "message",
        "taskName",
    })

    def format(self, record: logging.LogRecord) -> str:
        payload = {
            "event": record.getMessage(),
            "level": record.levelname,
            "logger": record.name,
            "ts": self.formatTime(record, "%Y-%m-%dT%H:%M:%S%z"),
        }
        for key, value in record.__dict__.items():
            if key in self._SKIP or key.startswith("_"):
                continue
            payload[key] = value
        if record.exc_info:
            payload["exc"] = self.formatException(record.exc_info)
        return json.dumps(payload, default=str)


def _install_json_logger(name: str) -> None:
    """Attach a JSON-formatted stdout handler to ``name`` and stop propagation.

    ``propagate = False`` prevents double-logging: the JSON handler on
    this logger emits the record, and the root logger (from
    ``basicConfig``) does not re-emit it.

    Tests using pytest's ``caplog`` fixture will need
    ``caplog.set_level(logging.INFO, logger=name)`` and must flip
    ``propagate = True`` on the logger, because ``caplog`` captures via
    propagation to the root handler. Alternatively, tests can assert
    directly on the ``caplog.records`` list — which contains the records
    regardless of propagation — so this is usually not a blocker.
    """
    ask_logger = logging.getLogger(name)
    ask_logger.setLevel(logging.INFO)
    # Avoid stacking handlers on uvicorn --reload re-imports.
    for existing in list(ask_logger.handlers):
        ask_logger.removeHandler(existing)
    handler = logging.StreamHandler()
    handler.setFormatter(_JsonFormatter())
    ask_logger.addHandler(handler)
    ask_logger.propagate = False


# Day 50/51 route: emit top_score, request_id, counts as JSON.
_install_json_logger("src.app.ask")
# Verifier: answer_citation_validation event with invalid/uncited counts.
_install_json_logger("src.gateway.citations")


# ---------------------------------------------------------------------------
# Application
# ---------------------------------------------------------------------------

app = FastAPI(title="ai-eng-api", version="0.2.0")

# Mount Day 50 grounded QA route & wire concrete dependencies.
app.include_router(ask_router)
app.dependency_overrides[get_retriever] = get_pgvector_retriever
app.dependency_overrides[get_llm_client] = get_gateway_llm_client


# ---------------------------------------------------------------------------
# Day 11: /extract endpoint (unchanged)
# ---------------------------------------------------------------------------

class ExtractRequest(BaseModel):
    text: str = Field(..., min_length=1, description="Raw invoice text")


def stub_generate(prompt: str) -> str:
    """Day 11 local stub: always return a schema-valid invoice JSON."""
    return json.dumps(
        {
            "invoice_id": "INV-1001",
            "invoice_date": "2026-11-13",
            "vendor": "Acme Inc.",
            "currency": "USD",
            "total": "100.00",
            "line_items": [
                {
                    "description": "Product A",
                    "quantity": 1,
                    "unit_price": "100.00",
                    "total": "100.00",
                }
            ],
        }
    )


@app.post("/extract", response_model=Invoice)
def extract(body: ExtractRequest) -> Invoice:
    request_id = str(uuid.uuid4())
    retries = 0
    try:
        invoice, retries = extract_with_retry(
            body.text,
            stub_generate,
            max_retries=1,
        )
    except Exception as exc:
        failed_retries = getattr(exc, "retries", retries)
        log.info(
            json.dumps(
                {
                    "event": "extract_failed",
                    "request_id": request_id,
                    "retries": failed_retries,
                    "error": f"{type(exc).__name__}: {exc}",
                }
            )
        )
        raise HTTPException(status_code=422, detail=str(exc)) from exc

    log.info(
        json.dumps(
            {
                "event": "extract_ok",
                "request_id": request_id,
                "retries": retries,
                "invoice_id": invoice.invoice_id,
            }
        )
    )
    return invoice


@app.get("/health")
def health() -> dict[str, str]:
    return {"status": "ok"}