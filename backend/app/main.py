import logging
import time
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from app import config, metrics, state
from app.routes import dataset, models, overview, performance, pipeline, users, v2

log = logging.getLogger("uvicorn.error")


@asynccontextmanager
async def lifespan(app: FastAPI):
    t0 = time.time()
    s = state.load()
    log.info("Đã nạp dữ liệu trong %.1fs — %d ratings, %d sản phẩm có metadata, Mahout: %s",
             time.time() - t0, len(s.dataset.ratings), len(s.products.products), s.mahout.info())
    yield


app = FastAPI(
    title="Big Data Recommender API",
    description="Amazon Cell Phones & Accessories — HDFS + Apache Spark + MLlib ALS. "
                "Mọi số liệu đọc từ results/ và data/ của project.",
    version="1.0.0",
    lifespan=lifespan,
)
app.add_middleware(CORSMiddleware, allow_origin_regex=config.CORS_ORIGIN_REGEX,
                   allow_methods=["GET"], allow_headers=["*"])


@app.exception_handler(FileNotFoundError)
async def missing_artifact(_: Request, exc: FileNotFoundError) -> JSONResponse:
    return JSONResponse(status_code=503, content={"detail": str(exc)})


@app.exception_handler(Exception)
async def unexpected(_: Request, exc: Exception) -> JSONResponse:
    log.exception("Lỗi không mong đợi")
    return JSONResponse(status_code=500, content={"detail": f"{type(exc).__name__}: {exc}"})


@app.get("/api/health", tags=["health"])
def health() -> dict:
    s = state.get()
    return {"status": "ok", "recommender": s.recommender.info(), "products": s.products.info()}


@app.middleware("http")
async def measure(request: Request, call_next):
    t0 = time.perf_counter()
    status = 500
    try:
        response = await call_next(request)
        status = response.status_code
        return response
    finally:
        metrics.record(request.url.path, status, (time.perf_counter() - t0) * 1000)


for r in (overview, dataset, pipeline, models, users, performance, v2):
    app.include_router(r.router)
