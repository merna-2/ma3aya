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
# All four numbers are FINAL FOR THIS RELEASE (Merna, M12/M13, 2026-12-24) and are to be re-checked
# on a larger sample next term. Evidence: docs/cv_analyzer/ocr_eval.md §1, §4, §5.
#
# D20: an OCR word below this confidence is never counted as a typo. 80 (not the earlier 85): on 13
# readable OCR files it caught 17 real typos instead of 15 with no extra false typo; 75 brings back
# OCR misreads. Tesseract gives misspelled words lower confidence because they are not in its lexicon.
OCR_MIN_CONFIDENCE = 80
# D21: a file is "low quality" when more than this share of its OCR words have confidence below
# OCR_MIN_CONFIDENCE. Readable CVs 1%–17%, bad copies 56%–100%.
OCR_LOW_QUALITY_MAX_UNCERTAIN_SHARE = 0.30
# F-06 / M10: a PDF page whose OCR finds fewer words than this is a blank or decorative page (a
# template background, icons): its OCR output is dropped, so noise cannot mark a text CV low quality.
OCR_BLANK_PAGE_MAX_WORDS = 5
# F-14 / M13: an OCR'd CV with fewer words than this lost most of its text (small grey print in a
# dark photo kept only the headings): it is low quality, not scored. Shortest readable real CV: 42.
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
