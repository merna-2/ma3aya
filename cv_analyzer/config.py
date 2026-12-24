"""Settings for the document-processing step.

Values marked PROVISIONAL are not in the master spec. They are working defaults that the
team has to confirm (see docs/open_questions.md). Change them here only, never inline.
"""

from __future__ import annotations

from dataclasses import dataclass

SUPPORTED_EXTENSIONS = (".pdf", ".docx")  # master spec §4.1: PDF/DOCX


@dataclass(frozen=True)
class ExtractionConfig:
    # PROVISIONAL — upload limit, to agree with Mayada & Nour (backend) and Salma (UI message).
    max_file_bytes: int = 5 * 1024 * 1024
    # PROVISIONAL — a page with fewer characters than this is treated as scanned and sent to OCR.
    min_page_chars: int = 20
    # PROVISIONAL — below this many characters for the whole file, it is not a readable CV.
    min_text_chars: int = 50
    # PROVISIONAL — OCR is slow; at most this many scanned pages are OCR'd per file.
    ocr_max_pages: int = 10
    ocr_dpi: int = 300
    ocr_timeout_seconds: int = 60
    # PROVISIONAL — CV is rejected as non-English when more than this share of its letters
    # are Arabic script (master spec §4.1: English only).
    max_arabic_letter_ratio: float = 0.30
    # OCR fallback is Tesseract (master spec §6), but OCR is postponed in the Implementation Plan.
    # DECIDED (Merna, P1, 2026-12-15): off for this build; scanned PDFs get a clear "export as a
    # text-based PDF" error. Pending supervisor confirmation (SUP-5). The OCR code stays and is tested.
    enable_ocr: bool = False


DEFAULT_CONFIG = ExtractionConfig()
