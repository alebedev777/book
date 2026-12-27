from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from app.config import get_settings
from app.db import engine
from app.errors import AppError
from app.models import Base
from app.observability import configure_langfuse
from app.routers import account, assets, catalog, characters, child_context, orders, payments, extras, portraits, theme_dialog
from app.schema_patches import apply_schema_patches
from app.storage import ensure_bucket


@asynccontextmanager
async def lifespan(app: FastAPI):
    configure_langfuse()
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
        await conn.run_sync(apply_schema_patches)
    ensure_bucket()
    yield


def create_app() -> FastAPI:
    settings = get_settings()
    app = FastAPI(title="Book API", lifespan=lifespan)
    app.add_middleware(
        CORSMiddleware,
        allow_origins=["*"],
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    @app.exception_handler(AppError)
    async def app_error_handler(_request: Request, exc: AppError):
        return JSONResponse(status_code=exc.status_code, content={"detail": exc.detail})
    app.include_router(catalog.router)
    app.include_router(assets.router)
    app.include_router(characters.router)
    app.include_router(child_context.router)
    app.include_router(orders.router)
    app.include_router(account.router)
    app.include_router(payments.router)
    app.include_router(extras.router)
    app.include_router(portraits.router)
    app.include_router(theme_dialog.router)

    @app.get("/health")
    async def health():
        return {"status": "ok", "mini_app_url": settings.mini_app_url}

    return app


app = create_app()