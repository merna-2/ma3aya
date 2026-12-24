"""OCR for scanned PDFs and PNG/JPG CVs (SUP-5): D20 confidence-gated spelling, D21 low quality,
D22 images accepted. Numbers behind the constants: docs/cv_analyzer/ocr_eval.md."""

import shutil
from dataclasses import replace

import pytest

from cv_analyzer import CVProcessingError, extract_text
from cv_analyzer import config as C
from cv_analyzer import errors as E
from cv_analyzer.analyzer import analyze_file
from cv_analyzer.extraction import WARN_OCR_LOW_QUALITY, WARN_OCR_USED, _ocr_quality

needs_tesseract = pytest.mark.skipif(shutil.which("tesseract") is None, reason="tesseract not installed")


def test_constants_are_the_agreed_ones():
    # Final for this release (Merna, M12/M13, 2026-12-24), re-checked on a larger sample next term
    assert C.OCR_MIN_CONFIDENCE == 80                       # D20 (was 85 before E5)
    assert C.OCR_LOW_QUALITY_MAX_UNCERTAIN_SHARE == 0.30    # D21
    assert C.OCR_BLANK_PAGE_MAX_WORDS == 5                  # F-06 / M10
    assert C.OCR_LOW_QUALITY_MIN_WORDS == 30                # F-14 / M13
    assert {".png", ".jpg", ".jpeg"} <= set(C.SUPPORTED_EXTENSIONS)
    assert C.DEFAULT_CONFIG.max_file_bytes == 5 * 1024 * 1024   # same limit for images (D22)


# ------------------------------------------------------------------ quality summary (no Tesseract needed)

def test_quality_summary_and_uncertain_words():
    words = [("Python,", 96), ("writting", 91), ("jin", 50), ("acommitted", 75), ("Docker", 78), ("docker", 90),
             ("2027", 40)]                                   # numbers are not words
    quality, uncertain = _ocr_quality(words)
    assert quality == {"words": 6, "mean_confidence": 80.0, "uncertain_share": 0.5, "low_quality": True}
    assert uncertain == ["acommitted", "jin"]                # "docker" was also read clearly once


@pytest.mark.parametrize("uncertain, total, low", [(3, 40, False), (31, 100, True), (0, 40, False), (13, 40, True),
                                                   (0, 30, False), (0, 29, True)])
def test_low_quality_threshold(uncertain, total, low):
    # more than 30% uncertain -> low quality (D21); fewer than 30 words -> low quality (M13, E5)
    words = [("bad", 50.0)] * uncertain + [("good", 95.0)] * (total - uncertain)
    assert _ocr_quality(words)[0]["low_quality"] is low


def test_no_words_no_summary():
    assert _ocr_quality([("2027", 90), ("|", 80)]) == (None, [])


# ------------------------------------------------------------------ images: validation

def test_image_with_wrong_content_is_corrupted(text_pdf):
    with pytest.raises(CVProcessingError) as info:
        extract_text(text_pdf, "cv.png")
    assert info.value.code == E.FILE_CORRUPTED and info.value.details["reason"] == "not_an_image"


def test_broken_image_is_corrupted():
    with pytest.raises(CVProcessingError) as info:
        extract_text(b"\x89PNG\r\n\x1a\n" + b"\x00" * 300, "cv.png")
    assert info.value.code == E.FILE_CORRUPTED and info.value.details["reason"] == "unreadable_image"


def test_image_without_ocr_says_why(cv_png):
    with pytest.raises(CVProcessingError) as info:
        extract_text(cv_png, "cv.png", replace(C.DEFAULT_CONFIG, enable_ocr=False))
    assert info.value.code == E.NO_TEXT_FOUND and info.value.details["reason"] == "ocr_unavailable"


def test_image_over_the_size_limit(cv_png):
    small = replace(C.DEFAULT_CONFIG, max_file_bytes=100)
    with pytest.raises(CVProcessingError) as info:
        extract_text(cv_png, "cv.png", small)
    assert info.value.code == E.FILE_TOO_LARGE


# ------------------------------------------------------------------ images: OCR

@needs_tesseract
@pytest.mark.parametrize("fixture, name, file_type", [("cv_png", "cv.png", "png"), ("cv_jpg", "CV.JPEG", "jpg")])
def test_image_cv_is_read_with_ocr(request, fixture, name, file_type):
    result = extract_text(request.getfixturevalue(fixture), name)
    assert result.file_type == file_type and result.method == "ocr"
    assert result.page_count == 1 and result.ocr_pages == [1] and WARN_OCR_USED in result.warnings
    lines = result.text.split("\n")
    assert "SUMMARY" in lines and "SKILLS" in lines         # line breaks kept for section detection
    assert "github.com/test-student" in result.links
    assert result.ocr_quality["low_quality"] is False and result.ocr_quality["uncertain_share"] <= 0.30


