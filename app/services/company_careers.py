import asyncio
import re
from typing import Callable, Optional
from urllib.parse import urlparse

import httpx
from ddgs import DDGS

INDIA_PLACES = {
    "india", "ind", "bangalore", "bengaluru", "blr", "hyderabad", "hyd",
    "pune", "mumbai", "bombay", "chennai", "madras", "gurgaon", "gurugram",
    "noida", "delhi", "new delhi", "ncr", "kolkata", "calcutta", "ahmedabad",
    "kochi", "cochin", "trivandrum", "thiruvananthapuram", "jaipur", "chandigarh",
    "coimbatore", "indore", "mysore", "mysuru", "mangalore", "nagpur", "vadodara",
    "bhubaneswar", "lucknow", "visakhapatnam", "vizag", "goa", "karnataka",
    "telangana", "maharashtra", "tamil nadu", "haryana", "uttar pradesh",
    "kerala", "gujarat", "west bengal", "pan india",
}

PLACE_ALIASES = {
    "india": INDIA_PLACES,
    "bangalore": {"bangalore", "bengaluru", "blr"},
    "bengaluru": {"bangalore", "bengaluru", "blr"},
    "gurgaon": {"gurgaon", "gurugram", "ncr"},
    "gurugram": {"gurgaon", "gurugram", "ncr"},
    "mumbai": {"mumbai", "bombay"},
    "chennai": {"chennai", "madras"},
    "delhi": {"delhi", "new delhi", "ncr", "gurgaon", "gurugram", "noida"},
    "ncr": {"delhi", "new delhi", "ncr", "gurgaon", "gurugram", "noida"},
    "hyderabad": {"hyderabad", "hyd"},
    "kolkata": {"kolkata", "calcutta", "west bengal"},
    "kochi": {"kochi", "cochin"},
    "usa": {"usa", "united states", "us", "san francisco", "new york", "seattle", "austin", "california"},
    "uk": {"uk", "united kingdom", "london", "england"},
    "remote": {"remote", "work from home", "wfh", "anywhere", "distributed", "global"},
}

THIRD_PARTY_JOB_HOSTS = {
    "linkedin.com", "indeed.com", "naukri.com", "glassdoor.com", "glassdoor.co.in",
    "internshala.com", "foundit.in", "unstop.com", "acciojob.com", "cutshort.io",
    "wellfound.com", "instahyre.com", "ambitionbox.com", "shine.com", "timesjobs.com",
    "monster.com", "ziprecruiter.com", "simplyhired.com", "jooble.org", "adzuna.in",
    "hirist.tech", "hirist.com", "remotive.com", "arbeitnow.com", "wikipedia.org",
    "youtube.com", "reddit.com", "quora.com", "facebook.com", "instagram.com",
    "twitter.com", "x.com", "crunchbase.com", "pitchbook.com", "tracxn.com",
    "g2.com", "trustpilot.com", "medium.com", "github.com", "workatastartup.com",
    "ycombinator.com", "hackerearth.com", "freshersworld.com", "placementindia.com",
}

