import asyncio
import re
from typing import Optional, TypedDict

from ddgs import DDGS
from langchain_core.messages import HumanMessage, SystemMessage
from langgraph.graph import END, START, StateGraph

from app.schemas import FakeJobVerdict
from app.services.llm import get_llm
from app.services.scraper import EXPIRED_PATTERNS, SCAM_PATTERNS, fetch_and_analyze_url


class VerifyGraphState(TypedDict):
    job_url: Optional[str]
    claimed_company: Optional[str]
    job_text_override: Optional[str]
    input_mode: str
    scrape_blocked: bool
    final_url: Optional[str]
    domain: str
    http_status: Optional[int]
    is_trusted_domain: bool
    is_expired: bool
    is_dead: bool
    page_title: str
    page_text: str
    deterministic_flags: list[str]
    web_reputation_snippets: list[str]
    verdict: Optional[dict]


def _scan_text_flags(text: str) -> tuple[list[str], bool]:
    flags, exp, low = [], False, text.lower()
    for pat in EXPIRED_PATTERNS:
        if re.search(pat, low):
            exp = True
            flags.append(f"EXPIRED_SIGNAL: {pat}")
            break
    for pat in SCAM_PATTERNS:
        if re.search(pat, low):
            flags.append(f"SCAM_KEYWORD_DETECTED: {pat}")
    if re.search(r"[a-z0-9._%+-]+@(gmail|yahoo|hotmail|outlook)\.com", low):
        flags.append("PERSONAL_EMAIL_RECRUITER_DETECTED")
    return flags, exp


async def scrape_job_node(state: VerifyGraphState) -> dict:
    override = (state.get("job_text_override") or "").strip()
    url = (state.get("job_url") or "").strip() or None
    if not url and not override:
        raise ValueError("Provide a job URL, pasted job post text, or an uploaded JD file.")

    if not url:
        flags, is_exp = _scan_text_flags(override)
        return {
            "input_mode": "TEXT_OR_FILE", "scrape_blocked": False, "final_url": None,
            "domain": "direct-text-or-file", "http_status": None, "is_trusted_domain": False,
            "is_expired": is_exp, "is_dead": False, "page_title": "User-supplied Job Posting",
            "page_text": override[:12000], "deterministic_flags": flags,
        }

    page = await fetch_and_analyze_url(url)
    if page.ssrf_blocked:
        raise ValueError(page.error or "Blocked unsafe or local network URL.")

    flags, is_exp, body = list(page.flags), page.is_expired, page.text
    if override:
        ef, ee = _scan_text_flags(override)
        flags, is_exp, body = list(dict.fromkeys(flags + ef)), is_exp or ee, override[:12000]
        mode, blocked = "URL_WITH_FALLBACK", False
    else:
        mode = "URL"
        blocked = (page.bot_protected or (page.http_status == 200 and len(page.text) < 80)) and not page.is_dead

    return {
        "input_mode": mode, "scrape_blocked": blocked, "final_url": page.final_url,
        "domain": page.domain, "http_status": page.http_status, "is_trusted_domain": page.is_trusted_domain,
        "is_expired": is_exp, "is_dead": page.is_dead, "page_title": page.title,
        "page_text": body, "deterministic_flags": flags,
    }


def _web_cross_verify_sync(domain: str, claimed_company: Optional[str], title: str) -> list[str]:
    queries = (
        [f'"{claimed_company}" official careers website', f'"{claimed_company}" job scam OR fake hiring']
        if claimed_company
        else ([f'"{domain}" careers OR job scam'] + ([f'"{title[:80]}"'] if title else []) if domain != "direct-text-or-file" else [])
    )
    snippets = []
    try:
        with DDGS() as ddgs:
            for q in queries[:2]:
                for h in ddgs.text(q, max_results=4):
                    snippets.append(f"{h.get('title', '')} | {h.get('href', '')} | {h.get('body', '')}")
    except Exception:
        pass
    return snippets


async def cross_verify_company_node(state: VerifyGraphState) -> dict:
    return {"web_reputation_snippets": await asyncio.to_thread(_web_cross_verify_sync, state["domain"], state.get("claimed_company"), state.get("page_title", ""))}


async def llm_verdict_node(state: VerifyGraphState) -> dict:
    sys_msg = (
        "You are an expert cybersecurity and recruitment fraud investigator. Decide: REAL, LIKELY_REAL, SUSPICIOUS, FAKE, or EXPIRED.\n"
        "1. Any demand for registration fees, deposits, UPI/crypto payments, or WhatsApp/Telegram-only hiring is FAKE.\n"
        "2. Official ATS domains (greenhouse.io, lever.co, ashbyhq.com, myworkdayjobs.com) or verified company domains are strong green flags.\n"
        "3. If a legitimate board returned 403/999 and no fallback text was supplied, note scraping was blocked instead of calling it FAKE solely for 403.\n"
        "4. If 404/410 or explicitly closed, return EXPIRED. Never hallucinate evidence."
    )
    evidence = (
        f"Mode: {state['input_mode']} | URL: {state.get('job_url') or 'None'} | Final: {state.get('final_url') or 'N/A'}\n"
        f"Domain: {state['domain']} | Claimed: {state.get('claimed_company') or 'None'} | HTTP: {state['http_status']} | Trusted: {state['is_trusted_domain']}\n"
        f"Dead: {state['is_dead']} | Expired: {state['is_expired']} | ScrapeBlocked: {state['scrape_blocked']}\n"
        f"Flags: {state['deterministic_flags']} | Title: {state['page_title']}\n\n"
        f"--- CONTENT ---\n{state['page_text'][:8000] or '[No HTML body accessible]'}\n\n"
        f"--- WEB CHECK ---\n" + ("\n".join(state["web_reputation_snippets"]) or "[None]")
    )
    v: FakeJobVerdict = await get_llm().with_structured_output(FakeJobVerdict).ainvoke([SystemMessage(content=sys_msg), HumanMessage(content=evidence)])
    return {"verdict": v.model_dump()}


def build_verify_graph():
    g = StateGraph(VerifyGraphState)
    g.add_node("scrape_job", scrape_job_node)
    g.add_node("cross_verify_company", cross_verify_company_node)
    g.add_node("llm_verdict", llm_verdict_node)
    g.add_edge(START, "scrape_job")
    g.add_edge("scrape_job", "cross_verify_company")
    g.add_edge("cross_verify_company", "llm_verdict")
    g.add_edge("llm_verdict", END)
    return g.compile()


verify_graph = build_verify_graph()