"""
DRM Framework - Main Entry Point (Version corrigée)
"""
from contextlib import asynccontextmanager
from fastapi import FastAPI, Request
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates
from fastapi.middleware.cors import CORSMiddleware
from pathlib import Path

from core.config import get_settings
from core.logging import setup_logging, get_logger
from api.routes import router as api_router

BASE_DIR = Path(__file__).resolve().parent.parent

# Configuration Templates (créé une seule fois)
templates = Jinja2Templates(directory=str(BASE_DIR / "templates"))

@asynccontextmanager
async def lifespan(app: FastAPI):
    setup_logging()
    logger = get_logger(__name__)
    settings = get_settings()
    logger.info("drm_framework_started", chain_id=settings.CHAIN_ID)
    yield
    logger.info("drm_framework_shutdown")


def create_app() -> FastAPI:
    app = FastAPI(
        title="DRM Framework",
        version="1.0.0",
        lifespan=lifespan,
    )

    app.add_middleware(
        CORSMiddleware,
        allow_origins=["*"],
        allow_methods=["*"],
        allow_headers=["*"],
    )

    app.include_router(api_router)

    # Dashboard
    @app.get("/", include_in_schema=False)
    async def dashboard(request: Request):
        return templates.TemplateResponse(
            request,
            "dashboard.html",
            {"request": request},
        )

    # Static files
    static_path = BASE_DIR / "static"
    if static_path.exists():
        app.mount("/static", StaticFiles(directory=str(static_path)), name="static")

    return app


app = create_app()

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8000, reload=True)