COMPANY_CAREER_DIRECTORY: list[dict] = [
    # Greenhouse ATS
    {"name": "Stripe", "aliases": [], "ats": "greenhouse", "slug": "stripe"},
    {"name": "Databricks", "aliases": [], "ats": "greenhouse", "slug": "databricks"},
    {"name": "Anthropic", "aliases": ["Claude"], "ats": "greenhouse", "slug": "anthropic"},
    {"name": "Razorpay", "aliases": [], "ats": "greenhouse", "slug": "razorpaysoftwareprivatelimited"},
    {"name": "Groww", "aliases": [], "ats": "greenhouse", "slug": "groww"},
    {"name": "Cloudflare", "aliases": [], "ats": "greenhouse", "slug": "cloudflare"},
    {"name": "Rubrik", "aliases": [], "ats": "greenhouse", "slug": "rubrik"},
    {"name": "Coinbase", "aliases": [], "ats": "greenhouse", "slug": "coinbase"},
    {"name": "MongoDB", "aliases": [], "ats": "greenhouse", "slug": "mongodb"},
    {"name": "Datadog", "aliases": [], "ats": "greenhouse", "slug": "datadog"},
    {"name": "Airbnb", "aliases": [], "ats": "greenhouse", "slug": "airbnb"},
    {"name": "Figma", "aliases": [], "ats": "greenhouse", "slug": "figma"},
    {"name": "Reddit", "aliases": [], "ats": "greenhouse", "slug": "reddit"},
    {"name": "Discord", "aliases": [], "ats": "greenhouse", "slug": "discord"},
    {"name": "Twilio", "aliases": [], "ats": "greenhouse", "slug": "twilio"},
    {"name": "Okta", "aliases": [], "ats": "greenhouse", "slug": "okta"},
    {"name": "GitLab", "aliases": [], "ats": "greenhouse", "slug": "gitlab"},
    {"name": "Elastic", "aliases": ["Elasticsearch"], "ats": "greenhouse", "slug": "elastic"},
    {"name": "Zscaler", "aliases": [], "ats": "greenhouse", "slug": "zscaler"},
    {"name": "InMobi", "aliases": [], "ats": "greenhouse", "slug": "inmobi"},
    {"name": "Harness", "aliases": [], "ats": "greenhouse", "slug": "harnessinc"},
    {"name": "Glean", "aliases": [], "ats": "greenhouse", "slug": "gleanwork"},
    {"name": "DoorDash", "aliases": [], "ats": "greenhouse", "slug": "doordash"},
    {"name": "Pinterest", "aliases": [], "ats": "greenhouse", "slug": "pinterest"},
    {"name": "Agoda", "aliases": [], "ats": "greenhouse", "slug": "agoda"},
    {"name": "PhonePe", "aliases": [], "ats": "greenhouse", "slug": "phonepe"},
    {"name": "Vercel", "aliases": ["Next.js"], "ats": "greenhouse", "slug": "vercel"},
    # Lever ATS
    {"name": "CRED", "aliases": [], "ats": "lever", "slug": "cred"},
    {"name": "Meesho", "aliases": [], "ats": "lever", "slug": "meesho"},
    {"name": "Paytm", "aliases": [], "ats": "lever", "slug": "paytm"},
    {"name": "Palantir", "aliases": [], "ats": "lever", "slug": "palantir"},
    {"name": "Mindtickle", "aliases": [], "ats": "lever", "slug": "mindtickle"},
    {"name": "Fi Money", "aliases": ["Fi", "epiFi"], "ats": "lever", "slug": "epifi"},
    {"name": "Spotify", "aliases": [], "ats": "lever", "slug": "spotify"},
    # Ashby ATS
    {"name": "OpenAI", "aliases": ["ChatGPT"], "ats": "ashby", "slug": "openai"},
    {"name": "Notion", "aliases": [], "ats": "ashby", "slug": "notion"},
    {"name": "Snowflake", "aliases": [], "ats": "ashby", "slug": "snowflake"},
    {"name": "Atlan", "aliases": [], "ats": "ashby", "slug": "atlan"},
    {"name": "Plaid", "aliases": [], "ats": "ashby", "slug": "plaid"},
    {"name": "Perplexity", "aliases": ["Perplexity AI"], "ats": "ashby", "slug": "perplexity"},
    {"name": "Linear", "aliases": [], "ats": "ashby", "slug": "linear"},
    {"name": "Supabase", "aliases": [], "ats": "ashby", "slug": "supabase"},
    {"name": "Ramp", "aliases": [], "ats": "ashby", "slug": "ramp"},
    # SmartRecruiters ATS
    {"name": "Visa", "aliases": [], "ats": "smartrecruiters", "slug": "Visa"},
    {"name": "ServiceNow", "aliases": [], "ats": "smartrecruiters", "slug": "ServiceNow"},
    {"name": "Bosch", "aliases": ["Bosch India"], "ats": "smartrecruiters", "slug": "BoschGroup"},
    {"name": "LinkedIn", "aliases": [], "ats": "smartrecruiters", "slug": "LinkedIn"},
    # Workday CXS Direct JSON API
    {"name": "NVIDIA", "aliases": [], "ats": "workday", "host": "nvidia.wd5.myworkdayjobs.com", "tenant": "nvidia", "site": "NVIDIAExternalCareerSite"},
    {"name": "Adobe", "aliases": [], "ats": "workday", "host": "adobe.wd5.myworkdayjobs.com", "tenant": "adobe", "site": "external_experienced"},
    {"name": "Salesforce", "aliases": ["Slack", "Tableau", "MuleSoft"], "ats": "workday", "host": "salesforce.wd12.myworkdayjobs.com", "tenant": "salesforce", "site": "External_Career_Site"},
    {"name": "Walmart", "aliases": ["Walmart Global Tech", "Walmart Labs"], "ats": "workday", "host": "walmart.wd5.myworkdayjobs.com", "tenant": "walmart", "site": "WalmartExternal"},
    {"name": "Intel", "aliases": [], "ats": "workday", "host": "intel.wd1.myworkdayjobs.com", "tenant": "intel", "site": "External"},
    {"name": "PayPal", "aliases": [], "ats": "workday", "host": "paypal.wd1.myworkdayjobs.com", "tenant": "paypal", "site": "jobs"},
    {"name": "Mastercard", "aliases": [], "ats": "workday", "host": "mastercard.wd1.myworkdayjobs.com", "tenant": "mastercard", "site": "CorporateCareers"},
    {"name": "Cisco", "aliases": ["Cisco Systems"], "ats": "workday", "host": "cisco.wd5.myworkdayjobs.com", "tenant": "cisco", "site": "Cisco_Careers"},
    {"name": "Postman", "aliases": [], "ats": "workday", "host": "postman.wd1.myworkdayjobs.com", "tenant": "postman", "site": "Postman_Careers"},
    {"name": "BrowserStack", "aliases": [], "ats": "workday", "host": "browserstack.wd3.myworkdayjobs.com", "tenant": "browserstack", "site": "External"},
    {"name": "CrowdStrike", "aliases": [], "ats": "workday", "host": "crowdstrike.wd5.myworkdayjobs.com", "tenant": "crowdstrike", "site": "crowdstrikecareers"},
    {"name": "Target", "aliases": ["Target India"], "ats": "workday", "host": "target.wd5.myworkdayjobs.com", "tenant": "target", "site": "targetcareers"},
    {"name": "BlackRock", "aliases": [], "ats": "workday", "host": "blackrock.wd1.myworkdayjobs.com", "tenant": "blackrock", "site": "BlackRock_Professional"},
    {"name": "Morgan Stanley", "aliases": [], "ats": "workday", "host": "ms.wd5.myworkdayjobs.com", "tenant": "ms", "site": "External"},
    {"name": "Sprinklr", "aliases": [], "ats": "workday", "host": "sprinklr.wd1.myworkdayjobs.com", "tenant": "sprinklr", "site": "careers"},
    # Amazon Direct JSON API
    {"name": "Amazon", "aliases": ["AWS", "Amazon Web Services", "Amazon India"], "ats": "amazon"},
    # Custom Official Career Portals (searched via exact site: domain)
    {"name": "Google", "aliases": ["Alphabet", "Google Cloud", "Google India"], "ats": "custom", "domain": "google.com/about/careers/applications/jobs/results"},
    {"name": "Microsoft", "aliases": ["Azure", "GitHub"], "ats": "custom", "domain": "jobs.careers.microsoft.com"},
    {"name": "Meta", "aliases": ["Facebook", "Instagram", "WhatsApp"], "ats": "custom", "domain": "metacareers.com/jobs"},
    {"name": "Apple", "aliases": [], "ats": "custom", "domain": "jobs.apple.com"},
    {"name": "Swiggy", "aliases": ["Instamart"], "ats": "custom", "domain": "careers.swiggy.com"},
    {"name": "Zomato", "aliases": ["Blinkit", "Eternal"], "ats": "custom", "domain": "zomato.com/careers"},
    {"name": "Flipkart", "aliases": [], "ats": "custom", "domain": "flipkartcareers.com"},
    {"name": "Zerodha", "aliases": [], "ats": "custom", "domain": "zerodha.com/careers"},
    {"name": "Zoho", "aliases": [], "ats": "custom", "domain": "zoho.com/careers"},
    {"name": "Freshworks", "aliases": [], "ats": "custom", "domain": "freshworks.com/company/careers"},
    {"name": "Uber", "aliases": [], "ats": "custom", "domain": "uber.com/global/en/careers"},
    {"name": "Atlassian", "aliases": [], "ats": "custom", "domain": "atlassian.com/company/careers"},
    {"name": "Goldman Sachs", "aliases": ["GS"], "ats": "custom", "domain": "higher.gs.com"},
    {"name": "JPMorgan Chase", "aliases": ["JPMorgan", "JP Morgan", "JPMC", "Chase"], "ats": "custom", "domain": "jpmc.fa.oraclecloud.com"},
    {"name": "Oracle", "aliases": ["OCI", "Oracle India"], "ats": "custom", "domain": "eeho.fa.us2.oraclecloud.com"},
    {"name": "Qualcomm", "aliases": [], "ats": "custom", "domain": "careers.qualcomm.com"},
    {"name": "TCS", "aliases": ["Tata Consultancy Services"], "ats": "custom", "domain": "ibegin.tcs.com"},
    {"name": "Infosys", "aliases": [], "ats": "custom", "domain": "career.infosys.com"},
    {"name": "Wipro", "aliases": [], "ats": "custom", "domain": "careers.wipro.com"},
    {"name": "Juspay", "aliases": [], "ats": "custom", "domain": "juspay.io/careers"},
    {"name": "Zepto", "aliases": [], "ats": "custom", "domain": "zeptonow.com/careers"},
    {"name": "Sarvam AI", "aliases": ["Sarvam"], "ats": "custom", "domain": "sarvam.ai/careers"},
]

