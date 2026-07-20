import logging
from pathlib import Path
from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from contextlib import asynccontextmanager
from slowapi import _rate_limit_exceeded_handler
from slowapi.errors import RateLimitExceeded
from slowapi.middleware import SlowAPIMiddleware

from app.config import get_settings
from app.database import engine, Base
from app.rate_limit import limiter
from app.api.v1 import jobs as jobs_router
from app.middleware.request_id import RequestIDMiddleware, RequestIDFilter

settings = get_settings()

_log_handler = logging.StreamHandler()
_log_handler.setFormatter(
    logging.Formatter("%(asctime)s - %(name)s - %(levelname)s - [%(request_id)s] - %(message)s")
)
# Filters must live on the handler, not the root logger: propagated records
# from child loggers only run through Logger.filter() at their own level,
# not the root's — attaching here is what makes it apply to every logger.
_log_handler.addFilter(RequestIDFilter())
logging.basicConfig(level=settings.LOG_LEVEL, handlers=[_log_handler])
logger = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI):
    # Startup
    logger.info("Creating database tables...")
    # Base.metadata.create_all(bind=engine)

    # Ensure output directory exists
    output_dir = Path(settings.OUTPUT_DIR)
    output_dir.mkdir(parents=True, exist_ok=True)
    logger.info(f"Output directory ready: {output_dir}")

    logger.info("Application startup complete")
    yield

    # Shutdown
    logger.info("Application shutdown")


app = FastAPI(
    title="Web Scraping Service",
    description="Queue-based web scraping service with Celery workers",
    version="1.0.0",
    lifespan=lifespan,
)

app.state.limiter = limiter
app.add_exception_handler(RateLimitExceeded, _rate_limit_exceeded_handler)
app.add_middleware(SlowAPIMiddleware)

# CORS
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.allowed_origins_list,
    allow_credentials=True,
    allow_methods=["GET", "POST"],
    allow_headers=["Content-Type", "X-API-Key", "X-Request-ID"],
    expose_headers=["X-Request-ID"],
)

# Added last so it's the outermost middleware — the request ID is set
# before anything else (including CORS/rate-limit handling) runs, and the
# response header is added after everything else has finished.
app.add_middleware(RequestIDMiddleware)

# Routes
app.include_router(jobs_router.router, prefix="/api/v1")


@app.get("/health")
def health_check():
    return {
        "status": "ok",
        "service": "web-scraping-service",
        "version": "1.0.0",
    }


if __name__ == "__main__":
    import uvicorn
    uvicorn.run(
        "app.main:app",
        host=settings.API_HOST,
        port=settings.API_PORT,
        reload=False,
        log_level=settings.LOG_LEVEL.lower(),
    )