"""Stage 1 of the CV Analyzer: turn an uploaded PDF/DOCX into clean text.

This module is written as part of the Central Document Processing Service (master spec §9):
it does not know anything about CVs or skills, so the curriculum-upload feature can reuse it.

Public API:
    extract_text(data, filename, config=DEFAULT_CONFIG) -> ExtractionResult
    extract_text_from_path(path, config=DEFAULT_CONFIG) -> ExtractionResult
Raises CVProcessingError (see errors.py) for every file that cannot be used.
"""

from __future__ import annotations

import io
import re
import shutil
import subprocess
import unicodedata
import zipfile
from dataclasses import asdict, dataclass, field
from pathlib import Path

import docx
import pdfplumber
from docx.oxml.ns import qn
from pdfminer.pdfdocument import PDFPasswordIncorrect
from pdfplumber.utils.exceptions import PdfminerException

from cv_analyzer import errors
from cv_analyzer.config import DEFAULT_CONFIG, SUPPORTED_EXTENSIONS, ExtractionConfig

EXTRACTOR_VERSION = "extract-0.2"

PDF_MAGIC = b"%PDF-"
ZIP_MAGIC = b"PK\x03\x04"
# Password-protected (encrypted) Office files are stored as OLE compound files, not ZIP.
OLE_MAGIC = b"\xd0\xcf\x11\xe0\xa1\xb1\x1a\xe1"

WARN_OCR_USED = "OCR_USED"
WARN_OCR_PAGE_LIMIT = "OCR_PAGE_LIMIT_REACHED"
WARN_OCR_UNAVAILABLE = "OCR_UNAVAILABLE_SOME_PAGES_SKIPPED"
WARN_UNREADABLE_GLYPHS = "UNREADABLE_GLYPHS_REMOVED"

_URL_RE = re.compile(r"(?:https?://|www\.)[^\s<>()\[\]{}\"']+|(?:github|gitlab|linkedin)\.com/[^\s<>()\[\]{}\"']+",
                     re.IGNORECASE)
_URL_WRAP_RE = re.compile(r"((?:https?://|www\.|github\.com/|gitlab\.com/|linkedin\.com/)\S*-)\n(\S+)", re.IGNORECASE)
_CID_RE = re.compile(r"\(cid:\d+\)")
_BULLET_RE = re.compile(r"^[•‣▪●◦■□⁃∙➢✓✔\*©°¢«»]+\s*")  # last five: bullets as OCR misreads them
_ARABIC_RE = re.compile(r"[؀-ۿݐ-ݿࢠ-ࣿﭐ-﷿ﹰ-﻿]")


@dataclass
class ExtractionResult:
    text: str
    file_type: str                    # "pdf" | "docx"
    method: str                       # "text" | "ocr" | "mixed"
    page_count: int | None            # PDF only; DOCX has no fixed pages
    ocr_pages: list[int] = field(default_factory=list)   # 1-based page numbers
    links: list[str] = field(default_factory=list)       # hyperlinks + URLs found in the text
    warnings: list[str] = field(default_factory=list)
    char_count: int = 0
    extractor_version: str = EXTRACTOR_VERSION

    def to_dict(self) -> dict:
        return asdict(self)


# --------------------------------------------------------------------------- public API

def extract_text_from_path(path: str | Path, config: ExtractionConfig = DEFAULT_CONFIG) -> ExtractionResult:
    path = Path(path)
    return extract_text(path.read_bytes(), path.name, config)


def extract_text(data: bytes, filename: str, config: ExtractionConfig = DEFAULT_CONFIG) -> ExtractionResult:
    file_type = _validate(data, filename, config)

    if file_type == "pdf":
        raw_text, links, page_count, ocr_pages, warnings = _extract_pdf(data, config)
    else:
        raw_text, links, warnings = _extract_docx(data)
        page_count, ocr_pages = None, []

    text, cleaning_warnings = normalize_text(raw_text)
    warnings += cleaning_warnings

    if len(text.replace("\n", "").strip()) < config.min_text_chars:
        if WARN_OCR_UNAVAILABLE in warnings:
            raise errors.CVProcessingError(errors.NO_TEXT_FOUND, {"reason": "scanned_pdf", "char_count": len(text)},
                                           message=errors.MESSAGE_SCANNED_PDF)
        raise errors.CVProcessingError(errors.NO_TEXT_FOUND, {"reason": "too_little_text", "char_count": len(text)})

    _check_english(text, config)

    # A long URL is often wrapped after a "-" onto the next line; join it back before matching.
    for url in _URL_RE.findall(_URL_WRAP_RE.sub(r"\1\2", text)):
        links.append(url)

    if ocr_pages:
        method = "ocr" if page_count and len(ocr_pages) == page_count else "mixed"
    else:
        method = "text"

    return ExtractionResult(
        text=text,
        file_type=file_type,
        method=method,
        page_count=page_count,
        ocr_pages=ocr_pages,
        links=_dedupe_links(links),
        warnings=_dedupe(warnings),
        char_count=len(text),
    )