ANY_COMPANY_DIRECT_BOARDS = [
    "Stripe", "Databricks", "Anthropic", "Razorpay", "Groww", "Cloudflare",
    "Rubrik", "PhonePe", "CRED", "Meesho", "Paytm", "OpenAI", "Notion",
    "Atlan", "Perplexity", "NVIDIA", "Adobe", "Salesforce", "Walmart",
    "Postman", "BrowserStack", "Amazon",
]

OFFICIAL_CAREERS_DDGS_GROUPS = [
    ("ats_startup", "(site:boards.greenhouse.io OR site:job-boards.greenhouse.io OR site:jobs.lever.co OR site:jobs.ashbyhq.com)"),
    ("ats_enterprise", "(site:myworkdayjobs.com OR site:jobs.smartrecruiters.com OR site:oraclecloud.com)"),
    ("bigtech_careers", "(site:careers.google.com OR site:amazon.jobs OR site:careers.microsoft.com OR site:metacareers.com OR site:jobs.apple.com)"),
]


def _norm_company(name: str) -> str:
    return re.sub(r"[^a-z0-9]", "", (name or "").lower())


def find_directory_entries(company: str) -> list[dict]:
    target = _norm_company(company)
    if not target:
        return []
    matches: list[dict] = []
    for entry in COMPANY_CAREER_DIRECTORY:
        names = [entry["name"]] + (entry.get("aliases") or [])
        if any(_norm_company(n) == target for n in names):
            matches.append(entry)
    return matches


