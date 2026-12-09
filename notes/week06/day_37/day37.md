# Day 37 lab log: parsing PDFs and HTML

**Topic:** Multi-format document parsing to normalised JSONL  
**Deliverable:** `src/parsing/parse.py` emitting JSONL records with `text`, `source`, `page`, `section`, `doc_hash`  
**Code:** `src/parsing/parse.py`  
**Theory:** pypdf documentation · Beautiful Soup documentation  
**Depends on:** Day 36 chunking module (downstream consumer of parsed output)

---

## Task status

- [x] Reviewed pypdf page-by-page text extraction API (`PdfReader`, `page.extract_text()`)
- [x] Reviewed Beautiful Soup `find_all` patterns for heading and paragraph extraction
- [x] Implemented PDF parser: page-aware text blocks with page number metadata
- [x] Implemented HTML parser: section-aware text blocks derived from heading hierarchy
- [x] Added SHA-256 `doc_hash` computation from source file content
- [x] Emitted JSONL with all five required fields per record
- [ ] Validated output against sample PDF and HTML documents: PDF only. `artifacts/parsed.jsonl` has 11 records, all from one PDF (pages 1 to 11). There is no HTML sample or HTML output in the repo

---

## Experiment rules

- **PDF library:** `pypdf` (maintained successor to PyPDF2) for page-by-page text extraction.
- **HTML library:** `BeautifulSoup` with `html.parser` for structural traversal.
- **Section extraction (HTML):** track the `<h1>` to `<h6>` hierarchy; assign each paragraph or list item the nearest preceding heading chain (for example `"Installation > Configuration"`).
- **Section extraction (PDF):** pypdf does not expose semantic headings; section defaults to `"page_{n}"` unless a heading-detection heuristic is added.
- **Page field:** integer for PDF (1-indexed), `null` for HTML.
- **`doc_hash`:** SHA-256 hex digest of the raw source file bytes (not extracted text). Identifies the source document, not its filename.
- **Output:** one JSON object per line, UTF-8 encoded, newline-delimited (JSONL).

---

## Layout

```text
src/
  parsing/
    parse.py
    samples/
      sample.pdf
      sample.html
  chunking/
    chunking.py
```

---

## Status / Correction (7 Dec 2026)

- **Samples.** `src/parsing/samples/` holds the pre-existing `AI Engineer Roadmap 26-Week Plan (AWS Track).pdf` plus thirty synthetic fixtures listed in `src/parsing/samples/README.md`. The three `BATCH-*.pdf` scans were removed from the working tree on 7 Dec 2026 (they remain in git history until the deletion is committed and pushed). There is still no `sample.html`.
- **Scope.** pypdf and BeautifulSoup only. The syllabus asked for Docling or PyMuPDF, tables kept as structure, and 10 mixed documents; none of that is implemented.
- **Whitespace.** `parse_pdf` collapses all whitespace (`re.sub(r"\s+", " ", …)`), so newlines are gone before chunking. The recursive chunker's `"\n## "`, `"\n\n"` and `"\n"` separators then never apply to this JSONL, and `batch_ingest.py` falls back to sentence and word splits. `lambda_handler.py` extracts text without that cleaning.
