from pathlib import Path
from fastapi import APIRouter, FastAPI
from fastapi.staticfiles import StaticFiles

from app.config import get_settings
from app.routes import eligibility, jobs, meta, referrals, verify

app = FastAPI(
    title="JobIntel API",
    description="All-company job discovery, scam auditing, resume eligibility, and referral/outreach finder powered by LangGraph + Gemini 3.5 Flash-Lite.",
    version="1.0.0",
)

health_router = APIRouter(prefix="/api", tags=["Health"])


@health_router.get("/health")
async def health_check():
    return {"status": "ok", "model": get_settings().GEMINI_MODEL}


app.include_router(health_router)
app.include_router(meta.router)
app.include_router(jobs.router)
app.include_router(verify.router)
app.include_router(eligibility.router)
app.include_router(referrals.router)

STATIC_DIR = Path(__file__).resolve().parent.parent / "static"
STATIC_DIR.mkdir(parents=True, exist_ok=True)
app.mount("/", StaticFiles(directory=str(STATIC_DIR), html=True), name="static")