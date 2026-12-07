# Day 13 lab log: extraction service with tests

**Topic:** Build day — synthetic invoices, finish `/extract`, pytest with recorded responses, field accuracy  
**Deliverable:** Accuracy table per field in README (e.g. `total 15/15`, `date 13/15`)  
**Code:** `src/app/`, `src/extract/`, `src/schemas/invoice.py`  
**Theory:** [day13_notes.md](./day13_notes.md)  
**Free resources:** pytest docs; FastAPI docs; Amazon Bedrock tool use  
**Depends on:** Days 8–11 (schema, retry, tool loop, FastAPI skeleton)

## Task status

- [x] 15 synthetic invoice texts (vary format, currency, missing/noisy fields) — `tests/week02/fixtures/invoices/01–15.txt`, written by `scripts/write_invoice_fixtures.py`
- [ ] `/extract` uses a real or recorded generator (not only the Day 11 fixed stub) — still only `stub_generate` in `src/app/app.py`; the recorded fixtures are used by the tests, not by the endpoint.
- [ ] Optional: tool loop stub for currency normalisation (GBP/USD/EUR)
- [x] Pytest suite with **recorded** model responses (no live LLM in CI) — `tests/week02/test_extract_accuracy.py`; the whole `tests/week02/` folder passes (18 tests, 7 Dec 2026)
- [ ] Field-level accuracy table on the 15 cases → README — the table is in this file (below), not yet in the README.
- [x] Self-check: why record responses (answered in notes)

## Synthetic set (track as you build)

| # | File / id | Currency | Quirk | Notes |
|---|---|---|---|---|
| 1 | | | | |
| … | | | | |
| 15 | | | | |

## Accuracy (fill after eval)

| Field | Correct / 15 | Notes |
|---|---|---|
| `invoice_id` | /15 | |
| `invoice_date` | /15 | |
| `vendor` | /15 | |
| `currency` | /15 | |
| `total` | /15 | |
| `line_items` (structure) | /15 | |

Copy the finished table into the README.



## Results (tests)

| Suite | Command | Outcome |
|---|---|---|
| Retry unit tests | `PYTHONPATH=src .venv/bin/pytest tests/week02/test_invoice_retry.py -v` | passes; `tests/week02/` total 18 passed (7 Dec 2026) |
| Extract / accuracy | `PYTHONPATH=src .venv/bin/pytest tests/week02/test_extract_accuracy.py -v` | passes; `tests/week02/` total 18 passed (7 Dec 2026) |

Field	                        Correct / 15
invoice_id                      15/15
invoice_date                    15/15
vendor                          15/15
currency                        15/15
total                           15/15
line_items                      15/15

> **Status / Correction (7 Dec 2026):** the 15/15 above is not live-model accuracy. `scripts/write_invoice_fixtures.py` writes the `recorded/` and `expected/` fixtures from the same Python dict, so the two are identical by construction. The table shows that the parser and Pydantic schema round-trip 15 hand-written cases, which is still a useful regression test. To measure the model, record real model output into `recorded/` and score it against hand-checked `expected/` files.

## Commands

```bash
# keep Day 9 green
PYTHONPATH=src .venv/bin/pytest tests/week02/ -v

# API smoke 
PYTHONPATH=src .venv/bin/uvicorn app:app --app-dir src --reload --port 8000