# --------------------------------------------------------------------------- validation

def check_upload(data: bytes, filename: str, config: ExtractionConfig = DEFAULT_CONFIG) -> None:
    """The cheap checks the API runs before it accepts the file (errors.UPLOAD_TIME_ERRORS):
    extension, empty file, size. Everything else is found later, inside the job."""
    ext = Path(filename or "").suffix.lower()
    if ext not in SUPPORTED_EXTENSIONS:
        details = {"extension": ext or None, "allowed": list(SUPPORTED_EXTENSIONS)}
        if ext in errors.IMAGE_EXTENSIONS:
            raise errors.CVProcessingError(errors.UNSUPPORTED_FILE_TYPE, {**details, "reason": "image_file"},
                                           message=errors.MESSAGE_IMAGE_FILE)
        raise errors.CVProcessingError(errors.UNSUPPORTED_FILE_TYPE, details)
    if not data:
        raise errors.CVProcessingError(errors.FILE_EMPTY)
    if len(data) > config.max_file_bytes:
        raise errors.CVProcessingError(
            errors.FILE_TOO_LARGE, {"size_bytes": len(data), "max_bytes": config.max_file_bytes,
                                    "max_mb": round(config.max_file_bytes / (1024 * 1024), 1)}
        )


def _validate(data: bytes, filename: str, config: ExtractionConfig) -> str:
    check_upload(data, filename, config)
    ext = Path(filename or "").suffix.lower()
    if ext == ".pdf":
        # The PDF header may be preceded by a few junk bytes; readers accept it within the first 1 KB.
        if PDF_MAGIC not in data[:1024]:
            raise errors.CVProcessingError(errors.FILE_CORRUPTED, {"reason": "not_a_pdf"})
        return "pdf"

    if data.startswith(OLE_MAGIC):
        raise errors.CVProcessingError(errors.FILE_PASSWORD_PROTECTED, {"reason": "encrypted_or_legacy_office_file"})
    if not data.startswith(ZIP_MAGIC):
        raise errors.CVProcessingError(errors.FILE_CORRUPTED, {"reason": "not_a_docx"})
    try:
        with zipfile.ZipFile(io.BytesIO(data)) as zf:
            if "word/document.xml" not in zf.namelist():
                raise errors.CVProcessingError(errors.FILE_CORRUPTED, {"reason": "not_a_docx"})
    except zipfile.BadZipFile:
        raise errors.CVProcessingError(errors.FILE_CORRUPTED, {"reason": "broken_zip"}) from None
    return "docx"


# --------------------------------------------------------------------------- PDF

def _extract_pdf(data: bytes, config: ExtractionConfig):
    links: list[str] = []
    warnings: list[str] = []
    ocr_pages: list[int] = []
    page_texts: list[str] = []
    ocr_ok = config.enable_ocr and shutil.which("tesseract") is not None

    try:
        pdf = pdfplumber.open(io.BytesIO(data))
    except PdfminerException as exc:
        if _is_password_error(exc):
            raise errors.CVProcessingError(errors.FILE_PASSWORD_PROTECTED) from None
        raise errors.CVProcessingError(errors.FILE_CORRUPTED, {"reason": "unreadable_pdf"}) from None
    except Exception:
        raise errors.CVProcessingError(errors.FILE_CORRUPTED, {"reason": "unreadable_pdf"}) from None

    try:
        with pdf:
            page_count = len(pdf.pages)
            if page_count == 0:
                raise errors.CVProcessingError(errors.FILE_CORRUPTED, {"reason": "no_pages"})
            for number, page in enumerate(pdf.pages, start=1):
                text = _page_text(page)
                links += [h["uri"] for h in (page.hyperlinks or []) if h.get("uri")]

                if len(_CID_RE.sub("", text).strip()) < config.min_page_chars:
                    if not ocr_ok:
                        warnings.append(WARN_OCR_UNAVAILABLE)
                    elif len(ocr_pages) >= config.ocr_max_pages:
                        warnings.append(WARN_OCR_PAGE_LIMIT)
                    else:
                        text = _ocr_page(page, config)
                        ocr_pages.append(number)
                        warnings.append(WARN_OCR_USED)
                page_texts.append(text)
    except errors.CVProcessingError:
        raise
    except PdfminerException as exc:
        if _is_password_error(exc):
            raise errors.CVProcessingError(errors.FILE_PASSWORD_PROTECTED) from None
        raise errors.CVProcessingError(errors.FILE_CORRUPTED, {"reason": "unreadable_pdf"}) from None
    except Exception:
        raise errors.CVProcessingError(errors.FILE_CORRUPTED, {"reason": "unreadable_pdf"}) from None

    return "\n\n".join(page_texts), links, page_count, ocr_pages, warnings


