from typing import Optional
from fastapi import APIRouter, File, Form, HTTPException, UploadFile
from pydantic import HttpUrl, TypeAdapter

from app.graphs.verify_graph import verify_graph
from app.schemas import FakeJobVerdict, JobVerifyRequest, JobVerifyResponse
from app.services.resume_parser import extract_text_from_upload

router = APIRouter(prefix="/api/jobs", tags=["Fake Job Detector"])
_url_validator = TypeAdapter(HttpUrl)


async def _run_verify(job_url: Optional[str], claimed_company: Optional[str], job_text: Optional[str]) -> JobVerifyResponse:
    try:
        res = await verify_graph.ainvoke({
            "job_url": job_url, "claimed_company": claimed_company, "job_text_override": job_text,
            "input_mode": "URL", "scrape_blocked": False, "final_url": job_url, "domain": "",
            "http_status": None, "is_trusted_domain": False, "is_expired": False, "is_dead": False,
            "page_title": "", "page_text": "", "deterministic_flags": [], "web_reputation_snippets": [], "verdict": None,
        })
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    except Exception as exc:
        raise HTTPException(status_code=500, detail=f"Verification failed: {exc}") from exc

    return JobVerifyResponse(
        job_url=job_url, final_url=res["final_url"], input_mode=res["input_mode"],
        scrape_blocked=res["scrape_blocked"], http_status=res["http_status"],
        deterministic_flags=res["deterministic_flags"], result=FakeJobVerdict(**res["verdict"]),
    )


@router.post("/verify", response_model=JobVerifyResponse)
async def verify_job_json(payload: JobVerifyRequest):
    if not payload.job_url and not (payload.job_text and len(payload.job_text.strip()) >= 40):
        raise HTTPException(status_code=422, detail="Provide job_url or at least 40 characters of job_text.")
    return await _run_verify(str(payload.job_url) if payload.job_url else None, payload.claimed_company, payload.job_text)


@router.post("/verify/upload", response_model=JobVerifyResponse)
async def verify_job_multipart(
    job_url: Optional[str] = Form(default=None),
    claimed_company: Optional[str] = Form(default=None),
    job_text: Optional[str] = Form(default=None),
    job_file: Optional[UploadFile] = File(default=None),
):
    validated_url = None
    if job_url and job_url.strip():
        try:
            validated_url = str(_url_validator.validate_python(job_url.strip()))
        except Exception as exc:
            raise HTTPException(status_code=422, detail="Invalid job_url provided.") from exc

    parsed_text = None
    if job_file is not None and job_file.filename:
        try:
            parsed_text = await extract_text_from_upload(job_file, doc_label="job post file")
        except ValueError as exc:
            raise HTTPException(status_code=422, detail=str(exc)) from exc
    elif job_text and len(job_text.strip()) >= 40:
        parsed_text = job_text.strip()

    if not validated_url and not parsed_text:
        raise HTTPException(status_code=422, detail="Provide a job_url, paste job text (40+ chars), or upload a .pdf/.docx/.doc/.txt file.")
    return await _run_verify(validated_url, claimed_company.strip() if claimed_company else None, parsed_text)