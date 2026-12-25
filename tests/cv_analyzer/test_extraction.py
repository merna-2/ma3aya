import shutil
from dataclasses import replace

import pytest

from cv_analyzer import CVProcessingError, extract_text
from cv_analyzer import errors as E
from cv_analyzer.config import DEFAULT_CONFIG
from cv_analyzer.extraction import WARN_OCR_USED, normalize_text

needs_tesseract = pytest.mark.skipif(shutil.which("tesseract") is None, reason="tesseract not installed")


def error_code(data: bytes, filename: str, config=DEFAULT_CONFIG) -> str:
    with pytest.raises(CVProcessingError) as info:
        extract_text(data, filename, config)
    return info.value.code


# ------------------------------------------------------------------ happy path

def test_pdf_text_is_extracted(text_pdf):
    result = extract_text(text_pdf, "cv.pdf")
    assert result.file_type == "pdf"
    assert result.method == "text"
    assert result.page_count == 1
    assert "FastAPI" in result.text and "EDUCATION" in result.text
    assert result.char_count == len(result.text)


def test_line_breaks_are_kept_for_section_detection(text_pdf):
    lines = extract_text(text_pdf, "cv.pdf").text.split("\n")
    assert "EDUCATION" in lines and "SKILLS" in lines


@pytest.mark.parametrize("bullet", ["•", "▪", "●", "", "*", "✔"])
def test_bullets_are_normalized(bullet):
    text, _ = normalize_text(f"{bullet} Built a REST API\n  {bullet}{bullet} Wrote tests")
    assert text == "- Built a REST API\n- Wrote tests"


def test_all_pdf_pages_are_read(two_page_pdf):
    result = extract_text(two_page_pdf, "cv.pdf")
    assert result.page_count == 2
    assert "Intern at a software company" in result.text


def test_pdf_hyperlink_and_text_url_are_collected(pdf_with_link):
    links = extract_text(pdf_with_link, "cv.pdf").links
    assert "https://github.com/linked-student" in links
    assert "github.com/test-student" in links


def test_docx_body_table_header_and_hyperlink(cv_docx):
    result = extract_text(cv_docx, "cv.docx")
    assert result.file_type == "docx" and result.page_count is None
    assert "Test Student | test@example.com" in result.text    # header
    assert "Python, JavaScript" in result.text                  # table cell
    assert "https://github.com/docx-student" in result.links    # link hidden behind "My GitHub"


def test_extension_is_case_insensitive(text_pdf):
    assert extract_text(text_pdf, "MY_CV.PDF").file_type == "pdf"


def test_result_is_deterministic(cv_docx):
    assert extract_text(cv_docx, "cv.docx") == extract_text(cv_docx, "cv.docx")


# ------------------------------------------------------------------ file validation

@pytest.mark.parametrize("name", ["cv.doc", "cv.txt", "cv.heic", "cv", "cv.pdf.exe"])
def test_unsupported_extensions(text_pdf, name):
    assert error_code(text_pdf, name) == E.UNSUPPORTED_FILE_TYPE


def test_empty_file():
    assert error_code(b"", "cv.pdf") == E.FILE_EMPTY


def test_too_large(text_pdf):
    small_limit = replace(DEFAULT_CONFIG, max_file_bytes=100)
    with pytest.raises(CVProcessingError) as info:
        extract_text(text_pdf, "cv.pdf", small_limit)
    assert info.value.code == E.FILE_TOO_LARGE
    assert info.value.details["max_bytes"] == 100


def test_random_bytes_named_pdf():
    assert error_code(b"this is not a pdf at all" * 10, "cv.pdf") == E.FILE_CORRUPTED


def test_truncated_pdf(text_pdf):
    assert error_code(text_pdf[:300], "cv.pdf") == E.FILE_CORRUPTED


def test_pdf_renamed_to_docx(text_pdf):
    assert error_code(text_pdf, "cv.docx") == E.FILE_CORRUPTED


def test_zip_that_is_not_docx():
    import io, zipfile
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as zf:
        zf.writestr("notes.txt", "hello")
    assert error_code(buf.getvalue(), "cv.docx") == E.FILE_CORRUPTED


def test_password_protected_pdf(encrypted_pdf):
    assert error_code(encrypted_pdf, "cv.pdf") == E.FILE_PASSWORD_PROTECTED


def test_password_protected_docx():
    ole_header = b"\xd0\xcf\x11\xe0\xa1\xb1\x1a\xe1" + b"\x00" * 600
    assert error_code(ole_header, "cv.docx") == E.FILE_PASSWORD_PROTECTED