def slug_variants(company: str) -> list[str]:
    base = re.sub(r"[^a-z0-9\s-]", "", (company or "").lower()).strip()
    no_suffix = re.sub(r"\b(inc|ltd|limited|pvt|private|corp|corporation|technologies|tech|india|labs)\b", "", base).strip()
    raw = []
    for text in (base, no_suffix):
        if not text:
            continue
        flat = re.sub(r"[\s-]+", "", text)
        dash = re.sub(r"\s+", "-", text)
        raw.extend([flat, dash])
        if flat and len(flat) >= 3:
            raw.append(f"{flat}hq")
            raw.append(f"{flat}inc")
    return list(dict.fromkeys(s for s in raw if s))


def location_matches(job_loc: str, desired_loc: str, remote_only: bool) -> bool:
    jl = (job_loc or "").lower().strip()
    dl = (desired_loc or "").lower().strip()
    is_rem = any(k in jl for k in ("remote", "anywhere", "distributed", "global", "work from home"))

    if remote_only:
        if not is_rem:
            return False
        if "india" in dl:
            return ("india" in jl) or ("apac" in jl) or ("global" in jl) or ("anywhere" in jl) or (jl in {"remote", "worldwide"})
        return True

    if not dl or dl in {"anywhere", "global", "worldwide", "all"}:
        return True
    if not jl or jl == "unspecified":
        return True

    parts = [p.strip() for p in re.split(r"[,/]+", dl) if p.strip()]
    primary = parts[0]
    aliases = PLACE_ALIASES.get(primary, {primary})
    if any(re.search(rf"(?<![a-z]){re.escape(a)}(?![a-z])", jl) for a in aliases):
        return True
    if is_rem and (primary in INDIA_PLACES or "india" in parts):
        if any(k in jl for k in ("india", "apac", "global", "anywhere")) or jl == "remote":
            return True
    return False


