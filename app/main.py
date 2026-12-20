"""FoundIt - Smart Community Lost-and-Found Network (FastAPI entry point)."""
import asyncio
import mimetypes
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles

from app import config
from app.db.database import SessionLocal, init_db
from app.errors import DomainError
from app.routers import admin, analytics, claims, items, matches
from app.services import privacy


async def _expiry_loop():
    while True:
        try:
            with SessionLocal() as db:
                privacy.expire_old_items(db)
        except Exception as exc:          # never let the housekeeping loop die
            print("expiry loop error:", exc)
        await asyncio.sleep(6 * 3600)


@asynccontextmanager
async def lifespan(_app: FastAPI):
    init_db()
    task = asyncio.create_task(_expiry_loop())
    yield
    task.cancel()


# Register the file types we serve explicitly. Windows only knows what its registry lists (no .woff2/.webp, and a
# broken .js entry can make browsers refuse scripts under X-Content-Type-Options: nosniff), so never rely on the OS.
for _ext, _type in {".woff2": "font/woff2", ".webp": "image/webp", ".svg": "image/svg+xml", ".js": "text/javascript",
                    ".css": "text/css", ".json": "application/json", ".html": "text/html", ".png": "image/png"}.items():
    mimetypes.add_type(_type, _ext)

app = FastAPI(title="FoundIt", version="1.0.0", lifespan=lifespan,
              description="Smart Community Lost-and-Found Network - multimodal matching with explainable scores.")


@app.exception_handler(DomainError)
async def domain_error_handler(_req: Request, exc: DomainError):
    return JSONResponse({"detail": exc.message}, status_code=exc.status)


@app.middleware("http")
async def security_headers(request: Request, call_next):
    resp = await call_next(request)
    resp.headers.setdefault("X-Content-Type-Options", "nosniff")
    resp.headers.setdefault("X-Frame-Options", "DENY")
    resp.headers.setdefault("Referrer-Policy", "same-origin")
    resp.headers.setdefault(
        "Content-Security-Policy",
        "default-src 'self'; img-src 'self' data: blob:; style-src 'self' 'unsafe-inline'; "
        "connect-src 'self'; frame-ancestors 'none'")
    return resp


@app.get("/health", tags=["system"])
def health():
    return {"status": "ok", "app": "FoundIt", "version": app.version}


for r in (items.router, matches.router, claims.router, analytics.router, admin.router):
    app.include_router(r)

# Mounted last so the API routes win. html=True serves index.html at "/".
app.mount("/", StaticFiles(directory=config.STATIC_DIR, html=True), name="static")
