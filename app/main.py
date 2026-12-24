from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError

from app import auth
from app.api_examples import install_api_examples
from app.database import DB, make_session_factory
from app.errors import APIError, errors, install_handlers
from app.settings import Settings


def create_app(settings: Settings | None = None, *, include_examples: bool = True):
    settings = settings or Settings.from_env()
    if len(settings.jwt_secret.encode()) < 32:
        raise ValueError("JWT_SECRET must be at least 32 bytes")
    app = FastAPI(
        title="Ma3aya Backend",
        version=f"{settings.release}.0.0",
        description="Student career guidance API. Sign in and paste the access token into Authorize.",
        swagger_ui_parameters={"persistAuthorization": False},
    )
    app.state.settings = settings
    app.state.session_factory = make_session_factory(settings.database_url)
    app.add_middleware(
        CORSMiddleware, allow_origins=settings.cors_origins,
        allow_methods=["GET", "POST", "PUT", "PATCH"], allow_headers=["Authorization", "Content-Type"],
    )
    install_handlers(app)

    @app.get("/health", tags=["System"], responses=errors(503))
    def health(db: DB) -> dict[str, str | int]:
        try:
            db.execute(text("SELECT 1"))
        except SQLAlchemyError as exc:
            raise APIError(503, "database_unavailable", "Database is unavailable.") from exc
        return {"status": "ok", "database": "ok", "release": settings.release}

    app.include_router(auth.router, prefix="/api/v1")
    if settings.release >= 2:
        from app import assessment, gap, journey

        for router in (journey.router, assessment.router, gap.router):
            app.include_router(router, prefix="/api/v1")
    if settings.release >= 3:
        from app import cv, readiness, roadmap

        app.include_router(roadmap.router, prefix="/api/v1")
        app.include_router(cv.router, prefix="/api/v1")
        app.include_router(readiness.router, prefix="/api/v1")
    if settings.release >= 4:
        from app import mentor

        app.state.mentor_engine = mentor.build_engine(app.state.session_factory)
        app.include_router(mentor.router, prefix="/api/v1")
    if include_examples:
        install_api_examples(app)
    return app
