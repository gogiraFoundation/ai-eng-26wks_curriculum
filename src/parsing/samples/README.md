# Parsing sample documents

All files in this folder are **synthetic**. They were invented for the Week 6 parse → chunk → PII-redact → embed pipeline. Organisations, people, telephone numbers, email addresses, National Insurance numbers, IBANs, card numbers, lot identifiers and addresses are made up.

- Telephone numbers use the reserved UK range **07700 900xxx**.
- Email addresses use **example.com**.
- The National Insurance numbers use the example prefix **QQ**.
- The IBAN is the published United Kingdom example. The card number is the Visa test PAN **4111 1111 1111 1111**.
- Every text PDF has the footer **SYNTHETIC SAMPLE – not real data**. The two image-only scans carry the same wording in the raster image, not in a text layer.

`AI Engineer Roadmap 26-Week Plan (AWS Track).pdf` is a pre-existing study-plan PDF and is not part of the synthetic set below.

Do not add real customer, employee or supplier documents here.

## Synthetic fixtures

| File | What it exercises |
|---|---|
| `01-weekly-ops-report.pdf` | Plain-text narrative report |
| `02-incident-summary-report.pdf` | Multi-page plain-text incident write-up |
| `03-rag-architecture-briefing.pdf` | Multi-page document with numbered headings and sub-headings (chunking) |
| `04-embedding-model-selection-notes.pdf` | Multi-page notes with headings |
| `05-retrieval-metrics-table.pdf` | Tables of retrieval scores |
| `06-supplier-scorecard-table.pdf` | Tables, including contacts that should be redacted |
| `07-two-column-ops-newsletter.pdf` | Two-column layout |
| `08-two-column-research-digest.pdf` | Two-column layout |
| `09-invoice-northbridge-inv-1042.pdf` | Invoice (Cedar Vale / Northbridge, fictional) |
| `10-invoice-harbourgate-inv-2088.pdf` | Invoice (Harbourgate, fictional) |
| `11-purchase-order-cedarvale-po-4410.pdf` | Purchase order for Lot A19 |
| `12-purchase-order-cedarvale-po-4411.pdf` | Purchase order for Lots B07 and B11 |
| `13-traq-batch-certificate-lot-a19.pdf` | Traceability / batch certificate |
| `14-traq-batch-certificate-lot-b07.pdf` | Traceability certificate with an invented quality hold |
| `15-traq-chain-of-custody-record.pdf` | Multi-page chain-of-custody table with example contacts |
| `16-information-security-policy.pdf` | Policy with headings |
| `17-data-retention-policy.pdf` | Policy, including a lifecycle-notification note |
| `18-sop-document-ingestion.pdf` | Numbered standard operating procedure |
| `19-sop-pii-redaction-before-embed.pdf` | SOP for the redaction step |
| `20-employee-onboarding-form.pdf` | Dense fake PII for Presidio (name, email, phone, NI, IBAN, address) |
| `21-customer-contact-update-form.pdf` | Fake customer-contact PII |
| `22-expense-claim-form.pdf` | Fake PII including the Visa test card number |
| `23-scanned-handover-note.pdf` | Image-only “scan” (no extractable text) for OCR tests |
| `24-scanned-goods-receipt.pdf` | Image-only “scan” with reserved PII painted into the image |
| `25-long-corpus-appendix.pdf` | Long document (12 pages) for chunking and ingest-time tests |
| `26-near-empty-cover-sheet.pdf` | Sparse page (title and a short line only) |
| `27-blank-except-header.pdf` | Almost-empty continuation sheet |
| `28-informe-operaciones-es.pdf` | Spanish operations report |
| `29-rapport-qualite-fr.pdf` | French quality report |
| `30-mixed-layout-handbook-excerpt.pdf` | Headings, a decision table and a short procedure in one file |

## Regenerating parsed output

From the repo root, with the project virtualenv:

```bash
PYTHONPATH=src .venv/bin/python src/parsing/parse.py
```

That writes `artifacts/parsed.jsonl` for every PDF and HTML file in this folder. Image-only scans produce no records, because the parser skips pages with no extractable text. That is expected until an OCR step is added.
