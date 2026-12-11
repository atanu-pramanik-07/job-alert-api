from fastapi import APIRouter, HTTPException

from app.graphs.referral_graph import referral_graph
from app.schemas import (
    OutreachTemplates,
    PersonProfile,
    QuickReferralLink,
    ReferralFindRequest,
    ReferralFindResponse,
    ReferralPost,
)

router = APIRouter(prefix="/api/referrals", tags=["Referrals & Cold Outreach"])


@router.post("/find", response_model=ReferralFindResponse)
async def find_referrals_and_contacts(payload: ReferralFindRequest):
    """
    Find college alumni, employees (for referrals), HR/talent/tech recruiters,
    tech leaders (for cold emails), live referral job posts, and AI outreach templates.
    """
    try:
        res = await referral_graph.ainvoke({
            "company": payload.company,
            "role": payload.role or "",
            "location": payload.location,
            "college": payload.college,
            "job_url": str(payload.job_url) if payload.job_url else None,
            "max_per_category": payload.max_per_category,
            "generate_templates": payload.generate_templates,
            "quick_links": [],
            "alumni": [],
            "employees": [],
            "recruiters": [],
            "tech_leaders": [],
            "referral_posts": [],
            "outreach_templates": None,
        })
    except Exception as exc:
        raise HTTPException(status_code=500, detail=f"Referral discovery failed: {exc}") from exc

    return ReferralFindResponse(
        company=payload.company,
        role=payload.role or "",
        college=payload.college,
        quick_links=[QuickReferralLink(**x) for x in res["quick_links"]],
        alumni=[PersonProfile(**x) for x in res["alumni"]],
        employees=[PersonProfile(**x) for x in res["employees"]],
        recruiters=[PersonProfile(**x) for x in res["recruiters"]],
        tech_leaders=[PersonProfile(**x) for x in res["tech_leaders"]],
        referral_posts=[ReferralPost(**x) for x in res["referral_posts"]],
        outreach_templates=OutreachTemplates(**res["outreach_templates"]) if res["outreach_templates"] else None,
    )