import asyncio
from typing import Optional, TypedDict

import httpx
from langchain_core.messages import HumanMessage, SystemMessage
from langgraph.graph import END, START, StateGraph
from pydantic import BaseModel, Field

from app.config import get_settings
from app.schemas import JobListing, QuickReferralLink
from app.services.company_careers import is_official_company_domain
from app.services.job_sources import (
    aggregate_jobs_from_all_sources,
    format_source_platform,
    is_individual_job_url,
    match_desired_roles,
)
from app.services.llm import get_llm
from app.services.referrals import build_quick_referral_links
from app.services.scraper import USER_AGENT, fetch_and_analyze_url


class QuickScamCheck(BaseModel):
    is_legitimate: bool = Field(description="True only if genuine and safe")
    trust_score: int = Field(ge=0, le=100)


class SearchGraphState(TypedDict):
    roles: list[str]
    company: str
    location: str
    country: str
    college: Optional[str]
    experience_level: str
    job_type: str
    sources: list[str]
    remote_only: bool
    hours_old: int
    max_results: int
    deep_llm_filter: bool
    raw_jobs: list[dict]
    sources_used: list[str]
    verified_jobs: list[dict]
    rejected_count: int


async def fetch_sources_node(state: SearchGraphState) -> dict:
    raw, used = await aggregate_jobs_from_all_sources(
        state["roles"], state["company"], state["location"], state["country"],
        state["experience_level"], state["job_type"], state["sources"],
        state["remote_only"], state["hours_old"], state["max_results"],
    )
    return {"raw_jobs": raw, "sources_used": used}


async def verify_and_filter_links_node(state: SearchGraphState) -> dict:
    settings = get_settings()
    sem = asyncio.Semaphore(settings.MAX_CONCURRENT_CHECKS)
    candidates = state["raw_jobs"][: max(state["max_results"] * 2, 40)]

    async with httpx.AsyncClient(
        follow_redirects=False,
        timeout=settings.HTTP_TIMEOUT_SECONDS,
        headers={"User-Agent": USER_AGENT},
    ) as client:
        async def _check(job: dict) -> tuple[dict | None, bool]:
            async with sem:
                page = await fetch_and_analyze_url(job["url"], client=client)
                has_scam = any(f.startswith("SCAM_KEYWORD_DETECTED") for f in page.flags)
                if page.ssrf_blocked or page.is_blocked_domain or page.is_dead or page.is_expired or has_scam:
                    return None, True

                if not is_individual_job_url(page.final_url):
                    return None, True

                is_official_site = (
                    job["source"].startswith(("ats:", "official_career:"))
                    or is_official_company_domain(page.final_url, job["company"])
                )
                trusted_or_official = page.is_trusted_domain or is_official_site

                if page.http_status == 200 and page.is_https:
                    status = "VERIFIED_LIVE"
                    score = 96 if is_official_site else (94 if page.is_trusted_domain else 82)
                elif page.bot_protected and trusted_or_official:
                    status = "TRUSTED_BOARD_PROTECTED"
                    score = 90 if is_official_site else 88
                else:
                    return None, True

                matched_role = job.get("matched_role") or match_desired_roles(
                    job["title"], job.get("description_snippet", ""), state["roles"]
                )
                if not matched_role:
                    return None, True

                if page.http_status == 200 and page.text and len(page.text) >= 180 and job["source"].startswith(("portal:", "official_career:")):
                    if not match_desired_roles(f"{job['title']} {page.title}", page.text[:800], state["roles"]):
                        return None, True

                if state["deep_llm_filter"] and not trusted_or_official and page.text:
                    try:
                        chk: QuickScamCheck = await get_llm().with_structured_output(QuickScamCheck).ainvoke([
                            SystemMessage(content="Strict job fraud detector. Determine if the job page is genuine and safe."),
                            HumanMessage(content=f"URL: {page.final_url}\nCompany: {job['company']}\nTitle: {job['title']}\nFlags: {page.flags}\nExcerpt:\n{page.text[:3500]}"),
                        ])
                        if not chk.is_legitimate or chk.trust_score < 60:
                            return None, True
                        score = chk.trust_score
                    except Exception:
                        pass

                ref_links = [
                    QuickReferralLink(**r)
                    for r in build_quick_referral_links(
                        company=job["company"],
                        role=matched_role,
                        location=job.get("location") or state["location"],
                        college=state.get("college"),
                    )
                ]

                return JobListing(
                    title=job["title"],
                    company=job["company"],
                    location=job["location"],
                    url=page.final_url,
                    source=job["source"],
                    source_platform=job.get("source_platform") or format_source_platform(job["source"], page.final_url),
                    matched_role=matched_role,
                    posted_at=job.get("posted_at"),
                    is_remote=job.get("is_remote"),
                    min_years_detected=job.get("min_years_detected"),
                    description_snippet=job.get("description_snippet", ""),
                    link_status=status,
                    trust_score=score,
                    referral_links=ref_links,
                ).model_dump(), False

        results = await asyncio.gather(*[_check(j) for j in candidates])

    verified = [item for item, rej in results if not rej and item]
    rejected = sum(1 for item, rej in results if rej or not item)
    verified.sort(key=lambda x: x["trust_score"], reverse=True)
    return {"verified_jobs": verified[: state["max_results"]], "rejected_count": rejected}


def build_search_graph():
    g = StateGraph(SearchGraphState)
    g.add_node("fetch_sources", fetch_sources_node)
    g.add_node("verify_links", verify_and_filter_links_node)
    g.add_edge(START, "fetch_sources")
    g.add_edge("fetch_sources", "verify_links")
    g.add_edge("verify_links", END)
    return g.compile()


search_graph = build_search_graph()