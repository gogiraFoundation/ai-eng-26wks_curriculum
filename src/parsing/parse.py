# src/parsing/parse.py
"""Unified PDF and HTML document parser outputting structured JSONL records."""

import hashlib
import json
import re
from pathlib import Path
from typing import Iterator, Optional
from bs4 import BeautifulSoup
from pypdf import PdfReader


def compute_doc_hash(path: Path) -> str:
    """SHA-256 of raw file bytes for stable content-addressed identification."""
    return hashlib.sha256(path.read_bytes()).hexdigest()


def parse_pdf(file_path: Path) -> Iterator[dict]:
    """Extracts text page-by-page from a PDF using pypdf."""
    doc_hash = compute_doc_hash(file_path)
    source_name = str(file_path)
    
    reader = PdfReader(str(file_path))
    if reader.is_encrypted:
        raise ValueError(f"Encrypted PDF not supported: {file_path}")

    for page_num, page in enumerate(reader.pages, start=1):
        text = page.extract_text() or ""
        cleaned_text = re.sub(r"\s+", " ", text).strip()
        
        if not cleaned_text:
            continue
            
        yield {
            "text": cleaned_text,
            "source": source_name,
            "page": page_num,
            "section": f"page_{page_num}",
            "doc_hash": doc_hash,
        }


def parse_html(file_path: Path) -> Iterator[dict]:
    """Extracts section-aware text blocks from an HTML file using BeautifulSoup."""
    doc_hash = compute_doc_hash(file_path)
    source_name = str(file_path)
    
    with open(file_path, "r", encoding="utf-8") as f:
        soup = BeautifulSoup(f.read(), "html.parser")
        
    # Remove script and style elements
    for script in soup(["script", "style"]):
        script.extract()
        
    section_stack: list[tuple[int, str]] = []

    for node in soup.find_all(["h1", "h2", "h3", "h4", "h5", "h6", "p", "li"]):
        tag = node.name
        text = node.get_text(strip=True)
        if not text:
            continue

        if tag in {"h1", "h2", "h3", "h4", "h5", "h6"}:
            level = int(tag[1])
            while section_stack and section_stack[-1][0] >= level:
                section_stack.pop()
            section_stack.append((level, text))
            
            yield {
                "text": text,
                "source": source_name,
                "page": None,
                "section": " > ".join(s[1] for s in section_stack),
                "doc_hash": doc_hash,
            }
        else:
            cleaned_text = re.sub(r"\s+", " ", text).strip()
            if len(cleaned_text) < 10:
                continue
            section = " > ".join(s[1] for s in section_stack) if section_stack else "root"
            yield {
                "text": cleaned_text,
                "source": source_name,
                "page": None,
                "section": section,
                "doc_hash": doc_hash,
            }


def convert_to_jsonl(input_paths: list[Path], output_path: Path) -> int:
    """Parses multiple documents (PDF/HTML) and writes structured JSONL records."""
    total_records = 0
    with open(output_path, "w", encoding="utf-8") as out_f:
        for path in input_paths:
            if path.suffix.lower() == ".pdf":
                generator = parse_pdf(path)
            elif path.suffix.lower() in [".html", ".htm"]:
                generator = parse_html(path)
            else:
                continue
                
            for record in generator:
                out_f.write(json.dumps(record, ensure_ascii=False) + "\n")
                total_records += 1
                
    return total_records


if __name__ == "__main__":
    output_jsonl = Path("artifacts/parsed.jsonl")
    output_jsonl.parent.mkdir(parents=True, exist_ok=True)
    
    sample_dir = Path("src/parsing/samples")
    files = list(sample_dir.glob("*.*")) if sample_dir.exists() else []
    
    if files:
        count = convert_to_jsonl(files, output_jsonl)
        print(f"Successfully wrote {count} records to {output_jsonl}")
    else:
        print(f"Place sample PDFs or HTML files in '{sample_dir}' to run parsing.")