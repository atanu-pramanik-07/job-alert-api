from fastapi import APIRouter, HTTPException
from app.graphs.search_graph import search_graph
from app.schemas import JobListing, JobSearchRequest, JobSearchResponse

router = APIRouter(prefix="/api/jobs", tags=["Job Search"])


@router.post("/search", response_model=JobSearchResponse)
async def search_jobs(payload: JobSearchRequest):
    try:
        res = await search_graph.ainvoke({
            "roles": payload.roles,
            "company": payload.company,
            "location": payload.location,
            "country": payload.country,
            "college": payload.college,
            "experience_level": payload.experience_level,
            "job_type": payload.job_type,
            "sources": payload.sources,
            "remote_only": payload.remote_only,
            "hours_old": payload.hours_old,
            "max_results": payload.max_results,
            "deep_llm_filter": payload.deep_llm_filter,
            "raw_jobs": [],
            "sources_used": [],
            "verified_jobs": [],
            "rejected_count": 0,
        })
    except Exception as exc:
        raise HTTPException(status_code=500, detail=f"Job search pipeline failed: {exc}") from exc

    jobs = [JobListing(**item) for item in res["verified_jobs"]]
    return JobSearchResponse(
        query_role=", ".join(payload.roles),
        query_roles=payload.roles,
        query_company=payload.company,
        query_college=payload.college,
        experience_level=payload.experience_level,
        job_type=payload.job_type,
        search_mode="ANY_COMPANY" if payload.company == "any company" else "SPECIFIC_COMPANY",
        total_found_raw=len(res["raw_jobs"]),
        rejected_fake_or_dead=res["rejected_count"],
        returned_count=len(jobs),
        sources_used=res["sources_used"],
        jobs=jobs,
    )