def is_official_company_domain(url: str, company: str) -> bool:
    host = (urlparse(url or "").hostname or "").lower()
    if host.startswith("www."):
        host = host[4:]
    if not host or any(host == d or host.endswith(f".{d}") for d in THIRD_PARTY_JOB_HOSTS):
        return False
    if any(
        host == d or host.endswith(f".{d}")
        for d in ("greenhouse.io", "lever.co", "ashbyhq.com", "smartrecruiters.com", "myworkdayjobs.com", "oraclecloud.com")
    ):
        return True
    comp_tokens = [
        t for t in re.findall(r"[a-z0-9]+", (company or "").lower())
        if len(t) >= 3 and t not in {"inc", "ltd", "pvt", "private", "limited", "india", "technologies", "tech", "labs", "solutions", "group", "corp", "any", "company"}
    ]
    if not comp_tokens:
        return False
    host_flat = re.sub(r"[^a-z0-9]", "", host)
    return any(tok in host_flat for tok in comp_tokens)


async def fetch_greenhouse_board(client: httpx.AsyncClient, slug: str, company_label: str, accept_job: Callable) -> list[dict]:
    out: list[dict] = []
    try:
        r = await client.get(f"https://boards-api.greenhouse.io/v1/boards/{slug}/jobs?content=true")
        if r.status_code != 200:
            return []
        for it in r.json().get("jobs") or []:
            job = accept_job(
                title=it.get("title") or "",
                raw_desc=it.get("content") or "",
                location=(it.get("location") or {}).get("name") or "Unspecified",
                url=it.get("absolute_url") or "",
                raw_posted=it.get("updated_at"),
                company=company_label,
                source="ats:greenhouse",
                platform="Official Careers (Greenhouse)",
                is_remote_hint=False,
            )
            if job:
                out.append(job)
    except Exception:
        return []
    return out


async def fetch_lever_board(client: httpx.AsyncClient, slug: str, company_label: str, accept_job: Callable) -> list[dict]:
    out: list[dict] = []
    try:
        r = await client.get(f"https://api.lever.co/v0/postings/{slug}?mode=json")
        if r.status_code != 200 or not isinstance(r.json(), list):
            return []
        for it in r.json():
            job = accept_job(
                title=it.get("text") or "",
                raw_desc=it.get("descriptionPlain") or it.get("description") or "",
                location=(it.get("categories") or {}).get("location") or "Unspecified",
                url=it.get("hostedUrl") or "",
                raw_posted=it.get("createdAt"),
                company=company_label,
                source="ats:lever",
                platform="Official Careers (Lever)",
                is_remote_hint=False,
            )
            if job:
                out.append(job)
    except Exception:
        return []
    return out


