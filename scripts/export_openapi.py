"""Run from backend with python -m scripts.export_openapi."""

import json
from dataclasses import replace
from pathlib import Path

from app.main import create_app
from app.settings import REVISIONS, Settings

settings = Settings.from_env()
docs = Path(__file__).resolve().parents[1] / "docs"
for release in REVISIONS:
    schema = create_app(replace(settings, release=release)).openapi()
    (docs / f"openapi-v{release}.json").write_text(
        json.dumps(schema, ensure_ascii=False, indent=2) + "\n", encoding="utf-8",
    )
