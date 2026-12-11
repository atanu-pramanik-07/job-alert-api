from typing import Optional
from fastapi import APIRouter, File, Form, HTTPException, UploadFile
from pydantic import HttpUrl, TypeAdapter

from app.graphs.eligibility_graph import eligibility_graph
from app.schemas import EligibilityResponse, EligibilityTextRequest, EligibilityVerdict, ExtractedJDRequirements
from app.services.resume_parser import extract_text_from_upload

router = APIRouter(prefix="/api/jobs", tags=["Resume Eligibility"])
_url_validator = TypeAdapter(HttpUrl)


async def _run_eligibility(job_url: Optional[str], job_text: Optional[str], resume_text: str) -> EligibilityResponse:
    try:
        res = await eligibility_graph.ainvoke({
            "job_url": job_url, "job_text_override": job_text, "resume_text": resume_text,
            "input_mode": "URL", "job_text": "", "job_title_hint": "",
            "authenticity_warning": None, "extracted_requirements": None, "evaluation": None,
        })
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    except Exception as exc:
        raise HTTPException(status_code=500, detail=f"Eligibility evaluation failed: {exc}") from exc

    return EligibilityResponse(
        job_url=job_url, input_mode=res["input_mode"],
        job_authenticity_warning=res["authenticity_warning"],
        extracted_requirements=ExtractedJDRequirements(**res["extracted_requirements"]),
        evaluation=EligibilityVerdict(**res["evaluation"]),
    )


@router.post("/eligibility", response_model=EligibilityResponse)
async def check_eligibility_upload(
    job_url: Optional[str] = Form(default=None),
    job_text: Optional[str] = Form(default=None),
    job_file: Optional[UploadFile] = File(default=None),
    resume_file: Optional[UploadFile] = File(default=None),
    resume_text: Optional[str] = Form(default=None),
):
    validated_url = None
    if job_url and job_url.strip():
        try:
            validated_url = str(_url_validator.validate_python(job_url.strip()))
        except Exception as exc:
            raise HTTPException(status_code=422, detail="Invalid job_url provided.") from exc

    parsed_jd = None
    if job_file is not None and job_file.filename:
        try:
            parsed_jd = await extract_text_from_upload(job_file, doc_label="job post file")
        except ValueError as exc:
            raise HTTPException(status_code=422, detail=str(exc)) from exc
    elif job_text and len(job_text.strip()) >= 40:
        parsed_jd = job_text.strip()

    if not validated_url and not parsed_jd:
        raise HTTPException(status_code=422, detail="Provide a job_url, pasted job text (40+ chars), or an uploaded JD file.")

    if resume_file is not None and resume_file.filename:
        try:
            parsed_resume = await extract_text_from_upload(resume_file, doc_label="resume")
        except ValueError as exc:
            raise HTTPException(status_code=422, detail=str(exc)) from exc
    elif resume_text and len(resume_text.strip()) >= 50:
        parsed_resume = resume_text.strip()
    else:
        raise HTTPException(status_code=422, detail="Provide a resume file (.pdf/.docx/.doc/.txt) or resume_text (50+ chars).")

    return await _run_eligibility(validated_url, parsed_jd, parsed_resume)


@router.post("/eligibility/text", response_model=EligibilityResponse)
async def check_eligibility_json(payload: EligibilityTextRequest):
    if not payload.job_url and not (payload.job_text and len(payload.job_text.strip()) >= 40):
        raise HTTPException(status_code=422, detail="Provide job_url or job_text (40+ chars).")
    return await _run_eligibility(str(payload.job_url) if payload.job_url else None, payload.job_text, payload.resume_text)