async def fetch_ashby_board(client: httpx.AsyncClient, slug: str, company_label: str, accept_job: Callable) -> list[dict]:
    out: list[dict] = []
    try:
        r = await client.get(f"https://api.ashbyhq.com/posting-api/job-board/{slug}")
        if r.status_code != 200:
            return []
        for it in r.json().get("jobs") or []:
            job = accept_job(
                title=it.get("title") or "",
                raw_desc=it.get("descriptionPlain") or it.get("descriptionHtml") or "",
                location=it.get("location") or "Unspecified",
                url=it.get("jobUrl") or "",
                raw_posted=it.get("publishedAt"),
                company=company_label,
                source="ats:ashby",
                platform="Official Careers (Ashby)",
                is_remote_hint=bool(it.get("isRemote")),
            )
            if job:
                out.append(job)
    except Exception:
        return []
    return out


async def fetch_smartrecruiters_board(client: httpx.AsyncClient, slug: str, company_label: str, accept_job: Callable) -> list[dict]:
    out: list[dict] = []
    try:
        r = await client.get(f"https://api.smartrecruiters.com/v1/companies/{slug}/postings?limit=60")
        if r.status_code != 200:
            return []
        for it in r.json().get("content") or []:
            loc_obj = it.get("location") or {}
            loc = ", ".join(x for x in [loc_obj.get("city"), loc_obj.get("country")] if x) or "Unspecified"
            jid = it.get("id")
            if not jid:
                continue
            job = accept_job(
                title=it.get("name") or "",
                raw_desc="",
                location=loc,
                url=f"https://jobs.smartrecruiters.com/{slug}/{jid}",
                raw_posted=it.get("releasedDate"),
                company=company_label,
                source="ats:smartrecruiters",
                platform="Official Careers (SmartRecruiters)",
                is_remote_hint=bool(loc_obj.get("remote")),
            )
            if job:
                out.append(job)
    except Exception:
        return []
    return out


async def fetch_workday_board(
    client: httpx.AsyncClient, host: str, tenant: str, site: str,
    company_label: str, roles: list[str], accept_job: Callable,
) -> list[dict]:
    out: list[dict] = []
    endpoint = f"https://{host}/wday/cxs/{tenant}/{site}/jobs"
    headers = {"Content-Type": "application/json", "Accept": "application/json"}
    seen_paths: set[str] = set()

    for role in roles[:2]:
        try:
            r = await client.post(endpoint, json={"appliedFacets": {}, "limit": 20, "offset": 0, "searchText": role}, headers=headers)
            if r.status_code != 200:
                continue
            for it in r.json().get("jobPostings") or []:
                ext = it.get("externalPath") or ""
                if not ext or ext in seen_paths:
                    continue
                seen_paths.add(ext)
                url = f"https://{host}/en-US/{site}{ext}" if ext.startswith("/") else f"https://{host}/{site}/{ext}"
                posted_on = it.get("postedOn") or ""
                job = accept_job(
                    title=it.get("title") or "",
                    raw_desc=" ".join(it.get("bulletFields") or []),
                    location=it.get("locationsText") or "Unspecified",
                    url=url,
                    raw_posted=posted_on if re.match(r"^\d{4}-\d{2}-\d{2}", posted_on) else None,
                    company=company_label,
                    source="ats:workday",
                    platform=f"Official Careers ({company_label})",
                    is_remote_hint=False,
                )
                if job:
                    out.append(job)
        except Exception:
            continue
    return out


