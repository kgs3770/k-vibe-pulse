import json
import logging
import time
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import Depends, FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import FileResponse, JSONResponse
from sqlalchemy.orm import Session
from starlette.exceptions import HTTPException as StarletteHTTPException

from app.database import Base, engine, get_db
from app.routers import ingest, works
from app.routers.ingest import require_api_key
from app.seed import seed

logger = logging.getLogger("k_vibe_pulse")
logging.basicConfig(level=logging.INFO, format="%(message)s")

@asynccontextmanager
async def lifespan(_: FastAPI):
    Base.metadata.create_all(bind=engine)
    yield


app = FastAPI(
    title="K-Vibe Pulse",
    description="K-콘텐츠 글로벌 반응 분석 대시보드 백엔드",
    lifespan=lifespan,
)
app.include_router(ingest.router)
app.include_router(works.router)

STATIC_DIR = Path(__file__).parent / "static"


@app.middleware("http")
async def log_requests(request: Request, call_next):
    start = time.perf_counter()
    response = await call_next(request)
    logger.info(json.dumps({
        "method": request.method,
        "path": request.url.path,
        "status": response.status_code,
        "duration_ms": round((time.perf_counter() - start) * 1000, 1),
    }, ensure_ascii=False))
    return response


def error_response(status_code: int, message: str) -> JSONResponse:
    codes = {401: "unauthorized", 404: "not_found", 422: "validation_error"}
    return JSONResponse(
        status_code=status_code,
        content={"error": {"code": codes.get(status_code, "error"), "message": message}},
    )


@app.exception_handler(StarletteHTTPException)
async def http_exception_handler(_: Request, exc: StarletteHTTPException):
    return error_response(exc.status_code, str(exc.detail))


@app.exception_handler(RequestValidationError)
async def validation_exception_handler(_: Request, exc: RequestValidationError):
    return error_response(422, "; ".join(str(e["msg"]) for e in exc.errors()))


@app.get("/health")
def health():
    return {"status": "ok"}


@app.post("/api/admin/seed", dependencies=[Depends(require_api_key)])
def admin_seed(db: Session = Depends(get_db)):
    return seed(db)


@app.get("/")
@app.get("/dashboard")
def dashboard():
    return FileResponse(STATIC_DIR / "index.html", media_type="text/html")
