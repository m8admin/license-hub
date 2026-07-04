import logging
from pathlib import Path
from contextlib import asynccontextmanager
from fastapi import FastAPI
from fastapi.staticfiles import StaticFiles
from fastapi.responses import FileResponse
from app.database import init_db
from app.api.auth import router as auth_router
from app.api.vendors import router as vendors_router
from app.api.providers import router as providers_router
from app.api.products import router as products_router
from app.api.plans import router as plans_router
from app.api.licenses import router as licenses_router
from app.api.prices import router as prices_router
from app.api.assignments import router as assignments_router
from app.api.analytics import router as analytics_router
from app.api.backup import router as backup_router
from app.jobs.scheduler import setup_scheduler

logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s] %(message)s")
logger = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI):
    logger.info("Starting License Hub...")
    init_db()
    logger.info("Database initialized")
    setup_scheduler()
    yield
    logger.info("Shutting down...")


app = FastAPI(title="License Hub", lifespan=lifespan)


@app.middleware("http")
async def no_cache_static(request, call_next):
    response = await call_next(request)
    if request.url.path.startswith("/static/"):
        response.headers["Cache-Control"] = "no-cache"
    return response

app.include_router(auth_router)
app.include_router(vendors_router)
app.include_router(providers_router)
app.include_router(products_router)
app.include_router(plans_router)
app.include_router(licenses_router)
app.include_router(prices_router)
app.include_router(assignments_router)
app.include_router(analytics_router)
app.include_router(backup_router)


@app.get("/health")
def health():
    return {"status": "ok"}


STATIC_DIR = Path(__file__).resolve().parent / "dashboard" / "static"
app.mount("/static", StaticFiles(directory=str(STATIC_DIR)), name="static")


@app.get("/")
def index():
    return FileResponse(str(STATIC_DIR / "index.html"))
