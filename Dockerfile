FROM python:3.13-slim
WORKDIR /app
ENV PYTHONUNBUFFERED=1 PYTHONDONTWRITEBYTECODE=1
# OCR for scanned PDFs and PNG/JPG CVs (SUP-5, D22). English only: CVs must be in English (master spec §4.1).
RUN apt-get update \
    && apt-get install -y --no-install-recommends tesseract-ocr tesseract-ocr-eng \
    && rm -rf /var/lib/apt/lists/*
COPY requirements.txt requirements-dev.txt ./
RUN pip install --no-cache-dir -r requirements-dev.txt
COPY app ./app
COPY cv_analyzer ./cv_analyzer
COPY migrations ./migrations
COPY alembic.ini ./
COPY tests ./tests
COPY scripts ./scripts
COPY docs ./docs
RUN useradd --create-home appuser
RUN chown -R appuser:appuser /app/docs
USER appuser
CMD ["python", "-m", "app.run"]
