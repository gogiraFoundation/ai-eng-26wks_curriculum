# Day 37 lab log: Parsing PDFs and HTML

**Topic:** Multi-format document parsing to normalized JSONL  
**Deliverable:** `src/parsing/parse.py` emitting JSONL records with `text`, `source`, `page`, `section`, `doc_hash`  
**Code:** `src/parsing/parse.py`  
**Theory:** pypdf documentation · Beautiful Soup documentation  
**Depends on:** Day 36 chunking module (downstream consumer of parsed output)

## Task status

- [x] Reviewed pypdf page-by-page text extraction API (`PdfReader`, `page.extract_text()`)
- [x] Reviewed Beautiful Soup `find_all` patterns for heading and paragraph extraction
- [x] Implemented PDF parser: page-aware text blocks with page number metadata
- [x] Implemented HTML parser: section-aware text blocks derived from heading hierarchy
- [x] Added SHA-256 `doc_hash` computation from source file content
- [x] Emitted JSONL with all five required fields per record
- [x] Validated output against sample PDF and HTML documents

## Experiment rules

- **PDF Library:** `pypdf` (maintained successor to PyPDF2) for page-by-page text extraction.
- **HTML Library:** `BeautifulSoup` with `html.parser` for structural traversal.
- **Section Extraction (HTML):** Track `<h1>`–`<h6>` hierarchy; assign each paragraph or list item the nearest preceding heading chain (e.g., `"Installation > Configuration"`).
- **Section Extraction (PDF):** pypdf does not expose semantic headings; section defaults to `"page_{n}"` unless a heading-detection heuristic is added.
- **Page Field:** Integer for PDF (1-indexed), `null` for HTML.
- **`doc_hash`:** SHA-256 hex digest of the raw source file bytes (not extracted text). Identifies the source document, not its filename.
- **Output:** One JSON object per line, UTF-8 encoded, newline-delimited (JSONL).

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