def _page_text(page) -> str:
    """Page text in reading order. Two-column layouts (common in CV templates) are read
    column by column; plain pdfplumber text would interleave the two columns line by line."""
    words = page.extract_words()
    if not words:
        return page.extract_text() or ""
    lines = _group_lines(words)
    gutter = _find_gutter(words, lines, page.width)
    if gutter is None:
        return page.extract_text() or ""

    out: list[str] = []
    left: list[str] = []
    right: list[str] = []
    for line in lines:
        l_words = [w for w in line if w["x1"] <= gutter]
        r_words = [w for w in line if w["x0"] >= gutter]
        crosses = len(l_words) + len(r_words) < len(line)
        # A line whose words sit close together on both sides of the gutter is one full-width line.
        tight = l_words and r_words and (r_words[0]["x0"] - l_words[-1]["x1"]) < _COLUMN_MIN_GAP
        if crosses or tight:
            out += left + right
            left, right = [], []
            out.append(_join(line))
            continue
        if l_words:
            left.append(_join(l_words))
        if r_words:
            right.append(_join(r_words))
    out += left + right
    return "\n".join(out)


_COLUMN_MIN_GAP = 12.0   # points; wider than any normal space between words


def _group_lines(words: list[dict], tolerance: float = 3.0) -> list[list[dict]]:
    lines: list[list[dict]] = []
    for word in sorted(words, key=lambda w: (round(w["top"]), w["x0"])):
        if lines and abs(lines[-1][0]["top"] - word["top"]) <= tolerance:
            lines[-1].append(word)
        else:
            lines.append([word])
    return [sorted(line, key=lambda w: w["x0"]) for line in lines]


