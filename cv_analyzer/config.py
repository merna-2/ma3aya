"""Settings for the document-processing step.

Values marked PROVISIONAL are not in the master spec. They are working defaults that the
team has to confirm (see docs/open_questions.md). Change them here only, never inline.
"""

from __future__ import annotations

from dataclasses import dataclass

# master spec §4.1 says PDF/DOCX. PNG and JPG were added for SUP-5 (Merna, 2026-12-22, D22): images
# are read with OCR. Same size limit as any other file.
SUPPORTED_EXTENSIONS = (".pdf", ".docx", ".png", ".jpg", ".jpeg")
IMAGE_FILE_EXTENSIONS = (".png", ".jpg", ".jpeg")

# ---- OCR word confidence (Tesseract gives every word a confidence from 0 to 100) -------------
# PROVISIONAL until the week-4 evaluation (Merna, 2026-12-22, D20). Measured on 3 OCR CVs:
# OCR misreads had confidence 50 and 75, the student's real typos 90 to 92.
OCR_MIN_CONFIDENCE = 85
# PROVISIONAL until the week-4 evaluation (D21). A file is "low quality" when more than this share
# of its OCR words have confidence below OCR_MIN_CONFIDENCE. Measured: readable CVs 2%–14%,
# blurred or heavily compressed copies 40%–100% (docs/cv_analyzer/ocr_eval.md).
OCR_LOW_QUALITY_MAX_UNCERTAIN_SHARE = 0.30
# PROVISIONAL like the two above — approved by Merna 2026-12-23 (M10; eval week 4, set B CV-08). A PDF page whose OCR finds fewer
# words than this is a blank or decorative page (a template background, icons): its OCR output is
# dropped, so a few noise words cannot mark a whole text CV as low quality.
OCR_BLANK_PAGE_MAX_WORDS = 5
# PROVISIONAL — needs Merna's approval (M13, E5). An OCR'd CV with fewer words than this lost most of
# its text (small grey print in a dark photo kept only the headings): it is low quality, not scored.
OCR_LOW_QUALITY_MIN_WORDS = 30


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
    # OCR fallback is Tesseract (master spec §6). ON since SUP-5 (supervisor, 2026-12-21: "OCR this
    # term"; D22). Needs the tesseract-ocr package in the Docker image.
    enable_ocr: bool = True


DEFAULT_CONFIG = ExtractionConfig()
