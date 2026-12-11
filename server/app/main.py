from __future__ import annotations

import logging
from pathlib import Path

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles

from app.config import load_settings
from app.db import init_db
from app.errors import AppError
from app.routers.admin import router as admin_router
from app.routers.public import router as public_router
from app.seed import seed_presets

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s %(message)s")


def create_app() -> FastAPI:
    settings = load_settings()
    init_db(settings.database_path)
    seed_presets()
    app = FastAPI(title="装了吗", version="1.0.0")
    app.state.settings = settings
    app.add_middleware(
        CORSMiddleware,
        allow_origins=["*"],
        allow_methods=["*"],
        allow_headers=["*"],
    )

    @app.exception_handler(AppError)
    async def handle_app_error(_, exc: AppError):
        return JSONResponse(status_code=exc.status, content={"detail": exc.message})

    @app.get("/")
    def root():
        return {"name": "装了吗", "slogan": "今天你装了吗", "docs": "/docs", "admin": "/admin/"}

    app.include_router(public_router)
    app.include_router(admin_router)
    admin_dir = Path(__file__).resolve().parents[1] / "static" / "admin"
    if admin_dir.exists():
        app.mount("/admin", StaticFiles(directory=admin_dir, html=True), name="admin")
    return app


app = create_app()
