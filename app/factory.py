from __future__ import annotations

from pathlib import Path

from fastapi import FastAPI
from fastapi.staticfiles import StaticFiles

from .config import ROOT_DIR, Settings
from .db import SQLiteDatabase
from .repositories import build_repositories
from .seed import seed_database
from .services.bot import BotService
from .services.nim import NimClient
from .routers.admin import router as admin_router
from .routers.webhooks import router as webhooks_router


def create_app(settings: Settings | None = None, nim_client: NimClient | None = None) -> FastAPI:
    resolved_settings = settings or Settings.from_env()
    database = SQLiteDatabase(
        path=resolved_settings.db_path,
        migrations_dir=ROOT_DIR / "app" / "migrations",
    )
    database.initialize()
    repositories = build_repositories(database)
    seed_database(repositories, resolved_settings)

    service = BotService(
        settings=resolved_settings,
        repositories=repositories,
        nim_client=nim_client or NimClient(resolved_settings),
    )

    app = FastAPI(title=resolved_settings.app_name)
    app.state.settings = resolved_settings
    app.state.database = database
    app.state.repositories = repositories
    app.state.bot_service = service

    static_dir = Path(__file__).resolve().parent / "static"
    app.mount("/static", StaticFiles(directory=str(static_dir)), name="static")
    app.include_router(admin_router)
    app.include_router(webhooks_router)

    @app.get("/health")
    def health() -> dict[str, object]:
        return {
            "status": "ok",
            "store_name": resolved_settings.store_name,
            "database": str(resolved_settings.db_path),
        }

    return app

