from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from app.config import settings
from app.database import ensure_schema
from app.models import AgentRun, AgentStep, EvidenceProfileRow, JobAd, User, UserLlmSettings  # noqa: F401
from app.models.usage import UsageEvent  # noqa: F401
from app.routers import auth, health, jobs, pdf, profile, settings as settings_router


@asynccontextmanager
async def lifespan(_app: FastAPI):
    ensure_schema()
    yield


app = FastAPI(title="رزومه‌یار", version="0.1.0", lifespan=lifespan)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origin_list,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

@app.exception_handler(RequestValidationError)
async def validation_handler(_request: Request, _exc: RequestValidationError):
    return JSONResponse(status_code=422, content={"detail": "ورودی نامعتبر است"})


app.include_router(health.router)
app.include_router(auth.router)
app.include_router(pdf.router)
app.include_router(profile.router)
app.include_router(jobs.router)
app.include_router(settings_router.router)
