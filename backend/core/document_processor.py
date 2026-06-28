"""
IndustrialBrain AI — Document Processor
Handles PDF, DOCX, and Excel parsing with OCR fallback.
"""

from __future__ import annotations

import io
import json
import os
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

from loguru import logger

from backend.config import settings
from backend.utils.helpers import clean_text, get_file_extension


@dataclass
class ParsedDocument:
    """Container for parsed document content."""
    filename: str
    file_type: str
    pages: List[Dict[str, Any]] = field(default_factory=list)
    full_text: str = ""
    metadata: Dict[str, Any] = field(default_factory=dict)
    page_count: int = 0
    ocr_used: bool = False
    error: Optional[str] = None


class DocumentProcessor:
    """
    Universal document processor supporting PDF, DOCX, Excel, and images.
    Automatically falls back to OCR for scanned/image-based PDFs.
    """

    SUPPORTED_TYPES = {"pdf", "docx", "doc", "xlsx", "xls", "csv", "txt", "png", "jpg", "jpeg"}

    def __init__(self):
        self._configure_tesseract()

    def _configure_tesseract(self):
        """Set Tesseract executable path from config."""
        try:
            import pytesseract
            if settings.TESSERACT_CMD and settings.TESSERACT_CMD != "tesseract":
                pytesseract.pytesseract.tesseract_cmd = settings.TESSERACT_CMD
        except ImportError:
            logger.warning("pytesseract not available — OCR disabled")

    # ── Public API ─────────────────────────────────────────────────────────────

    def process(self, file_path: str) -> ParsedDocument:
        """Parse any supported document type and return structured content."""
        path = Path(file_path)
        ext = get_file_extension(path.name)

        if ext not in self.SUPPORTED_TYPES:
            return ParsedDocument(
                filename=path.name,
                file_type=ext,
                error=f"Unsupported file type: {ext}",
            )

        logger.info(f"Processing document: {path.name} ({ext})")

        try:
            if ext == "pdf":
                return self._process_pdf(path)
            elif ext in {"docx", "doc"}:
                return self._process_docx(path)
            elif ext in {"xlsx", "xls"}:
                return self._process_excel(path)
            elif ext == "csv":
                return self._process_csv(path)
            elif ext == "txt":
                return self._process_txt(path)
            elif ext in {"png", "jpg", "jpeg"}:
                return self._process_image(path)
        except Exception as exc:
            logger.error(f"Failed to process {path.name}: {exc}", exc_info=True)
            return ParsedDocument(
                filename=path.name,
                file_type=ext,
                error=str(exc),
            )

    # ── PDF ────────────────────────────────────────────────────────────────────

    def _process_pdf(self, path: Path) -> ParsedDocument:
        """Extract text from PDF. Falls back to OCR if text layer is thin."""
        import fitz  # PyMuPDF

        doc = fitz.open(str(path))
        pages = []
        full_text_parts = []
        ocr_used = False

        for page_num in range(len(doc)):
            page = doc[page_num]
            text = page.get_text("text")

            # Detect scanned page (< 50 chars of real text)
            if len(text.strip()) < 50:
                text = self._ocr_page(page)
                ocr_used = True

            cleaned = clean_text(text)
            pages.append({
                "page_number": page_num + 1,
                "content": cleaned,
                "char_count": len(cleaned),
            })
            full_text_parts.append(cleaned)

        metadata = self._extract_pdf_metadata(doc)
        doc.close()

        full_text = "\n\n".join(full_text_parts)
        return ParsedDocument(
            filename=path.name,
            file_type="pdf",
            pages=pages,
            full_text=full_text,
            metadata=metadata,
            page_count=len(pages),
            ocr_used=ocr_used,
        )

    def _ocr_page(self, page) -> str:
        """Run Tesseract OCR on a single PyMuPDF page."""
        try:
            import pytesseract
            from PIL import Image

            pix = page.get_pixmap(matrix=fitz.Matrix(2, 2))  # 2× zoom for better OCR
            img = Image.frombytes("RGB", [pix.width, pix.height], pix.samples)
            return pytesseract.image_to_string(img, config="--psm 6")
        except Exception as exc:
            logger.warning(f"OCR failed: {exc}")
            return ""

    def _extract_pdf_metadata(self, doc) -> Dict[str, Any]:
        """Extract PDF metadata fields."""
        meta = doc.metadata or {}
        return {
            "title": meta.get("title", ""),
            "author": meta.get("author", ""),
            "subject": meta.get("subject", ""),
            "keywords": meta.get("keywords", ""),
            "creator": meta.get("creator", ""),
            "creation_date": meta.get("creationDate", ""),
            "modification_date": meta.get("modDate", ""),
        }

    # ── DOCX ───────────────────────────────────────────────────────────────────

    def _process_docx(self, path: Path) -> ParsedDocument:
        """Extract text from Word document preserving paragraph structure."""
        from docx import Document as DocxDocument

        doc = DocxDocument(str(path))
        paragraphs = []
        full_text_parts = []

        for i, para in enumerate(doc.paragraphs):
            if para.text.strip():
                cleaned = clean_text(para.text)
                paragraphs.append({
                    "page_number": 1,  # DOCX has no real pages
                    "paragraph_index": i,
                    "content": cleaned,
                    "style": para.style.name if para.style else "Normal",
                })
                full_text_parts.append(cleaned)

        # Extract tables as text
        for table in doc.tables:
            table_text = self._table_to_text(table)
            if table_text:
                full_text_parts.append(table_text)

        metadata = {
            "author": doc.core_properties.author or "",
            "created": str(doc.core_properties.created or ""),
            "modified": str(doc.core_properties.modified or ""),
            "title": doc.core_properties.title or "",
        }

        full_text = "\n\n".join(full_text_parts)
        return ParsedDocument(
            filename=path.name,
            file_type="docx",
            pages=paragraphs,
            full_text=full_text,
            metadata=metadata,
            page_count=1,
        )

    def _table_to_text(self, table) -> str:
        """Convert a DOCX table to pipe-separated text."""
        rows = []
        for row in table.rows:
            cells = [cell.text.strip() for cell in row.cells]
            rows.append(" | ".join(cells))
        return "\n".join(rows)

    # ── Excel ──────────────────────────────────────────────────────────────────

    def _process_excel(self, path: Path) -> ParsedDocument:
        """Extract all sheets from Excel as text."""
        import openpyxl

        wb = openpyxl.load_workbook(str(path), data_only=True)
        pages = []
        full_text_parts = []

        for sheet_name in wb.sheetnames:
            ws = wb[sheet_name]
            rows_text = []
            for row in ws.iter_rows(values_only=True):
                row_data = [str(cell) if cell is not None else "" for cell in row]
                if any(c.strip() for c in row_data):
                    rows_text.append(" | ".join(row_data))

            sheet_text = f"[Sheet: {sheet_name}]\n" + "\n".join(rows_text)
            cleaned = clean_text(sheet_text)
            pages.append({
                "page_number": wb.sheetnames.index(sheet_name) + 1,
                "sheet_name": sheet_name,
                "content": cleaned,
            })
            full_text_parts.append(cleaned)

        return ParsedDocument(
            filename=path.name,
            file_type="xlsx",
            pages=pages,
            full_text="\n\n".join(full_text_parts),
            metadata={"sheets": wb.sheetnames},
            page_count=len(wb.sheetnames),
        )

    # ── CSV ────────────────────────────────────────────────────────────────────

    def _process_csv(self, path: Path) -> ParsedDocument:
        """Read CSV file and convert to text."""
        import csv

        with open(str(path), newline="", encoding="utf-8-sig", errors="replace") as f:
            reader = csv.reader(f)
            rows = [" | ".join(row) for row in reader if any(c.strip() for c in row)]

        full_text = "\n".join(rows)
        return ParsedDocument(
            filename=path.name,
            file_type="csv",
            pages=[{"page_number": 1, "content": full_text}],
            full_text=full_text,
            page_count=1,
        )

    # ── Plain Text ─────────────────────────────────────────────────────────────

    def _process_txt(self, path: Path) -> ParsedDocument:
        with open(str(path), encoding="utf-8", errors="replace") as f:
            text = f.read()
        cleaned = clean_text(text)
        return ParsedDocument(
            filename=path.name,
            file_type="txt",
            pages=[{"page_number": 1, "content": cleaned}],
            full_text=cleaned,
            page_count=1,
        )

    # ── Image OCR ──────────────────────────────────────────────────────────────

    def _process_image(self, path: Path) -> ParsedDocument:
        """Run OCR directly on image files."""
        try:
            import pytesseract
            from PIL import Image

            img = Image.open(str(path))
            text = pytesseract.image_to_string(img, config="--psm 6")
            cleaned = clean_text(text)
            return ParsedDocument(
                filename=path.name,
                file_type="image",
                pages=[{"page_number": 1, "content": cleaned}],
                full_text=cleaned,
                page_count=1,
                ocr_used=True,
            )
        except Exception as exc:
            return ParsedDocument(
                filename=path.name,
                file_type="image",
                error=str(exc),
            )
