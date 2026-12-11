from typing import Literal
from fastapi import APIRouter, Query
from app.services.job_sources import LEVEL_ORDER, LEVELS

router = APIRouter(prefix="/api/meta", tags=["Autocomplete & Metadata"])

ROLE_SUGGESTIONS = [
    {"label": "AI ML Engineer", "tag": "AI / ML"},
    {"label": "AI ML Intern", "tag": "Internship"},
    {"label": "Machine Learning Engineer", "tag": "AI / ML"},
    {"label": "Deep Learning Engineer", "tag": "AI / ML"},
    {"label": "Generative AI Engineer", "tag": "GenAI"},
    {"label": "LLM Engineer", "tag": "GenAI"},
    {"label": "Agentic AI Engineer", "tag": "GenAI"},
    {"label": "Computer Vision Engineer", "tag": "Vision"},
    {"label": "NLP Engineer", "tag": "NLP"},
    {"label": "Data Scientist", "tag": "Data"},
    {"label": "Junior Data Scientist", "tag": "Fresher"},
    {"label": "Applied Scientist", "tag": "Research"},
    {"label": "Research Scientist Intern", "tag": "Internship"},
    {"label": "MLOps Engineer", "tag": "MLOps"},
    {"label": "Data Engineer", "tag": "Data"},
    {"label": "Python Backend Engineer", "tag": "Backend"},
    {"label": "FastAPI Developer", "tag": "Backend"},
    {"label": "Software Development Engineer (SDE 1)", "tag": "Fresher"},
    {"label": "Software Engineer", "tag": "SWE"},
    {"label": "Software Engineering Intern", "tag": "Internship"},
    {"label": "Backend Engineer", "tag": "Backend"},
    {"label": "Full Stack Engineer", "tag": "Full Stack"},
    {"label": "Frontend Engineer", "tag": "Frontend"},
    {"label": "React Developer", "tag": "Frontend"},
    {"label": "Node.js Developer", "tag": "Backend"},
    {"label": "C++ Software Engineer", "tag": "Systems"},
    {"label": "Go Developer", "tag": "Backend"},
    {"label": "Java Backend Engineer", "tag": "Backend"},
    {"label": "Cloud Engineer", "tag": "Cloud"},
    {"label": "DevOps Engineer", "tag": "DevOps"},
    {"label": "Site Reliability Engineer", "tag": "Infra"},
    {"label": "Cybersecurity Engineer", "tag": "Security"},
    {"label": "Android Developer", "tag": "Mobile"},
    {"label": "Flutter Developer", "tag": "Mobile"},
    {"label": "Product Manager", "tag": "Product"},
    {"label": "UI UX Designer", "tag": "Design"},
]

COMPANY_SUGGESTIONS = [
    ("Amazon", ["AWS", "Amazon India"], "Big Tech"),
    ("Google", ["Alphabet", "Google Cloud"], "Big Tech"),
    ("Microsoft", ["Azure", "GitHub"], "Big Tech"),
    ("Meta", ["Facebook", "Instagram"], "Big Tech"),
    ("Apple", [], "Big Tech"),
    ("NVIDIA", [], "AI Hardware"),
    ("OpenAI", ["ChatGPT"], "Ashby ATS"),
    ("Anthropic", ["Claude"], "Greenhouse ATS"),
    ("Perplexity", ["Perplexity AI"], "AI Startup"),
    ("Hugging Face", ["HF"], "AI Open Source"),
    ("Mistral AI", ["Mistral"], "AI Lab"),
    ("Databricks", [], "Greenhouse ATS"),
    ("Snowflake", [], "Ashby ATS"),
    ("Stripe", [], "Greenhouse ATS"),
    ("Cloudflare", [], "Greenhouse ATS"),
    ("Figma", [], "Greenhouse ATS"),
    ("Notion", [], "Ashby ATS"),
    ("Datadog", [], "Greenhouse ATS"),
    ("Vercel", ["Next.js"], "DevTools"),
    ("Supabase", [], "DevTools"),
    ("Linear", [], "DevTools"),
    ("Atlassian", [], "SaaS"),
    ("Uber", [], "Mobility"),
    ("Airbnb", [], "Greenhouse ATS"),
    ("Rubrik", [], "Greenhouse ATS"),
    ("Palantir", [], "Lever ATS"),
    ("Swiggy", ["Instamart"], "Unicorn"),
    ("Zomato", ["Blinkit", "Eternal"], "Unicorn"),
    ("Razorpay", [], "Greenhouse ATS"),
    ("Groww", [], "Greenhouse ATS"),
    ("CRED", [], "Lever ATS"),
    ("Meesho", [], "Lever ATS"),
    ("PhonePe", [], "Fintech"),
    ("Zerodha", [], "Fintech"),
    ("Flipkart", [], "E-Commerce"),
    ("Zepto", [], "Startup"),
    ("Paytm", [], "Lever ATS"),
    ("Juspay", [], "Fintech"),
    ("Postman", [], "Workday"),
    ("BrowserStack", [], "Workday"),
    ("Zoho", [], "SaaS"),
    ("Freshworks", [], "SaaS"),
    ("Sprinklr", [], "Workday"),
    ("Sarvam AI", ["Sarvam"], "Indian AI"),
    ("Krutrim", ["Ola Krutrim"], "Indian AI"),
    ("Observe.AI", [], "AI Startup"),
    ("Fractal Analytics", ["Fractal"], "AI / Data"),
    ("JPMorgan Chase", ["JPMC", "JP Morgan"], "Finance"),
    ("Goldman Sachs", ["GS"], "Finance"),
    ("Morgan Stanley", [], "Workday"),
    ("D. E. Shaw", ["DE Shaw"], "Quant"),
    ("Tower Research Capital", ["Tower Research"], "Greenhouse ATS"),
    ("Walmart", ["Walmart Global Tech"], "Workday"),
    ("Adobe", [], "Workday"),
    ("Salesforce", ["Slack", "Tableau"], "Workday"),
    ("Oracle", ["OCI"], "Enterprise"),
    ("Qualcomm", [], "Semiconductor"),
    ("Intel", [], "Workday"),
    ("Cisco", [], "Workday"),
    ("IBM", ["HashiCorp"], "Enterprise"),
    ("TCS", ["Tata Consultancy Services"], "IT Services"),
    ("Infosys", [], "IT Services"),
    ("Wipro", [], "IT Services"),
    ("Accenture", [], "Workday"),
]

