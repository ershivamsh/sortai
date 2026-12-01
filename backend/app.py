"""SortAI API — application factory.

Run from the repository root:
    python -m uvicorn backend.app:app --reload

Serves the JSON API under /api and (once web/ exists) the mobile-first client
at /.
"""

from pathlib import Path

from fastapi import FastAPI
from fastapi.staticfiles import StaticFiles

from backend.api import routes_admin, routes_auth, routes_collector, routes_meta, routes_recycler, routes_scans
from backend.database import SessionLocal, init_db
from backend.seed import seed_if_empty

API_VERSION = "0.1.0"


def create_app() -> FastAPI:
    from backend.config import settings

    init_db()
    if settings.seed_on_start:
        db = SessionLocal()
        try:
            seed_if_empty(db)
        finally:
            db.close()

    app = FastAPI(
        title="SortAI API",
        version=API_VERSION,
        docs_url="/api/docs",
        redoc_url=None,
        openapi_url="/api/openapi.json",
    )
    app.include_router(routes_meta.router)
    app.include_router(routes_auth.router)
    app.include_router(routes_scans.router)
    app.include_router(routes_collector.router)
    app.include_router(routes_recycler.router)
    app.include_router(routes_admin.router)

    @app.middleware("http")
    async def no_stale_client_assets(request, call_next):
        """Keep prototype clients current: never cache the shell or its assets."""
        response = await call_next(request)
        path = request.url.path
        if path == "/" or path.endswith(".html") or path.startswith(("/js/", "/css/")):
            response.headers["Cache-Control"] = "no-store"
        return response

    web_dir = Path(__file__).resolve().parent.parent / "web"
    if web_dir.is_dir():
        app.mount("/", StaticFiles(directory=str(web_dir), html=True), name="web")

    return app


app = create_app()
