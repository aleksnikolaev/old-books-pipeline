"""Extract all pages from a PDF as JPEG images.

Adapted from /project/old-books/extract_pages.py — parameterized for pipeline use.
"""

import asyncio
import os

import fitz  # PyMuPDF

from app.config import settings


def extract_pages_sync(pdf_path: str, output_dir: str) -> int:
    """Extract all pages from PDF as JPEGs. Returns total page count."""
    os.makedirs(output_dir, exist_ok=True)

    doc = fitz.open(pdf_path)
    total = len(doc)
    dpi = settings.extract_dpi

    for i in range(total):
        page = doc[i]
        mat = fitz.Matrix(dpi / 72, dpi / 72)
        pix = page.get_pixmap(matrix=mat)

        out_path = os.path.join(output_dir, f"page_{i+1:04d}.jpg")
        pix.save(out_path)

    doc.close()
    return total


async def extract_pages(pdf_path: str, output_dir: str) -> int:
    """Async wrapper for page extraction."""
    loop = asyncio.get_event_loop()
    return await loop.run_in_executor(None, extract_pages_sync, pdf_path, output_dir)
