from pathlib import Path

from fastapi import FastAPI, Request
from fastapi.responses import FileResponse, JSONResponse, Response
from fastapi.staticfiles import StaticFiles

from backend.routers import analytics, applications, auth, checklist, interviews, logos, profile
from backend.services.errors import ServiceError

FRONTEND_DIR = Path(__file__).resolve().parent.parent / "frontend"
INDEX_FILE = FRONTEND_DIR / "index.html"

app = FastAPI(title="Internship Application Tracker", version="1.0.0")
app.include_router(auth.router)
app.include_router(profile.router)
app.include_router(applications.router)
app.include_router(checklist.router)
app.include_router(interviews.router)
app.include_router(interviews.upcoming_router)
app.include_router(logos.router)
app.include_router(analytics.router)


@app.exception_handler(ServiceError)
def handle_service_error(request: Request, error: ServiceError) -> JSONResponse:
    return JSONResponse(status_code=error.status_code, content={"detail": error.detail})


if FRONTEND_DIR.is_dir():
    app.mount("/static", StaticFiles(directory=FRONTEND_DIR), name="static")


@app.get("/", include_in_schema=False)
def index() -> Response:
    if not INDEX_FILE.is_file():
        return JSONResponse(status_code=404, content={"detail": "Frontend is not built yet."})
    return FileResponse(INDEX_FILE)
