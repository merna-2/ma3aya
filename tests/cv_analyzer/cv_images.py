"""Image CVs for the OCR tests (SUP-5, D22). A module of its own so tests/test_cv_api.py can use it."""

import io

from PIL import Image, ImageDraw, ImageFilter, ImageFont


IMAGE_CV_LINES = [
    "Test Student",
    "test@example.com | github.com/test-student",
    "SUMMARY",
    "Computer science student with strong writting skills.",   # a real typo, read clearly
    "EDUCATION",
    "B.Sc. Computer Science, Benha University 2027",
    "SKILLS",
    "Python, FastAPI, Docker, Git",
    "PROJECTS",
    "Built 12 REST API endpoints with FastAPI",
    "Cut response time by 35% with database indexes",
]


def make_cv_image(blur: float = 0.0, scale: float = 1.0):
    font = _font(40)
    img = Image.new("RGB", (1654, 120 + 80 * len(IMAGE_CV_LINES)), "white")
    draw = ImageDraw.Draw(img)
    for i, line in enumerate(IMAGE_CV_LINES):
        draw.text((80, 60 + i * 80), line, fill="black", font=font)
    if scale != 1.0:
        img = img.resize((int(img.width * scale), int(img.height * scale))).resize(img.size)
    if blur:
        img = img.filter(ImageFilter.GaussianBlur(blur))
    return img


def image_bytes(img, fmt: str, **kwargs) -> bytes:
    buf = io.BytesIO()
    img.save(buf, format=fmt, **kwargs)
    return buf.getvalue()




def _font(size: int):
    for path in ("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf", "C:/Windows/Fonts/arial.ttf", "DejaVuSans.ttf"):
        try:
            return ImageFont.truetype(path, size)
        except OSError:
            continue
    return ImageFont.load_default(size=size)