LOCATION_SUGGESTIONS = [
    {"label": "India", "tag": "Nationwide", "country": "India", "aliases": ["ind"]},
    {"label": "Bengaluru, India", "tag": "Tech Hub", "country": "India", "aliases": ["bangalore", "blr"]},
    {"label": "Hyderabad, India", "tag": "Tech Hub", "country": "India", "aliases": ["hyd"]},
    {"label": "Kolkata, India", "tag": "East Hub", "country": "India", "aliases": ["calcutta", "wb"]},
    {"label": "Pune, India", "tag": "Tech Hub", "country": "India", "aliases": []},
    {"label": "Gurugram, India", "tag": "NCR", "country": "India", "aliases": ["gurgaon", "ncr"]},
    {"label": "Noida, India", "tag": "NCR", "country": "India", "aliases": ["ncr"]},
    {"label": "Mumbai, India", "tag": "West Hub", "country": "India", "aliases": ["bombay"]},
    {"label": "Chennai, India", "tag": "SaaS Hub", "country": "India", "aliases": ["madras"]},
    {"label": "Delhi NCR, India", "tag": "NCR", "country": "India", "aliases": ["new delhi", "delhi"]},
    {"label": "Remote", "tag": "Global", "country": None, "aliases": ["wfh", "work from home"]},
    {"label": "Remote, India", "tag": "Remote", "country": "India", "aliases": ["wfh india"]},
    {"label": "San Francisco, CA", "tag": "USA", "country": "USA", "aliases": ["sf", "bay area"]},
    {"label": "New York, NY", "tag": "USA", "country": "USA", "aliases": ["nyc"]},
    {"label": "Seattle, WA", "tag": "USA", "country": "USA", "aliases": []},
    {"label": "London, UK", "tag": "UK", "country": "UK", "aliases": []},
    {"label": "Singapore", "tag": "APAC", "country": "Singapore", "aliases": ["sg"]},
    {"label": "Berlin, Germany", "tag": "EU", "country": "Germany", "aliases": []},
    {"label": "Toronto, Canada", "tag": "Canada", "country": "Canada", "aliases": []},
]


@router.get("/options")
async def get_filter_options():
    return {
        "levels": [{"key": k, "label": LEVELS[k]["label"]} for k in LEVEL_ORDER],
        "companies_count": len(COMPANY_SUGGESTIONS),
    }


@router.get("/autocomplete")
async def autocomplete(
    kind: Literal["role", "company", "location"] = Query(...),
    q: str = Query(default="", max_length=80),
    limit: int = Query(default=10, ge=1, le=20),
):
    query = q.strip().lower()
    scored: list[tuple[int, dict]] = []

    if kind == "company":
        if not query or "any".startswith(query) or "all".startswith(query):
            scored.append((120, {
                "label": "any company",
                "display": "Any Company (All Startups, ATS & Portals)",
                "tag": "All Mode",
                "special": True,
            }))
        for name, aliases, tag in COMPANY_SUGGESTIONS:
            low = name.lower()
            alias_match = next((a for a in aliases if query and query in a.lower()), None)
            if not query:
                score = 10
            elif low.startswith(query):
                score = 90
            elif query in low:
                score = 60
            elif alias_match:
                score = 75 if alias_match.lower().startswith(query) else 50
            else:
                continue
            scored.append((score, {
                "label": name,
                "display": f"{name} ({alias_match})" if alias_match else name,
                "tag": tag,
            }))

    elif kind == "role":
        for r in ROLE_SUGGESTIONS:
            low, tlow = r["label"].lower(), r["tag"].lower()
            if not query:
                score = 10
            elif low.startswith(query):
                score = 90
            elif query in low:
                score = 60
            elif query in tlow:
                score = 40
            else:
                continue
            scored.append((score, r))

    elif kind == "location":
        for loc in LOCATION_SUGGESTIONS:
            low = loc["label"].lower()
            alias_hit = any(query and query in a.lower() for a in loc["aliases"])
            if not query:
                score = 10
            elif low.startswith(query):
                score = 90
            elif query in low or alias_hit:
                score = 65
            else:
                continue
            scored.append((score, {"label": loc["label"], "tag": loc["tag"], "country": loc["country"]}))

    scored.sort(key=lambda pair: (-pair[0], pair[1]["label"].lower()))
    return {"items": [item for _, item in scored[:limit]]}