@needs_tesseract
def test_clear_image_cv_is_scored_and_keeps_real_typos(cv_png):
    analysis = analyze_file(cv_png, "cv.png")
    assert analysis.status == "DONE" and analysis.evaluation == "complete"
    assert {"python", "fastapi", "docker", "git"} <= analysis.skill_codes
    spelling = next(c for c in analysis.cv_score["breakdown"] if c["criterion"] == "spelling")
    assert "writting" in spelling["details"]["misspelled"]   # read clearly -> the student's own typo
    assert 0 <= analysis.cv_score["value"] <= 100


@needs_tesseract
def test_blurry_photo_is_low_quality_done_partial(blurry_jpg):
    analysis = analyze_file(blurry_jpg, "cv.jpg")
    assert WARN_OCR_LOW_QUALITY in analysis.extraction["warnings"]
    assert analysis.extraction["ocr_quality"]["low_quality"] is True
    assert analysis.status == "DONE" and analysis.evaluation == "partial"      # D18 + D21
    assert analysis.cv_score["value"] is None
    assert analysis.cv_score_error["reason"] == "ocr_low_quality"
    spelling = next(c for c in analysis.cv_score["breakdown"] if c["criterion"] == "spelling")
    assert spelling["status"] == "not_evaluated" and spelling["reason"] == "ocr_low_quality"


@needs_tesseract
def test_scanned_pdf_reports_quality(scanned_pdf):
    result = extract_text(scanned_pdf, "cv.pdf")
    assert result.method == "ocr" and result.ocr_quality["low_quality"] is False


def test_text_files_have_no_ocr_fields(text_pdf):
    result = extract_text(text_pdf, "cv.pdf")
    assert result.ocr_quality is None and result.ocr_uncertain_words == []


@pytest.mark.parametrize("name", ["cv.heic", "cv.txt", "cv.doc"])
def test_unsupported_type_message_is_the_approved_one(text_pdf, name):
    with pytest.raises(CVProcessingError) as info:
        extract_text(text_pdf, name)
    assert info.value.message == ("This file type isn't supported. "
                                  "Please upload your CV as a PDF, DOCX, PNG or JPG.")   # N9 (Merna)


@needs_tesseract
def test_a_decorative_page_does_not_make_a_text_cv_low_quality(text_pdf_with_decorative_page):
    # Eval week 4, set B CV-08: OCR on a template page found one noise word, and the whole CV
    # lost its spelling score. A page with fewer than OCR_BLANK_PAGE_MAX_WORDS words is blank.
    result = extract_text(text_pdf_with_decorative_page, "cv.pdf")
    assert result.ocr_pages == [2]
    assert result.ocr_quality is None and WARN_OCR_LOW_QUALITY not in result.warnings
    analysis = analyze_file(text_pdf_with_decorative_page, "cv.pdf")
    assert analysis.cv_score is not None and analysis.cv_score_error is None


def test_blank_page_constant():
    assert C.OCR_BLANK_PAGE_MAX_WORDS == 5


@needs_tesseract
def test_coloured_headings_and_a_white_on_blue_banner_are_read():
    # E4: a phone photo of a template CV lost its light-blue headings and its white-on-blue name
    # banner when the page went to Tesseract as RGB. Grayscale keeps them.
    from PIL import Image, ImageDraw
    from cv_images import _font, image_bytes
    img = Image.new("RGB", (1654, 900), "white")
    draw = ImageDraw.Draw(img)
    draw.rectangle((0, 0, 1654, 260), fill=(33, 110, 170))
    draw.text((80, 60), "Test Student", fill="white", font=_font(64))
    y = 320
    for heading in ("Education", "Courses", "Volunteering"):
        draw.text((80, y), heading, fill=(100, 180, 230), font=_font(40))     # light blue: lost as RGB
        draw.text((120, y + 70), "Python for Everybody 2025", fill=(40, 40, 40), font=_font(34))
        y += 170
    result = extract_text(image_bytes(img, "PNG"), "cv.png")
    for word in ("Education", "Courses", "Volunteering", "Student"):
        assert word in result.text


def test_min_words_constant():
    assert C.OCR_LOW_QUALITY_MIN_WORDS == 30