def _find_gutter(words: list[dict], lines: list[list[dict]], width: float) -> float | None:
    """Return the x of an empty vertical band between two text columns, or None."""
    best = None
    for step in range(int(width * 0.2), int(width * 0.8), 2):
        x = float(step)
        crossing = sum(1 for w in words if w["x0"] < x < w["x1"])
        left = sum(1 for w in words if w["x1"] <= x)
        right = len(words) - left - crossing
        if crossing > max(2, 0.05 * len(lines)):
            continue
        if left < 0.15 * len(words) or right < 0.15 * len(words):
            continue
        # The band around x must be empty (no word edge closer than half the minimum gap).
        half = _COLUMN_MIN_GAP / 2
        if any(x - half < w["x1"] <= x or x <= w["x0"] < x + half for w in words):
            continue
        # Both sides must run alongside each other down the page, not one above the other.
        left_tops = [w["top"] for w in words if w["x1"] <= x]
        right_tops = [w["top"] for w in words if w["x0"] >= x]
        overlap = min(max(left_tops), max(right_tops)) - max(min(left_tops), min(right_tops))
        text_height = max(w["bottom"] for w in words) - min(w["top"] for w in words)
        if text_height <= 0 or overlap < 0.3 * text_height:
            continue
        left_only = sum(1 for line in lines if all(w["x1"] <= x for w in line))
        right_only = sum(1 for line in lines if all(w["x0"] >= x for w in line))
        if left_only < 3 or right_only < 3:
            continue
        key = (crossing, -(left_only + right_only))
        if best is None or key < best[0]:
            best = (key, [x])
        elif key == best[0]:
            best[1].append(x)
    if best is None:
        return None
    candidates = best[1]
    return candidates[len(candidates) // 2]


def _join(words: list[dict]) -> str:
    return " ".join(w["text"] for w in words)


def _is_password_error(exc: BaseException) -> bool:
    seen = exc
    while seen is not None:
        if isinstance(seen, PDFPasswordIncorrect):
            return True
        if any(isinstance(arg, PDFPasswordIncorrect) for arg in getattr(seen, "args", ())):
            return True
        seen = seen.__cause__ or seen.__context__
    return "password" in str(exc).lower()


def _ocr_page(page, config: ExtractionConfig) -> str:
    """OCR one page with the Tesseract binary (master spec §6: OCR fallback = Tesseract)."""
    image = page.to_image(resolution=config.ocr_dpi).original
    buf = io.BytesIO()
    image.save(buf, format="PNG")
    try:
        result = subprocess.run(
            ["tesseract", "stdin", "stdout", "-l", "eng"],
            input=buf.getvalue(),
            capture_output=True,
            timeout=config.ocr_timeout_seconds,
            check=True,
        )
    except (subprocess.SubprocessError, OSError):
        return ""
    return result.stdout.decode("utf-8", errors="ignore")


# --------------------------------------------------------------------------- DOCX

def _extract_docx(data: bytes):
    try:
        document = docx.Document(io.BytesIO(data))
    except Exception:
        raise errors.CVProcessingError(errors.FILE_CORRUPTED, {"reason": "unreadable_docx"}) from None

    blocks: list[str] = []
    seen_parts: set[int] = set()

    # Headers often hold the name, email and GitHub/LinkedIn links in CV templates.
    for section in document.sections:
        for part in (section.header, section.first_page_header):
            if part is None or part.is_linked_to_previous:
                continue
            element = part._element
            if id(element) in seen_parts:
                continue
            seen_parts.add(id(element))
            blocks.extend(_paragraph_texts(element))

    # All paragraphs in document order, including those inside tables and text boxes.
    blocks.extend(_paragraph_texts(document.element.body))

    for section in document.sections:
        part = section.footer
        if part is not None and not part.is_linked_to_previous and id(part._element) not in seen_parts:
            seen_parts.add(id(part._element))
            blocks.extend(_paragraph_texts(part._element))

    links = [
        rel.target_ref
        for rel in document.part.rels.values()
        if rel.reltype.endswith("/hyperlink") and rel.is_external
    ]
    return "\n".join(blocks), links, []


def _paragraph_texts(root) -> list[str]:
    fallback_tag = "{http://schemas.openxmlformats.org/markup-compatibility/2006}Fallback"
    texts = []
    for p in root.iter(qn("w:p")):
        # Text boxes are stored twice (mc:Choice + mc:Fallback); keep only the Choice copy.
        if any(ancestor.tag == fallback_tag for ancestor in p.iterancestors()):
            continue
        parts = []
        for node in p.iter(qn("w:t"), qn("w:tab"), qn("w:br"), qn("w:cr")):
            # A text box is a paragraph nested inside this paragraph; it is read on its own turn.
            if next(node.iterancestors(qn("w:p"))) is not p:
                continue
            if node.tag == qn("w:t"):
                parts.append(node.text or "")
            elif node.tag == qn("w:tab"):
                parts.append("\t")
            else:
                parts.append("\n")
        texts.append("".join(parts))
    return texts


# --------------------------------------------------------------------------- cleaning

def normalize_text(raw: str) -> tuple[str, list[str]]:
    """Unicode-normalize and tidy text while keeping line breaks (section detection needs them)."""
    warnings = []
    if _CID_RE.search(raw):
        warnings.append(WARN_UNREADABLE_GLYPHS)
        raw = _CID_RE.sub("", raw)

    # Word/Symbol-font bullets live in the Unicode private-use area; map them before control
    # and private-use characters are stripped below.
    raw = raw.translate({0xF0B7: "•", 0xF0A7: "•", 0xF076: "•", 0xF0D8: "•"})
    text = unicodedata.normalize("NFKC", raw)          # also splits ligatures like "ﬁ" -> "fi"
    text = text.replace("\r\n", "\n").replace("\r", "\n").replace(" ", " ")
    text = text.replace("️", "").replace("︎", "")   # emoji variation selectors
    text = "".join(ch for ch in text if ch in "\n\t" or unicodedata.category(ch)[0] != "C")

    lines = []
    for line in text.split("\n"):
        line = re.sub(r"[ \t]+", " ", line).strip()
        line = _BULLET_RE.sub("- ", line) if line else line
        lines.append(line)
    text = re.sub(r"\n{3,}", "\n\n", "\n".join(lines)).strip()
    return text, warnings


def _check_english(text: str, config: ExtractionConfig) -> None:
    letters = [ch for ch in text if ch.isalpha()]
    if not letters:
        return
    arabic = sum(1 for ch in letters if _ARABIC_RE.match(ch))
    ratio = arabic / len(letters)
    if ratio > config.max_arabic_letter_ratio:
        raise errors.CVProcessingError(errors.CV_NOT_ENGLISH, {"arabic_letter_ratio": round(ratio, 2)})


def _dedupe(items: list[str]) -> list[str]:
    return list(dict.fromkeys(items))


def _dedupe_links(links: list[str]) -> list[str]:
    cleaned = {}
    for link in links:
        link = link.strip().rstrip(".,;:")
        if not link:
            continue
        key = re.sub(r"^(https?://)?(www\.)?", "", link.lower()).rstrip("/")
        cleaned.setdefault(key, link)
    return list(cleaned.values())
