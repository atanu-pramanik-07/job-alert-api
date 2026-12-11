from typing import Optional, TypedDict

from langchain_core.messages import HumanMessage, SystemMessage
from langgraph.graph import END, START, StateGraph

from app.schemas import OutreachTemplates
from app.services.llm import get_llm
from app.services.referrals import discover_company_network


class ReferralGraphState(TypedDict):
    company: str
    role: str
    location: str
    college: Optional[str]
    job_url: Optional[str]
    max_per_category: int
    generate_templates: bool
    quick_links: list[dict]
    alumni: list[dict]
    employees: list[dict]
    recruiters: list[dict]
    tech_leaders: list[dict]
    referral_posts: list[dict]
    outreach_templates: Optional[dict]


async def discover_network_node(state: ReferralGraphState) -> dict:
    network = await discover_company_network(
        company=state["company"],
        role=state["role"],
        location=state["location"],
        college=state.get("college"),
        max_per_category=state["max_per_category"],
    )
    return {
        "quick_links": network["quick_links"],
        "alumni": network["alumni"],
        "employees": network["employees"],
        "recruiters": network["recruiters"],
        "tech_leaders": network["tech_leaders"],
        "referral_posts": network["referral_posts"],
    }


async def draft_outreach_node(state: ReferralGraphState) -> dict:
    if not state.get("generate_templates"):
        return {"outreach_templates": None}

    try:
        structured_llm = get_llm().with_structured_output(OutreachTemplates)
        college_ctx = f"Candidate's College (for Alumni note): {state['college']}" if state.get("college") else "College: Not specified"
        job_ctx = f"Target Job Link: {state['job_url']}" if state.get("job_url") else "Target Job Link: [Insert Job Link]"

        prompt = (
            f"Company: {state['company']}\n"
            f"Target Role: {state['role'] or 'Software / AI-ML Engineer'}\n"
            f"Location: {state['location']}\n"
            f"{college_ctx}\n"
            f"{job_ctx}\n"
        )
        templates: OutreachTemplates = await structured_llm.ainvoke([
            SystemMessage(
                content=(
                    "You write crisp, high-reply, zero-fluff referral DMs and cold emails for tech candidates. "
                    "Keep LinkedIn referral DMs under 70 words (fits connection request/short DM) and cold emails under 130 words "
                    "with a sharp subject line and clear placeholders like [Your Name], [Key Project/Metric], [Resume Link]."
                )
            ),
            HumanMessage(content=prompt),
        ])
        return {"outreach_templates": templates.model_dump()}
    except Exception:
        return {"outreach_templates": None}


def build_referral_graph():
    builder = StateGraph(ReferralGraphState)
    builder.add_node("discover_network", discover_network_node)
    builder.add_node("draft_outreach", draft_outreach_node)
    builder.add_edge(START, "discover_network")
    builder.add_edge("discover_network", "draft_outreach")
    builder.add_edge("draft_outreach", END)
    return builder.compile()


referral_graph = build_referral_graph()