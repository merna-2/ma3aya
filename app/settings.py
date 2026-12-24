import os
from dataclasses import dataclass

from sqlalchemy import URL

REVISIONS = {1: "0001_auth", 2: "0002_student_journey", 3: "0007_cv_analyzer", 4: "0008_mentor"}


@dataclass(frozen=True)
class Settings:
    release: int
    database_url: str | URL
    jwt_secret: str
    cors_origins: list[str]

    @classmethod
    def from_env(cls):
        release = int(os.getenv("BACKEND_RELEASE", "3"))
        if release not in REVISIONS:
            raise ValueError("BACKEND_RELEASE must be 1, 2, 3 or 4")
        database_url = os.getenv("DATABASE_URL") or URL.create(
            "postgresql+psycopg",
            username=os.getenv("POSTGRES_USER", "ma3aya"),
            password=os.getenv("POSTGRES_PASSWORD", "ma3aya_local_db"),
            host=os.getenv("POSTGRES_HOST", "localhost"),
            database=os.getenv("POSTGRES_DB", "ma3aya"),
        )
        origins = os.getenv("CORS_ORIGINS", "http://localhost:5173,http://localhost:3000")
        return cls(
            release=release,
            database_url=database_url,
            jwt_secret=os.getenv("JWT_SECRET", "only-for-local-development-please-replace-early"),
            cors_origins=[origin.strip() for origin in origins.split(",") if origin.strip()],
        )
