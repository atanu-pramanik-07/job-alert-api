import json
import re
from typing import Optional, TypedDict

from langchain_core.messages import HumanMessage, SystemMessage
from langgraph.graph import END, START, StateGraph

from app.schemas import EligibilityVerdict, ExtractedJDRequirements
from app.services.llm import get_llm
from app.services.scraper import SCAM_PATTERNS, fetch_and_analyze_url


class EligibilityGraphState(TypedDict):
    job_url: Optional[str]
    job_text_override: Optional[str]
    resume_text: str
    input_mode: str
    job_text: str
    job_title_hint: str
    authenticity_warning: Optional[str]
    extracted_requirements: Optional[dict]
    evaluation: Optional[dict]


async def scrape_jd_node(state: EligibilityGraphState) -> dict:
    override = (state.get("job_text_override") or "").strip()
    url = (state.get("job_url") or "").strip() or None

    if override:
        hits = [p for p in SCAM_PATTERNS if re.search(p, override.lower())]
        warn = f"Warning: Potential scam phrases found in job text ({len(hits)} pattern(s))." if hits else None
        return {
            "input_mode": "URL_WITH_FALLBACK" if url else "TEXT_OR_FILE",
            "job_text": override[:12000],
            "job_title_hint": "User-supplied Job Description",
            "authenticity_warning": warn,
        }

    if not url:
        raise ValueError("Provide a job URL, pasted job text, or an uploaded JD file.")

    page = await fetch_and_analyze_url(url)
    if page.ssrf_blocked:
        raise ValueError(page.error or "Blocked unsafe or local network URL.")
    if page.is_dead:
        raise ValueError(f"SCRAPE_BLOCKED: Job link is unreachable (HTTP {page.http_status}). Paste the job text or upload a PDF/DOCX/DOC/TXT copy below.")
    if page.is_expired:
        raise ValueError("This job posting appears to be closed or expired.")
    if len(page.text) < 80:
        raise ValueError(f"SCRAPE_BLOCKED: This portal blocked scraping or requires login (HTTP {page.http_status}). Paste the job text or upload a PDF/DOCX/DOC/TXT copy below.")

    scam_flags = [f for f in page.flags if "SCAM" in f or "BLOCKED" in f or "PERSONAL_EMAIL" in f]
    return {
        "input_mode": "URL", "job_text": page.text, "job_title_hint": page.title,
        "authenticity_warning": f"Warning: Red flags detected: {', '.join(scam_flags)}" if scam_flags else None,
    }


async def extract_requirements_node(state: EligibilityGraphState) -> dict:
    prompt = f"Job URL: {state.get('job_url') or 'Direct text/file'}\nHint: {state['job_title_hint']}\n\n--- JD ---\n{state['job_text'][:9500]}"
    ext: ExtractedJDRequirements = await get_llm().with_structured_output(ExtractedJDRequirements).ainvoke([
        SystemMessage(content="Extract structured job requirements strictly from the JD. Separate must-have from nice-to-have skills, min YoE, degree, and work-auth rules."),
        HumanMessage(content=prompt),
    ])
    return {"extracted_requirements": ext.model_dump()}


async def evaluate_eligibility_node(state: EligibilityGraphState) -> dict:
    sys_msg = (
        "You are an honest, technically sharp senior hiring bar raiser. Compare the candidate's resume against "
        "the extracted job requirements and classify as ELIGIBLE (75-100), PARTIALLY_ELIGIBLE (45-74), or NOT_ELIGIBLE (0-44). "
        "Give concrete, actionable resume improvement tips grounded strictly in both documents."
    )
    comp = f"--- REQUIREMENTS ---\n{json.dumps(state['extracted_requirements'], indent=2)}\n\n--- RESUME ---\n{state['resume_text'][:12000]}"
    ev: EligibilityVerdict = await get_llm().with_structured_output(EligibilityVerdict).ainvoke([SystemMessage(content=sys_msg), HumanMessage(content=comp)])
    return {"evaluation": ev.model_dump()}


def build_eligibility_graph():
    g = StateGraph(EligibilityGraphState)
    g.add_node("scrape_jd", scrape_jd_node)
    g.add_node("extract_requirements", extract_requirements_node)
    g.add_node("evaluate_eligibility", evaluate_eligibility_node)
    g.add_edge(START, "scrape_jd")
    g.add_edge("scrape_jd", "extract_requirements")
    g.add_edge("extract_requirements", "evaluate_eligibility")
    g.add_edge("evaluate_eligibility", END)
    return g.compile()


eligibility_graph = build_eligibility_graph()