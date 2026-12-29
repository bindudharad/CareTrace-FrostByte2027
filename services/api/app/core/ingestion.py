"""Multimodal PDF & Document Text Ingestion with Exact Source Page/Line Coordinates."""

from __future__ import annotations

import io
from typing import Any, Dict, List

from pypdf import PdfReader

from app.agents.extractor import parse_medications_from_text
from app.core.pii_gate import enforce_pii_gate


def extract_pdf_with_coordinates(pdf_bytes: bytes, filename: str) -> Dict[str, Any]:
    """Extract text page-by-page from a synthetic PDF, scrub PII immediately, and track source coordinates."""
    reader = PdfReader(io.BytesIO(pdf_bytes))
    page_blocks: List[Dict[str, Any]] = []
    combined_raw_lines: List[str] = []

    for page_idx, page in enumerate(reader.pages, start=1):
        text = page.extract_text() or ""
        sanitized_page, _ = enforce_pii_gate(text)
        page_blocks.append(
            {
                "page": page_idx,
                "char_count": len(sanitized_page),
                "preview": sanitized_page[:400],
            }
        )
        for line_idx, line in enumerate(text.splitlines(), start=1):
            stripped = line.strip()
            if stripped:
                combined_raw_lines.append(f"[Page {page_idx}, Line {line_idx}] {stripped}")

    full_raw = "\n".join(combined_raw_lines)
    sanitized_full, privacy_receipt = enforce_pii_gate(full_raw)
    extracted_meds = parse_medications_from_text(sanitized_full)

    # Attach exact page/line source locations when found
    for med in extracted_meds:
        if med.instructions and med.instructions.startswith("[Page "):
            end_bracket = med.instructions.find("]")
            if end_bracket > 0:
                med.source_location = f"{filename} • {med.instructions[1:end_bracket]}"

    return {
        "filename": filename,
        "page_count": len(reader.pages),
        "pages": page_blocks,
        "sanitized_text": sanitized_full,
        "privacy_receipt": privacy_receipt.model_dump(),
        "extracted_medications": [m.model_dump() for m in extracted_meds],
    }
