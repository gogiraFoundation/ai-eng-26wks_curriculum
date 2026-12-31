# src.app.app

from __future__ import annotations

import json
import logging
import uuid

from fastapi import FastAPI, HTTPException
from pydantic import BaseModel, Field

# src/app/app.py
from src.app.ask import get_llm_client, get_retriever, router as ask_router
from src.app.deps import get_gateway_llm_client, get_pgvector_retriever
from src.extract.invoice_retry import extract_with_retry
from src.schemas.invoice import Invoice

logging.basicConfig(level=logging.INFO)
log = logging.getLogger("extract")

app = FastAPI(title="ai-eng-api", version="0.2.0")

# Mount Day 50 grounded QA route & wire concrete dependencies
app.include_router(ask_router)
app.dependency_overrides[get_retriever] = get_pgvector_retriever
app.dependency_overrides[get_llm_client] = get_gateway_llm_client


# ---------------------------------------------------------------------------
# Day 11: /extract endpoint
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