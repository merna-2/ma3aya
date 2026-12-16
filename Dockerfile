FROM python:3.13-slim
WORKDIR /app
ENV PYTHONUNBUFFERED=1 PYTHONDONTWRITEBYTECODE=1
COPY requirements.txt requirements-dev.txt ./
RUN pip install --no-cache-dir -r requirements-dev.txt
COPY app ./app
COPY migrations ./migrations
COPY alembic.ini ./
COPY tests ./tests
RUN useradd --create-home appuser
USER appuser
CMD ["python", "-m", "app.run"]
