"""Builds test CV files in memory, so no real (personal) CV is ever stored in the repo."""

from __future__ import annotations

import io

import docx
import pytest
from docx.opc.constants import RELATIONSHIP_TYPE as RT
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from PIL import Image, ImageDraw, ImageFont
from reportlab.lib.pagesizes import A4
from reportlab.lib.pdfencrypt import StandardEncryption
from reportlab.lib.utils import ImageReader
from reportlab.pdfgen import canvas

SAMPLE_LINES = [
    "Test Student",
    "Computer Science student - Cairo",
    "github.com/test-student",
    "",
    "EDUCATION",
    "B.Sc. Computer Science, Expected 2027",
    "",
    "SKILLS",
    "Python, FastAPI, PostgreSQL, Docker, Git",
    "",
    "PROJECTS",
    "• Built a REST API with FastAPI serving 500 daily requests",
    "• Reduced query time by 40% using indexes",
]


def _pdf(pages: list[list[str]], encrypt: StandardEncryption | None = None, link: str | None = None) -> bytes:
    buf = io.BytesIO()
    c = canvas.Canvas(buf, pagesize=A4, encrypt=encrypt)
    for lines in pages:
        y = 800
        for line in lines:
            c.drawString(60, y, line)
            y -= 18
        if link:
            c.linkURL(link, (60, 600, 300, 620), relative=0)
        c.showPage()
    c.save()
    return buf.getvalue()


@pytest.fixture
def text_pdf() -> bytes:
    return _pdf([SAMPLE_LINES])


@pytest.fixture
def two_page_pdf() -> bytes:
    return _pdf([SAMPLE_LINES, ["EXPERIENCE", "Intern at a software company, Summer 2026"]])


@pytest.fixture
def pdf_with_link() -> bytes:
    return _pdf([SAMPLE_LINES], link="https://github.com/linked-student")


@pytest.fixture
def encrypted_pdf() -> bytes:
    return _pdf([SAMPLE_LINES], encrypt=StandardEncryption("user-pass", "owner-pass"))


@pytest.fixture
def blank_pdf() -> bytes:
    return _pdf([[]])


def _font(size: int):
    """A TrueType font on Linux or Windows; Pillow's built-in font when neither is there."""
    for path in ("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf", "C:/Windows/Fonts/arial.ttf", "DejaVuSans.ttf"):
        try:
            return ImageFont.truetype(path, size)
        except OSError:
            continue
    return ImageFont.load_default(size=size)


@pytest.fixture
def text_pdf_with_decorative_page() -> bytes:
    """A text CV made from a template whose last page holds only shapes and icons (eval week 4)."""
    buf = io.BytesIO()
    c = canvas.Canvas(buf, pagesize=A4)
    y = 800
    for line in SAMPLE_LINES:
        c.drawString(60, y, line)
        y -= 18
    c.showPage()
    c.setFillColorRGB(0.9, 0.35, 0.2)
    c.rect(0, 760, 300, 82, fill=1, stroke=0)
    c.setFillColorRGB(0.35, 0.1, 0.3)
    for i in range(4):
        c.roundRect(0, 420 - i * 40, 200, 28, 12, fill=1, stroke=0)
        c.circle(185, 434 - i * 40, 8, fill=0, stroke=1)
    c.rect(200, 0, 395, 60, fill=1, stroke=0)
    c.showPage()
    c.save()
    return buf.getvalue()


@pytest.fixture
def scanned_pdf() -> bytes:
    """A PDF that contains only an image of text, like a scanned CV."""
    font = _font(40)
    img = Image.new("RGB", (1654, 1100), "white")
    draw = ImageDraw.Draw(img)
    lines = ["EDUCATION", "Computer Science student at Benha University", "SKILLS", "Python Docker Git",
             "PROJECTS", "Built a REST API with FastAPI and PostgreSQL", "Wrote unit tests for the payment service",
             "EXPERIENCE", "Backend intern at a software company in Cairo", "Fixed bugs and reviewed pull requests"]
    for i, line in enumerate(lines):
        draw.text((80, 80 + i * 90), line, fill="black", font=font)
    buf = io.BytesIO()
    c = canvas.Canvas(buf, pagesize=A4)
    c.drawImage(ImageReader(img), 0, 400, width=595, height=396)
    c.showPage()
    c.save()
    return buf.getvalue()


def _add_hyperlink(paragraph, url: str, text: str) -> None:
    r_id = paragraph.part.relate_to(url, RT.HYPERLINK, is_external=True)
    link = OxmlElement("w:hyperlink")
    link.set(qn("r:id"), r_id)
    run = OxmlElement("w:r")
    t = OxmlElement("w:t")
    t.text = text
    run.append(t)
    link.append(run)
    paragraph._p.append(link)