async def fetch_amazon_jobs(
    client: httpx.AsyncClient, roles: list[str], location: str, accept_job: Callable,
) -> list[dict]:
    out: list[dict] = []
    seen_ids: set[str] = set()
    loc_low = (location or "").lower()
    is_india = any(p in loc_low for p in ("india", "bengaluru", "bangalore", "hyderabad", "pune", "mumbai", "chennai", "kolkata", "delhi", "noida", "gurgaon", "gurugram"))

    for role in roles[:2]:
        try:
            params = {"base_query": role, "result_limit": 20, "sort": "recent"}
            if is_india:
                params["country"] = "IND"
            r = await client.get("https://www.amazon.jobs/en/search.json", params=params)
            if r.status_code != 200:
                continue
            for it in r.json().get("jobs") or []:
                jid = str(it.get("id_icims") or it.get("id") or "")
                if jid in seen_ids:
                    continue
                seen_ids.add(jid)
                path = it.get("job_path") or ""
                url = f"https://www.amazon.jobs{path}" if path.startswith("/") else (it.get("url_next_step") or "")
                job = accept_job(
                    title=it.get("title") or "",
                    raw_desc=f"{it.get('description_short') or ''} {it.get('basic_qualifications') or ''}",
                    location=it.get("normalized_location") or it.get("location") or "Unspecified",
                    url=url,
                    raw_posted=it.get("posted_date"),
                    company="Amazon",
                    source="ats:amazon",
                    platform="Official Careers (Amazon)",
                    is_remote_hint="remote" in (it.get("normalized_location") or "").lower(),
                )
                if job:
                    out.append(job)
        except Exception:
            continue
    return out


async def _query_directory_entry(
    client: httpx.AsyncClient, entry: dict, roles: list[str], location: str, accept_job: Callable,
) -> list[dict]:
    ats = entry.get("ats")
    name = entry["name"]
    if ats == "greenhouse":
        return await fetch_greenhouse_board(client, entry["slug"], name, accept_job)
    if ats == "lever":
        return await fetch_lever_board(client, entry["slug"], name, accept_job)
    if ats == "ashby":
        return await fetch_ashby_board(client, entry["slug"], name, accept_job)
    if ats == "smartrecruiters":
        return await fetch_smartrecruiters_board(client, entry["slug"], name, accept_job)
    if ats == "workday":
        return await fetch_workday_board(client, entry["host"], entry["tenant"], entry["site"], name, roles, accept_job)
    if ats == "amazon":
        return await fetch_amazon_jobs(client, roles, location, accept_job)
    return []


def _discover_company_career_domain_sync(company: str) -> Optional[str]:
    """Finds any company's own official career host while ignoring third-party job boards."""
    query = f'"{company}" careers OR jobs official'
    try:
        with DDGS() as ddgs:
            hits = list(ddgs.text(query, max_results=8))
        for hit in hits:
            href = (hit.get("href") or "").strip()
            if href and is_official_company_domain(href, company):
                host = (urlparse(href).hostname or "").lower()
                if host:
                    return host
    except Exception:
        return None
    return None


def _ddgs_site_search_sync(
    site_clause: str,
    roles: list[str],
    company: str,
    location: str,
    level_suffix: str,
    remote_only: bool,
    hours_old: int,
    source_tag: str,
    platform_override: Optional[str],
    accept_ddgs_hit: Callable,
    max_results: int = 10,
) -> list[dict]:
    is_any = company == "any company"
    loc = "Remote" if remote_only else location
    timelimit = "d" if hours_old <= 24 else ("w" if hours_old <= 168 else "m")
    role_or = " OR ".join(f'"{r}"' for r in roles[:3])
    role_clause = f"({role_or})" if len(roles) > 1 else role_or
    extra = f" {level_suffix}" if level_suffix else ""
    loc_term = "" if (not loc or loc.lower() in {"anywhere", "global"}) else f" {loc}"

    query = (
        f"{site_clause} {role_clause}{extra}{loc_term}"
        if is_any
        else f"{site_clause} {role_clause}{extra}"
    )

    out: list[dict] = []
    try:
        with DDGS() as ddgs:
            hits = list(ddgs.text(query, timelimit=timelimit, max_results=max_results))
        for h in hits:
            job = accept_ddgs_hit(h, source_tag=source_tag, platform_override=platform_override)
            if job:
                out.append(job)
    except Exception:
        return []
    return out


