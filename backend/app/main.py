"""Application factory: API, security middleware, scheduler and the built front end."""

import logging
from contextlib import asynccontextmanager
from datetime import datetime
from urllib.parse import urlsplit

from alembic import command
from alembic.config import Config
from apscheduler.schedulers.background import BackgroundScheduler
from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from sqlalchemy import delete, text
from starlette.middleware.trustedhost import TrustedHostMiddleware

from . import auth, products
from .backup import backup
from .config import BACKEND_DIR, ROOT, Settings, get_settings
from .db import EmailToken, LoginSession, make_engine, make_session_factory, utcnow
from .security import RateLimiter
from .service import TrackerService

DIST = ROOT / "frontend" / "dist"
CSP = (
    "default-src 'self'; img-src 'self' https: http: data:; style-src 'self' 'unsafe-inline'; "
    "object-src 'none'; base-uri 'self'; frame-ancestors 'none'; form-action 'self'"
)


def migrate(database_url: str) -> None:
    config = Config()
    config.set_main_option("script_location", str(BACKEND_DIR / "migrations"))
    config.set_main_option("sqlalchemy.url", database_url.replace("%", "%%"))
    command.upgrade(config, "head")


def build_scheduler(service: TrackerService, scheduler) -> None:
    """Every minute, check the products that are due."""

    def cleanup() -> None:
        with service.sessions.begin() as db:
            db.execute(delete(LoginSession).where(LoginSession.expires_at < utcnow()))
            db.execute(delete(EmailToken).where(EmailToken.expires_at < utcnow()))

    options = {"max_instances": 1, "coalesce": True, "misfire_grace_time": None}
    scheduler.add_job(
        backup,
        "interval",
        hours=24,
        args=[service.settings.database_url],
        next_run_time=datetime.now().astimezone(),
        **options,
    )
    scheduler.add_job(
        service.run_due_checks, "interval", minutes=1, next_run_time=datetime.now().astimezone(), **options
    )
    scheduler.add_job(cleanup, "interval", hours=6, **options)


def create_app(settings: Settings | None = None, fetcher=None) -> FastAPI:
    settings = settings or get_settings()
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")
    logging.getLogger("apscheduler").setLevel(logging.WARNING)
    engine = make_engine(settings.database_url)  # also creates the SQLite folder
    migrate(settings.database_url)
    sessions = make_session_factory(engine)
    service = TrackerService(settings, sessions, fetcher)

    @asynccontextmanager
    async def lifespan(app: FastAPI):
        scheduler = None
        if settings.run_scheduler:
            scheduler = BackgroundScheduler()
            build_scheduler(service, scheduler)
            scheduler.start()
        yield
        if scheduler:
            scheduler.shutdown(wait=False)
        engine.dispose()

    app = FastAPI(
        title="Price Tracker",
        lifespan=lifespan,
        docs_url="/api/docs",
        redoc_url=None,
        openapi_url="/api/openapi.json",
    )
    app.state.settings = settings
    app.state.sessions = sessions
    app.state.service = service
    app.state.limiter = RateLimiter()

    @app.middleware("http")
    async def security(request: Request, call_next):
        # A custom header cannot be sent cross-site without CORS permission, which we never give.
        unsafe = request.method not in ("GET", "HEAD", "OPTIONS")
        if unsafe and request.headers.get("x-requested-with") != "price-tracker":
            return JSONResponse({"detail": "Missing request header."}, 403)
        response = await call_next(request)
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["Referrer-Policy"] = "no-referrer"
        if request.url.path != "/api/docs":
            response.headers["Content-Security-Policy"] = CSP
        if request.url.path.startswith("/api/"):
            response.headers["Cache-Control"] = "no-store"
        return response

    hosts = {"127.0.0.1", "localhost", urlsplit(settings.app_url).hostname or "localhost"}
    app.add_middleware(TrustedHostMiddleware, allowed_hosts=sorted(hosts))

    app.include_router(auth.router)
    app.include_router(products.router)

    @app.get("/api/health")
    def health():
        with engine.connect() as connection:
            connection.execute(text("SELECT 1"))
        return {"status": "ok"}

    if DIST.is_dir():
        app.mount("/assets", StaticFiles(directory=DIST / "assets"), name="assets")

    @app.get("/{path:path}", include_in_schema=False)
    def front_end(path: str):
        if path.startswith("api/"):
            raise HTTPException(404, "Not found.")
        if not (DIST / "index.html").is_file():
            raise HTTPException(503, "Front end not built. Run: npm run build (in frontend/).")
        return FileResponse(DIST / "index.html", headers={"Cache-Control": "no-cache"})

    return app