def _docx_bytes(document) -> bytes:
    buf = io.BytesIO()
    document.save(buf)
    return buf.getvalue()


@pytest.fixture
def cv_docx() -> bytes:
    d = docx.Document()
    d.sections[0].header.paragraphs[0].text = "Test Student | test@example.com"
    for line in SAMPLE_LINES[4:9]:
        d.add_paragraph(line)
    table = d.add_table(rows=2, cols=2)
    table.cell(0, 0).text = "Languages"
    table.cell(0, 1).text = "Python, JavaScript"
    table.cell(1, 0).text = "Tools"
    table.cell(1, 1).text = "Docker, Git"
    p = d.add_paragraph("Portfolio: ")
    _add_hyperlink(p, "https://github.com/docx-student", "My GitHub")
    return _docx_bytes(d)


@pytest.fixture
def arabic_docx() -> bytes:
    d = docx.Document()
    for line in ["السيرة الذاتية", "طالب علوم حاسب في جامعة القاهرة", "المهارات: بايثون وقواعد البيانات",
                 "المشاريع: بناء تطبيق لإدارة المهام", "Python"]:
        d.add_paragraph(line)
    return _docx_bytes(d)


@pytest.fixture
def mostly_english_docx() -> bytes:
    d = docx.Document()
    for line in SAMPLE_LINES:
        d.add_paragraph(line)
    d.add_paragraph("اللغات: العربية")  # one Arabic line must not reject an English CV
    return _docx_bytes(d)


@pytest.fixture
def two_column_pdf() -> bytes:
    """Sidebar template: a narrow left column and a main right column whose lines are not aligned."""
    buf = io.BytesIO()
    c = canvas.Canvas(buf, pagesize=A4)
    c.setFont("Helvetica-Bold", 20)
    c.drawString(60, 800, "TEST STUDENT")
    c.setFont("Helvetica", 10)
    left = ["CONTACT", "Cairo, Egypt", "test@example.com", "SKILLS", "Python", "Docker", "Git"]
    right = ["SUMMARY", "Computer science student who builds backend services",
             "with FastAPI and PostgreSQL and enjoys testing.", "PROJECTS",
             "Task manager API serving 500 daily requests", "Library system with SQL reports"]
    for i, line in enumerate(left):
        c.drawString(60, 740 - i * 22, line)
    for i, line in enumerate(right):
        c.drawString(250, 735 - i * 17, line)
    c.showPage()
    c.save()
    return buf.getvalue()


@pytest.fixture
def one_column_dates_pdf() -> bytes:
    """Single-column CV with right-aligned dates: must NOT be split into columns."""
    buf = io.BytesIO()
    c = canvas.Canvas(buf, pagesize=A4)
    rows = [("EDUCATION", None), ("B.Sc. Computer Science, Benha University", "2023 - 2027"),
            ("EXPERIENCE", None), ("Backend intern building REST APIs", "2025"),
            ("Teaching assistant for programming labs", "2026"), ("SKILLS", None),
            ("Python, FastAPI, SQL, Git, Docker and Linux command line tools", None),
            ("Wrote unit tests with pytest and set up CI pipelines on GitHub", None)]
    for i, (text, date) in enumerate(rows):
        c.drawString(60, 780 - i * 20, text)
        if date:
            c.drawRightString(535, 780 - i * 20, date)
    c.showPage()
    c.save()
    return buf.getvalue()


@pytest.fixture
def textbox_docx() -> bytes:
    """A paragraph that contains a text box (a nested paragraph), as many CV templates do."""
    from docx.oxml import parse_xml
    d = docx.Document()
    outer = d.add_paragraph("Outer line")
    outer._p.append(parse_xml(
        '<w:r xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main">'
        "<w:pict><w:txbxContent><w:p><w:r><w:t>Text box line</w:t></w:r></w:p></w:txbxContent></w:pict></w:r>"
    ))
    for line in SAMPLE_LINES[4:]:
        d.add_paragraph(line)
    return _docx_bytes(d)


# ------------------------------------------------------------------ image CVs (SUP-5, D22)

from cv_images import image_bytes, make_cv_image  # noqa: E402  (shared with tests/test_cv_api.py)


@pytest.fixture
def cv_png() -> bytes:
    return image_bytes(make_cv_image(), "PNG")


@pytest.fixture
def cv_jpg() -> bytes:
    return image_bytes(make_cv_image(), "JPEG", quality=90)


@pytest.fixture
def blurry_jpg() -> bytes:
    """A photo too blurred to read well: more than 30% of its OCR words are uncertain (D21)."""
    return image_bytes(make_cv_image(blur=4.5), "JPEG", quality=60)