async def search_specific_company_careers(
    client: httpx.AsyncClient,
    company: str,
    roles: list[str],
    location: str,
    level_suffix: str,
    remote_only: bool,
    hours_old: int,
    accept_job: Callable,
    accept_ddgs_hit: Callable,
) -> list[dict]:
    """Searches any user-specified company's official career portal & ATS endpoints."""
    tasks = []
    entries = find_directory_entries(company)
    known_custom_domains: list[str] = []
    has_direct_ats = False

    for entry in entries:
        if entry.get("ats") == "custom" and entry.get("domain"):
            known_custom_domains.append(entry["domain"])
        else:
            has_direct_ats = True
            tasks.append(_query_directory_entry(client, entry, roles, location, accept_job))

    if not has_direct_ats:
        for slug in slug_variants(company)[:3]:
            tasks.append(fetch_greenhouse_board(client, slug, company, accept_job))
            tasks.append(fetch_lever_board(client, slug, company, accept_job))
            tasks.append(fetch_ashby_board(client, slug, company, accept_job))
            tasks.append(fetch_smartrecruiters_board(client, slug, company, accept_job))

    for dom in known_custom_domains:
        tasks.append(
            asyncio.to_thread(
                _ddgs_site_search_sync,
                f"site:{dom}", roles, company, location, level_suffix,
                remote_only, hours_old, "official_career:direct", f"Official Careers ({company})",
                accept_ddgs_hit, 12,
            )
        )

    if not known_custom_domains:
        async def _discover_and_search_official_site() -> list[dict]:
            official_host = await asyncio.to_thread(_discover_company_career_domain_sync, company)
            collected: list[dict] = []
            if official_host:
                collected.extend(
                    await asyncio.to_thread(
                        _ddgs_site_search_sync,
                        f"site:{official_host}", roles, company, location, level_suffix,
                        remote_only, hours_old, "official_career:direct", f"Official Careers ({company})",
                        accept_ddgs_hit, 10,
                    )
                )
            ats_clause = f'(site:myworkdayjobs.com OR site:boards.greenhouse.io OR site:jobs.lever.co OR site:jobs.ashbyhq.com OR site:oraclecloud.com) "{company}"'
            collected.extend(
                await asyncio.to_thread(
                    _ddgs_site_search_sync,
                    ats_clause, roles, company, location, level_suffix,
                    remote_only, hours_old, "official_career:ats", f"Official Careers ({company})",
                    accept_ddgs_hit, 10,
                )
            )
            return collected

        tasks.append(_discover_and_search_official_site())

    batches = await asyncio.gather(*tasks, return_exceptions=True)
    out: list[dict] = []
    for b in batches:
        if isinstance(b, list):
            out.extend(b)
    return out


async def search_all_company_careers(
    client: httpx.AsyncClient,
    roles: list[str],
    location: str,
    level_suffix: str,
    remote_only: bool,
    hours_old: int,
    accept_job: Callable,
    accept_ddgs_hit: Callable,
    focused_mode: bool = False,
) -> list[dict]:
    """Scans direct ATS APIs + split official career portals across all companies."""
    by_name = {e["name"]: e for e in COMPANY_CAREER_DIRECTORY}
    board_names = ANY_COMPANY_DIRECT_BOARDS if focused_mode else ANY_COMPANY_DIRECT_BOARDS[:14]
    sem = asyncio.Semaphore(8)

    async def _run_board(entry: dict) -> list[dict]:
        async with sem:
            return await _query_directory_entry(client, entry, roles, location, accept_job)

    tasks = [_run_board(by_name[n]) for n in board_names if n in by_name]

    ddgs_sem = asyncio.Semaphore(3)

    async def _run_group(tag: str, site_clause: str) -> list[dict]:
        async with ddgs_sem:
            return await asyncio.to_thread(
                _ddgs_site_search_sync,
                site_clause, roles, "any company", location, level_suffix,
                remote_only, hours_old, f"official_career:{tag}", None,
                accept_ddgs_hit, 10 if focused_mode else 8,
            )

    for tag, site_clause in OFFICIAL_CAREERS_DDGS_GROUPS:
        tasks.append(_run_group(tag, site_clause))

    batches = await asyncio.gather(*tasks, return_exceptions=True)
    out: list[dict] = []
    for b in batches:
        if isinstance(b, list):
            out.extend(b)
    return out