# ------------------------------------------------------------------ text content checks

def test_blank_pdf_has_no_text(blank_pdf):
    no_ocr = replace(DEFAULT_CONFIG, enable_ocr=False)
    assert error_code(blank_pdf, "cv.pdf", no_ocr) == E.NO_TEXT_FOUND


def test_ocr_is_on_by_default():
    assert DEFAULT_CONFIG.enable_ocr is True       # SUP-5 (supervisor 2026-12-21, D22)


def test_scanned_pdf_asks_for_a_text_pdf_when_ocr_is_off(scanned_pdf):
    with pytest.raises(CVProcessingError) as info:
        extract_text(scanned_pdf, "cv.pdf", replace(DEFAULT_CONFIG, enable_ocr=False))
    assert info.value.code == E.NO_TEXT_FOUND
    assert info.value.details["reason"] == "scanned_pdf"
    assert "text-based PDF" in info.value.message


@pytest.mark.parametrize("name", ["cv.heic", "CV.WEBP", "cv.gif", "cv.tiff"])
def test_other_image_formats_are_rejected(text_pdf, name):
    with pytest.raises(CVProcessingError) as info:
        extract_text(text_pdf, name)
    assert info.value.code == E.UNSUPPORTED_FILE_TYPE
    assert info.value.details["reason"] == "image_file"
    assert ".png" in info.value.details["allowed"] and ".jpg" in info.value.details["allowed"]


@needs_tesseract
def test_scanned_pdf_is_read_with_ocr(scanned_pdf):
    result = extract_text(scanned_pdf, "cv.pdf")
    assert result.method == "ocr"
    assert result.ocr_pages == [1]
    assert WARN_OCR_USED in result.warnings
    assert "EDUCATION" in result.text and "Python" in result.text


def test_arabic_cv_is_rejected(arabic_docx):
    assert error_code(arabic_docx, "cv.docx") == E.CV_NOT_ENGLISH


def test_english_cv_with_one_arabic_line_is_accepted(mostly_english_docx):
    assert extract_text(mostly_english_docx, "cv.docx").file_type == "docx"


# ------------------------------------------------------------------ helpers

def test_normalize_removes_ligatures_and_cid_glyphs():
    text, warnings = normalize_text("ﬁle (cid:12)manager  tool\n\n\n\nnext")
    assert text == "file manager tool\n\nnext"
    assert warnings == ["UNREADABLE_GLYPHS_REMOVED"]


def test_error_envelope_matches_master_spec():
    env = CVProcessingError(E.FILE_EMPTY).to_envelope()
    assert env["success"] is False
    assert set(env["error"]) == {"code", "message", "details"}


# ------------------------------------------------------------------ layouts found in real CVs

def test_two_column_pdf_is_read_column_by_column(two_column_pdf):
    text = extract_text(two_column_pdf, "cv.pdf").text
    lines = text.split("\n")
    assert lines[0] == "TEST STUDENT"
    # the whole sidebar comes before the main column, with no interleaving
    assert lines.index("Git") < lines.index("SUMMARY")
    assert "Computer science student who builds backend services\nwith FastAPI and PostgreSQL and enjoys testing." in text


def test_right_aligned_dates_do_not_create_columns(one_column_dates_pdf):
    lines = extract_text(one_column_dates_pdf, "cv.pdf").text.split("\n")
    assert lines[1] == "B.Sc. Computer Science, Benha University 2023 - 2027"
    assert lines[3] == "Backend intern building REST APIs 2025"


def test_text_box_is_not_duplicated(textbox_docx):
    text = extract_text(textbox_docx, "cv.docx").text
    assert text.count("Text box line") == 1
    assert text.count("Outer line") == 1


def test_emoji_variation_selectors_are_removed():
    text, _ = normalize_text("✔️ Team Leadership\n\U0001F4DE️ 0100")
    assert text == "- Team Leadership\n\U0001F4DE 0100"


def test_wrapped_url_is_joined():
    from docx import Document
    import io
    d = Document()
    d.add_paragraph("LinkedIn: https://www.linkedin.com/in/test-")
    d.add_paragraph("student-123abc")
    for line in ["EDUCATION", "Computer Science", "SKILLS", "Python and Git"]:
        d.add_paragraph(line)
    buf = io.BytesIO(); d.save(buf)
    assert "https://www.linkedin.com/in/test-student-123abc" in extract_text(buf.getvalue(), "cv.docx").links


def test_ocr_misread_bullets_are_normalized():
    text, _ = normalize_text("© still attending\n° English B2 level")
    assert text == "- still attending\n- English B2 level"
