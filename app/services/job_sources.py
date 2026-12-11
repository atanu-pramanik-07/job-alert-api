import asyncio
import html
import re
from datetime import datetime, timedelta, timezone
from itertools import zip_longest
from typing import Any, Optional
from urllib.parse import parse_qsl, urlencode, urlparse, urlunparse

import httpx
from bs4 import BeautifulSoup
from ddgs import DDGS
from jobspy import scrape_jobs

from app.config import get_settings
from app.services.company_careers import (
    is_official_company_domain,
    location_matches,
    search_all_company_careers,
    search_specific_company_careers,
)
from app.services.scraper import USER_AGENT

SENIOR = [
    "senior", "sr", "staff", "principal", "lead", "manager", "director", "head",
    "architect", "vp", "vice president", "chief", "distinguished", "fellow",
]
ENTRY = [
    "intern", "internship", "new grad", "graduate", "fresher", "trainee",
    "apprentice", "entry level", "junior", "jr",
]

LEVELS = {
    "intern": {
        "label": "Internship",
        "search_suffix": "intern",
        "need": ["intern", "internship", "trainee", "apprentice", "co op"],
        "skip": [],
        "max_years": None,
    },
    "fresher": {
        "label": "Fresher (0-1 year)",
        "search_suffix": "fresher",
        "need": [],
        "skip": SENIOR + ["ii", "iii", "iv", "2", "3", "4", "sde2", "sde3", "swe2", "swe3", "intern", "internship", "experienced"],
        "max_years": 1,
    },
    "1-3": {
        "label": "1-3 years",
        "search_suffix": "",
        "need": [],
        "skip": SENIOR + ["iii", "iv", "3", "4", "sde3", "swe3", "intern", "internship"],
        "max_years": 3,
    },
    "3-6": {
        "label": "3-6 years",
        "search_suffix": "senior",
        "need": [],
        "skip": ["principal", "staff", "director", "vp", "vice president", "chief", "head", "distinguished", "fellow"] + ENTRY,
        "max_years": 6,
    },
    "6+": {
        "label": "6+ years",
        "search_suffix": "staff",
        "need": [],
        "skip": ENTRY + ["associate"],
        "max_years": None,
    },
    "any": {
        "label": "Any experience",
        "search_suffix": "",
        "need": [],
        "skip": [],
        "max_years": None,
    },
}
LEVEL_ORDER = ["intern", "fresher", "1-3", "3-6", "6+", "any"]

ROLE_SYNONYMS = {
    "data scientist": ["data scientist", "data science", "applied scientist", "ml scientist", "machine learning scientist", "decision scientist"],
    "ai ml engineer": ["ai ml engineer", "ai/ml engineer", "ml engineer", "machine learning engineer", "ai engineer", "artificial intelligence engineer", "deep learning engineer", "applied ai engineer", "genai engineer", "generative ai engineer", "llm engineer", "agentic ai engineer"],
    "machine learning engineer": ["machine learning engineer", "ml engineer", "ai ml engineer", "ai/ml engineer", "deep learning engineer", "applied ml engineer", "mlops engineer"],
    "ai engineer": ["ai engineer", "generative ai engineer", "genai engineer", "llm engineer", "agentic ai engineer", "applied ai engineer", "ai ml engineer", "ai/ml engineer"],
    "generative ai engineer": ["generative ai", "genai", "llm engineer", "agentic ai", "ai engineer", "applied ai"],
    "llm engineer": ["llm engineer", "generative ai", "genai", "nlp engineer", "ai engineer", "agentic ai"],
    "agentic ai engineer": ["agentic ai", "ai agent", "llm engineer", "generative ai", "genai", "ai engineer"],
    "deep learning engineer": ["deep learning", "computer vision engineer", "nlp engineer", "ml engineer", "ai engineer"],
    "computer vision engineer": ["computer vision", "cv engineer", "perception engineer", "image processing engineer", "vision engineer"],
    "nlp engineer": ["nlp engineer", "natural language processing", "llm engineer", "conversational ai", "speech engineer"],
    "mlops engineer": ["mlops", "ml ops", "machine learning operations", "ml platform engineer", "ai infrastructure"],
    "data analyst": ["data analyst", "analytics engineer", "business intelligence analyst", "bi analyst", "product analyst", "business analyst"],
    "data engineer": ["data engineer", "analytics engineer", "big data engineer", "etl developer", "data platform engineer"],
    "analytics engineer": ["analytics engineer", "data engineer", "data analyst", "bi engineer"],
    "software engineer": ["software engineer", "software developer", "software development engineer", "sde", "swe", "member of technical staff", "mts", "application developer"],
    "software development engineer": ["software development engineer", "software engineer", "software developer", "sde", "swe"],
    "backend engineer": ["backend engineer", "back end engineer", "backend developer", "back end developer", "server side engineer", "api developer", "python backend", "fastapi", "django developer", "node.js developer", "java backend", "golang developer"],
    "frontend engineer": ["frontend engineer", "front end engineer", "frontend developer", "front end developer", "react developer", "ui engineer", "angular developer", "vue developer"],
    "full stack engineer": ["full stack", "fullstack", "full-stack", "mern", "mean stack"],
    "python backend engineer": ["python backend", "python developer", "python engineer", "fastapi", "django", "flask developer", "backend engineer"],
    "fastapi developer": ["fastapi", "python backend", "python developer", "backend engineer"],
    "react developer": ["react developer", "react.js", "reactjs", "frontend engineer", "frontend developer", "next.js"],
    "node.js developer": ["node.js", "nodejs", "node developer", "backend engineer", "backend developer"],
    "java backend engineer": ["java backend", "java developer", "spring boot", "java engineer", "backend engineer"],
    "c++ software engineer": ["c++", "cpp engineer", "cpp developer", "systems engineer", "embedded software"],
    "devops engineer": ["devops", "site reliability", "sre", "cloud engineer", "infrastructure engineer", "platform engineer"],
    "cloud engineer": ["cloud engineer", "aws engineer", "azure engineer", "gcp engineer", "devops", "sre"],
    "site reliability engineer": ["site reliability", "sre", "devops", "platform engineer", "infrastructure engineer"],
    "cybersecurity engineer": ["cybersecurity", "security engineer", "appsec", "infosec", "soc analyst", "penetration tester"],
    "android developer": ["android developer", "android engineer", "kotlin developer", "mobile engineer"],
    "ios developer": ["ios developer", "ios engineer", "swift developer", "mobile engineer"],
    "flutter developer": ["flutter developer", "flutter engineer", "dart developer", "mobile developer"],
    "product manager": ["product manager", "associate product manager", "apm", "technical product manager", "tpm"],
    "ui ux designer": ["ui ux", "ui/ux", "product designer", "ux designer", "ui designer"],
}

NON_TECH_BLOCKLIST = {
    "lab assistant", "laboratory", "chemistry", "chemist", "cosmetic", "cosmetics",
    "pharma", "pharmaceutical", "pharmacist", "biology", "biologist", "microbiology",
    "clinical", "nurse", "nursing", "medical representative", "doctor", "dentist",
    "data entry", "back office", "telecaller", "telesales", "bpo", "call center",
    "voice process", "non voice", "customer support executive", "receptionist",
    "beautician", "salon", "delivery boy", "driver", "housekeeping", "security guard",
    "field sales", "door to door", "cold calling", "real estate agent", "insurance agent",
    "r&d executive", "r & d executive", "quality control chemist", "qc chemist", "qa chemist",
    "food technologist", "nutritionist", "dietitian", "civil site", "mechanical fitter",
}

TECH_ROLE_SIGNALS = {
    "ai", "ml", "data", "software", "sde", "swe", "engineer", "developer", "backend",
    "frontend", "fullstack", "full", "stack", "python", "java", "cpp", "c++", "golang",
    "react", "node", "fastapi", "devops", "cloud", "sre", "nlp", "vision", "llm",
    "genai", "mlops", "cybersecurity", "android", "ios", "flutter", "robotics", "qa",
    "automation", "analytics", "analyst", "scientist", "product", "ui", "ux",
}

NUM_WORDS = {"one": 1, "two": 2, "three": 3, "four": 4, "five": 5, "six": 6, "seven": 7, "eight": 8, "nine": 9, "ten": 10}
YEARS_RE = re.compile(r"(?<![\d.$])(\d{1,2})\s*(?:\+|plus)?\s*(?:(?:-|–|—|to)\s*\d{1,2}\s*\+?\s*)?(?:years?|yrs?)\b", re.I)
STOP_WORDS = {"and", "or", "of", "the", "in", "for", "to", "a", "an", "at", "with", "i", "ii", "iii", "1", "2", "3"}
GENERIC_ROLE_WORDS = {
    "engineer", "developer", "intern", "internship", "senior", "junior", "associate",
    "lead", "manager", "specialist", "consultant", "architect", "staff", "trainee",
    "fresher", "entry", "level", "executive", "assistant", "officer", "scientist",
}
GENERIC_URL_SEGMENTS = {"jobs", "job", "companies", "company", "careers", "career", "l", "positions", "openings", "detail", "internship", "internships"}
TRACKING_PARAMS = {"utm_source", "utm_medium", "utm_campaign", "utm_term", "utm_content", "ref", "refsrc", "src", "trk", "fbclid", "gclid"}
COUNTRY_ALIASES = {"us": "usa", "u.s.": "usa", "united states": "usa", "united kingdom": "uk", "great britain": "uk"}

PORTAL_SITE_QUERIES = {
    "internshala": "(site:internshala.com/job/detail OR site:internshala.com/internship/detail)",
    "foundit": "site:foundit.in/job",
    "unstop": "(site:unstop.com/jobs OR site:unstop.com/internships)",
    "acciojob": "(site:acciojob.com/jobs OR site:placement.acciojob.com/jobs OR site:talent.acciojob.com/jobs)",
    "ycombinator": "(site:workatastartup.com/jobs OR site:ycombinator.com/companies)",
    "cutshort": "site:cutshort.io/job",
    "wellfound": "site:wellfound.com/jobs",
}


def _words(text: str) -> list[str]:
    return re.findall(r"[a-z0-9]+", (text or "").lower())


def _norm(text: str) -> str:
    return " " + " ".join(re.findall(r"[a-z0-9+#.]+", (text or "").lower())) + " "


def _has_phrase(text: str, phrase: str) -> bool:
    p = _norm(phrase).strip()
    return bool(p) and (f" {p} " in _norm(text))


def extract_min_years(text: str) -> Optional[int]:
    if not text:
        return None
    t = re.sub(r"\b(" + "|".join(NUM_WORDS) + r")\b", lambda m: str(NUM_WORDS[m.group(1).lower()]), text, flags=re.I)
    found = []
    for m in YEARS_RE.finditer(t):
        n = int(m.group(1))
        around = t[max(0, m.start() - 40): m.end() + 80].lower()
        if n <= 20 and re.search(r"experience|\bexp\b|working|industry|professional", around):
            found.append(n)
    return min(found) if found else None


def format_source_platform(source: str, url: str = "") -> str:
    s = source.lower()
    known = {
        "jobspy:linkedin": "LinkedIn",
        "jobspy:indeed": "Indeed",
        "jobspy:naukri": "Naukri",
        "jobspy:glassdoor": "Glassdoor",
        "jobspy:zip_recruiter": "ZipRecruiter",
        "ats:greenhouse": "Official Careers (Greenhouse)",
        "ats:lever": "Official Careers (Lever)",
        "ats:ashby": "Official Careers (Ashby)",
        "ats:smartrecruiters": "Official Careers (SmartRecruiters)",
        "ats:workday": "Official Careers (Workday)",
        "ats:amazon": "Official Careers (Amazon)",
        "feed:remotive": "Remotive (Startup)",
        "feed:arbeitnow": "Arbeitnow (Startup)",
    }
    if s in known:
        return known[s]
    host = (urlparse(url).hostname or "").lower()
    host_map = [
        ("internshala.com", "Internshala"),
        ("foundit.in", "Foundit"),
        ("unstop.com", "Unstop"),
        ("acciojob.com", "AccioJob"),
        ("workatastartup.com", "Y Combinator"),
        ("ycombinator.com", "Y Combinator"),
        ("cutshort.io", "Cutshort"),
        ("wellfound.com", "Wellfound"),
        ("greenhouse.io", "Official Careers (Greenhouse)"),
        ("lever.co", "Official Careers (Lever)"),
        ("ashbyhq.com", "Official Careers (Ashby)"),
        ("smartrecruiters.com", "Official Careers (SmartRecruiters)"),
        ("myworkdayjobs.com", "Official Careers (Workday)"),
        ("oraclecloud.com", "Official Careers (Oracle)"),
        ("amazon.jobs", "Official Careers (Amazon)"),
        ("google.com", "Official Careers (Google)"),
        ("microsoft.com", "Official Careers (Microsoft)"),
        ("apple.com", "Official Careers (Apple)"),
        ("metacareers.com", "Official Careers (Meta)"),
    ]
    for dom, label in host_map:
        if dom in host or dom.split(".")[0] in s:
            return label
    if s.startswith("official_career:") or "careers." in host or "jobs." in host:
        clean_host = host[4:] if host.startswith("www.") else host
        return f"Official Careers ({clean_host})" if clean_host else "Official Careers"
    return source.replace("_", " ").title()


def _safe_str(val: Any, default: str = "") -> str:
    if val is None or val != val:
        return default
    text = str(val).strip()
    return default if text.lower() in {"nan", "none", "nat"} else text


def _safe_bool(val: Any) -> Optional[bool]:
    if val is None or val != val:
        return None
    if isinstance(val, bool):
        return val
    low = str(val).strip().lower()
    return True if low in {"true", "1", "yes"} else (False if low in {"false", "0", "no"} else None)


def _strip_html(raw: Optional[str], max_len: int = 380) -> str:
    if not raw:
        return ""
    text = str(raw)
    for _ in range(3):
        unescaped = html.unescape(text)
        cleaned = (
            BeautifulSoup(unescaped, "lxml").get_text(" ", strip=True)
            if ("<" in unescaped and ">" in unescaped)
            else unescaped
        )
        if cleaned == text:
            break
        text = cleaned
    text = re.sub(r"<[^>]+>", " ", text)
    text = re.sub(r"(\*\*|__|~~|`+|#{1,6}\s*)", "", text)
    text = text.replace("\xa0", " ")
    return re.sub(r"\s+", " ", text).strip()[:max_len]


def _parse_posted_dt(val: Any) -> tuple[Optional[datetime], bool]:
    s = _safe_str(val)
    if not s:
        return None, False
    if s.isdigit():
        ts = int(s)
        if ts > 1_000_000_000_000:
            ts = ts / 1000.0
        if ts > 1_000_000_000:
            return datetime.fromtimestamp(ts, tz=timezone.utc), True
        return None, False

    m = re.match(
        r"^(\d{4})-(\d{2})-(\d{2})(?:[T ](\d{2}):(\d{2})(?::(\d{2}))?(?:\.\d+)?(?:Z|([+-]\d{2}):?(\d{2}))?)?",
        s,
    )
    if not m:
        return None, False

    y, mo, d = int(m.group(1)), int(m.group(2)), int(m.group(3))
    try:
        if m.group(4) is not None:
            hh, mi, ss = int(m.group(4)), int(m.group(5)), int(m.group(6) or 0)
            tz = timezone.utc
            if m.group(7) and m.group(8):
                sign = 1 if m.group(7).startswith("+") else -1
                tz = timezone(timedelta(hours=sign * int(m.group(7)[1:]), minutes=sign * int(m.group(8))))
            return datetime(y, mo, d, hh, mi, ss, tzinfo=tz).astimezone(timezone.utc), True
        return datetime(y, mo, d, tzinfo=timezone.utc), False
    except ValueError:
        return None, False


def _is_within_hours(val: Any, hours_old: int) -> bool:
    dt, has_time = _parse_posted_dt(val)
    if dt is None:
        return True
    now = datetime.now(timezone.utc)
    if has_time:
        return ((now - dt).total_seconds() / 3600.0) <= hours_old
    max_days = max(1, (hours_old + 23) // 24)
    return (now.date() - dt.date()).days <= max_days


def _format_posted_at(val: Any) -> Optional[str]:
    dt, has_time = _parse_posted_dt(val)
    if dt is None:
        s = _safe_str(val)
        return s[:10] if s else None
    if has_time:
        age_sec = max(0, (datetime.now(timezone.utc) - dt).total_seconds())
        if age_sec < 3600:
            return f"{max(1, int(age_sec // 60))}m ago"
        if age_sec < 86400:
            return f"{int(age_sec // 3600)}h ago"
    return dt.strftime("%Y-%m-%d")


def _normalize_url(url: str) -> str:
    p = urlparse(url.strip())
    kept = sorted((k, v) for k, v in parse_qsl(p.query) if k.lower() not in TRACKING_PARAMS)
    return urlunparse((p.scheme.lower(), p.netloc.lower(), p.path.rstrip("/"), "", urlencode(kept), ""))


def is_individual_job_url(url: str) -> bool:
    p = urlparse((url or "").strip())
    host = (p.hostname or "").lower()
    path = (p.path or "").lower().rstrip("/")
    if not host or not path or path == "/":
        return False

    bad_segments = (
        "/blog/", "/blogs/", "/article/", "/articles/", "/job-description/",
        "/placement-highlights", "/courses/", "/training/", "/trainings/",
        "/salary/", "/reviews/", "/interview-questions/", "/about-us", "/login", "/signup",
        "/privacy", "/terms", "/investor", "/press/", "/newsroom/",
    )
    if any(b in path for b in bad_segments):
        return False

    if "internshala.com" in host:
        return "/job/detail/" in path or "/internship/detail/" in path
    if "foundit.in" in host:
        return "/job/" in path and bool(re.search(r"-\d{5,}$", path))
    if "unstop.com" in host:
        return ("/jobs/" in path or "/internships/" in path) and bool(re.search(r"-\d{4,}$", path))
    if "acciojob.com" in host:
        return ("/jobs" in path and path != "/jobs") or "/drive" in path or "placement.acciojob.com" in host or "talent.acciojob.com" in host
    if "cutshort.io" in host:
        return "/job/" in path and "/job-description/" not in path
    if "wellfound.com" in host:
        return "/jobs/" in path and bool(re.search(r"/jobs/\d+", path))
    if "workatastartup.com" in host or "ycombinator.com" in host:
        return "/jobs/" in path and len([x for x in path.split("/") if x]) >= 2
    if "greenhouse.io" in host:
        return "/jobs/" in path
    if "lever.co" in host or "ashbyhq.com" in host or "smartrecruiters.com" in host:
        return len([x for x in path.split("/") if x]) >= 2
    if "myworkdayjobs.com" in host:
        return "/job/" in path
    if "oraclecloud.com" in host:
        return "/job/" in path or "/requisition/" in path
    if "amazon.jobs" in host:
        return "/jobs/" in path and bool(re.search(r"/jobs/\d+", path))
    if "google.com" in host:
        return "/jobs/results/" in path
    if "microsoft.com" in host:
        return "/job/" in path or "/jobs/" in path
    if "apple.com" in host:
        return "/details/" in path
    if "metacareers.com" in host:
        return "/jobs/" in path and bool(re.search(r"/jobs/\d+", path))
    if path in {"/careers", "/career", "/jobs", "/job", "/openings"} and not p.query:
        return False
    return True


def _match_single_role(title: str, snippet: str, role: str) -> bool:
    t_low = (title or "").lower()
    s_low = (snippet or "")[:650].lower()
    r_tokens = [w for w in re.findall(r"[a-z0-9+#.]+", role.lower()) if len(w) > 1 and w not in STOP_WORDS]
    if not r_tokens:
        return True

    is_tech_query = any(tok in TECH_ROLE_SIGNALS for tok in r_tokens)
    if is_tech_query:
        for bad in NON_TECH_BLOCKLIST:
            if _has_phrase(t_low, bad):
                return False
            if bad in {"chemistry", "cosmetic", "cosmetics", "pharma", "pharmaceutical", "data entry", "telecaller", "bpo"} and bad in s_low:
                if not _has_phrase(t_low, role):
                    return False

    if _has_phrase(t_low, role):
        return True

    norm_role = " ".join(r_tokens)
    core_role = " ".join(w for w in r_tokens if w not in {"intern", "internship", "fresher", "junior", "senior", "lead", "1", "2"})
    syns = ROLE_SYNONYMS.get(norm_role) or ROLE_SYNONYMS.get(core_role)
    if syns:
        if any(_has_phrase(t_low, syn) for syn in syns):
            return True
        if core_role in {"ai ml engineer", "machine learning engineer", "ai engineer"}:
            if any(_has_phrase(t_low, k) for k in ["ai", "ml", "machine learning", "deep learning", "nlp", "computer vision", "llm", "genai"]) and any(
                _has_phrase(t_low, k) for k in ["engineer", "developer", "intern", "scientist", "researcher"]
            ):
                return True
        if core_role == "data scientist":
            if ("data" in re.findall(r"[a-z0-9]+", t_low)) and any(k in t_low for k in ["scien", "ml", "machine learning", "ai", "analytics"]):
                return True
        return False

    specific = [w for w in r_tokens if w not in GENERIC_ROLE_WORDS]
    if specific:
        title_words = set(re.findall(r"[a-z0-9+#.]+", t_low))
        return all(any(tw == sw or tw.startswith(sw) for tw in title_words) for sw in specific)
    return all(_has_phrase(t_low, w) for w in r_tokens)


def match_desired_roles(title: str, snippet: str, roles: list[str]) -> Optional[str]:
    for role in roles:
        if _match_single_role(title, snippet, role):
            return role
    return None


def _matches_level_and_type(title: str, snippet: str, matched_role: str, level: str, job_type: str) -> tuple[bool, Optional[int]]:
    cfg = LEVELS.get(level, LEVELS["any"])
    role_words = set(_words(matched_role))
    det_yrs = extract_min_years(f"{title} {snippet}")

    if cfg.get("need") and not any(_has_phrase(title, n) or _has_phrase(snippet[:160], n) for n in cfg["need"]):
        return False, det_yrs
    for x in cfg.get("skip", []):
        xw = set(_words(x))
        if xw and xw <= role_words:
            continue
        if _has_phrase(title, x):
            return False, det_yrs
    if cfg.get("max_years") is not None and det_yrs is not None and det_yrs > cfg["max_years"]:
        return False, det_yrs

    hay = f"{title} {snippet}".lower()
    if job_type == "internship" and not any(_has_phrase(hay, k) for k in ["intern", "internship", "trainee", "co op"]):
        return False, det_yrs
    if job_type == "contract" and not any(k in hay for k in ["contract", "freelance", "consultant", "temporary"]):
        return False, det_yrs
    if job_type == "parttime" and not any(k in hay for k in ["part-time", "part time"]):
        return False, det_yrs
    if job_type == "fulltime" and any(_has_phrase(title, k) for k in ["intern", "internship"]):
        return False, det_yrs
    return True, det_yrs


def _clean_discovered_title_company(raw_title: str, href: str, fallback_company: str) -> tuple[str, str]:
    t = _strip_html(raw_title, 200)
    t = re.sub(
        r"\s*[\|\-–—•]\s*(Wellfound|Unstop|Internshala|Foundit|Cutshort|AccioJob|Work at a Startup|Y Combinator|Greenhouse|Lever|Ashby|LinkedIn|Careers).*$",
        "",
        t,
        flags=re.I,
    ).strip()

    company = fallback_company
    m_at = re.search(r"^(.*?)\s+(?:job\s+)?at\s+([A-Za-z0-9&.,'() -]{2,45})(?:\s*[•\|\-–—].*)?$", t, flags=re.I)
    if m_at and len(m_at.group(1).strip()) >= 3:
        t = m_at.group(1).strip(" -|•")
        if fallback_company == "any company":
            company = m_at.group(2).strip(" -|•")

    if company == "any company":
        parts = [p for p in urlparse(href).path.split("/") if p]
        host = (urlparse(href).hostname or "").lower()
        if any(d in host for d in ("greenhouse.io", "lever.co", "ashbyhq.com", "smartrecruiters.com")) and parts and parts[0].lower() not in GENERIC_URL_SEGMENTS:
            company = parts[0].replace("-", " ").title()
        elif "myworkdayjobs.com" in host:
            company = host.split(".")[0].replace("-", " ").title()
        elif "amazon.jobs" in host:
            company = "Amazon"
        elif "google.com" in host:
            company = "Google"
        elif "microsoft.com" in host:
            company = "Microsoft"
        elif "apple.com" in host:
            company = "Apple"
        elif "metacareers.com" in host:
            company = "Meta"
        else:
            company = format_source_platform("", href)

    return t[:150] or raw_title[:150], company


def _run_jobspy_sync(
    roles: list[str], company: str, location: str, country: str,
    experience_level: str, job_type: str, sites: list[str],
    remote_only: bool, hours_old: int, results_wanted: int,
) -> list[dict]:
    if not sites:
        return []
    is_any = company == "any company"
    sfx = LEVELS.get(experience_level, LEVELS["any"]).get("search_suffix", "")
    norm_country = COUNTRY_ALIASES.get(country.strip().lower(), country.strip().lower())
    jtype = "internship" if (experience_level == "intern" and job_type == "any") else (None if job_type == "any" else job_type)
    per_role_limit = max(8, (results_wanted // max(1, len(roles))) + 4)

    rows: list[dict] = []
    for role in roles[:4]:
        term = " ".join([role] + ([sfx] if sfx and sfx not in role.lower() else []) + ([] if is_any else [company]))
        for site in sites:
            try:
                indeed_early = site == "indeed" and hours_old <= 24
                kw = dict(
                    site_name=[site],
                    search_term=term,
                    location="Remote" if (remote_only and not indeed_early) else location,
                    results_wanted=per_role_limit,
                    hours_old=hours_old,
                    is_remote=False if indeed_early else remote_only,
                    country_indeed=norm_country,
                    verbose=0,
                )
                if jtype and not indeed_early:
                    kw["job_type"] = jtype

                df = scrape_jobs(**kw)
                if df is None or df.empty:
                    continue
                for _, row in df.iterrows():
                    comp = _safe_str(row.get("company"), "Unknown")
                    title = _safe_str(row.get("title"))
                    url = _safe_str(row.get("job_url_direct")) or _safe_str(row.get("job_url"))
                    desc = _strip_html(_safe_str(row.get("description")), 1500)
                    loc_str = _safe_str(row.get("location"), location)
                    is_rem = _safe_bool(row.get("is_remote"))
                    raw_date = row.get("date_posted")

                    if not title or not url or (not is_any and company.lower() not in comp.lower()):
                        continue
                    if not _is_within_hours(raw_date, hours_old):
                        continue
                    if remote_only and not (is_rem or "remote" in f"{title} {loc_str}".lower()):
                        continue

                    matched = match_desired_roles(title, desc, roles)
                    if not matched:
                        continue
                    ok, yrs = _matches_level_and_type(title, desc, matched, experience_level, job_type)
                    if not ok:
                        continue

                    src = f"jobspy:{_safe_str(row.get('site'), site)}"
                    rows.append({
                        "title": title,
                        "company": comp,
                        "location": loc_str,
                        "url": url,
                        "source": src,
                        "source_platform": format_source_platform(src, url),
                        "matched_role": matched,
                        "posted_at": _format_posted_at(raw_date),
                        "is_remote": is_rem,
                        "min_years_detected": yrs,
                        "description_snippet": desc[:350],
                    })
            except Exception:
                continue
    return rows


async def fetch_from_startup_feeds(
    client: httpx.AsyncClient, roles: list[str], company: str, location: str,
    level: str, job_type: str, remote_only: bool, hours_old: int,
) -> list[dict]:
    is_any = company == "any company"
    out: list[dict] = []

    for role in roles[:3]:
        try:
            r = await client.get("https://remotive.com/api/remote-jobs", params={"search": role})
            if r.status_code == 200:
                for it in (r.json().get("jobs") or [])[:25]:
                    title = it.get("title") or ""
                    comp = it.get("company_name") or "Unknown"
                    plain = _strip_html(it.get("description"), 1200)
                    url = it.get("url") or ""
                    raw_posted = it.get("publication_date")
                    if not url or (not is_any and company.lower() not in comp.lower()):
                        continue
                    matched = match_desired_roles(title, plain, roles)
                    if not matched or not _is_within_hours(raw_posted, hours_old):
                        continue
                    ok, yrs = _matches_level_and_type(title, plain, matched, level, job_type)
                    if ok:
                        out.append({
                            "title": title,
                            "company": comp,
                            "location": it.get("candidate_required_location") or "Remote",
                            "url": url,
                            "source": "feed:remotive",
                            "source_platform": "Remotive (Startup)",
                            "matched_role": matched,
                            "posted_at": _format_posted_at(raw_posted),
                            "is_remote": True,
                            "min_years_detected": yrs,
                            "description_snippet": plain[:350],
                        })
        except Exception:
            pass

    try:
        r = await client.get("https://www.arbeitnow.com/api/job-board-api")
        if r.status_code == 200:
            for it in r.json().get("data") or []:
                title = it.get("title") or ""
                comp = it.get("company_name") or "Unknown"
                is_rem = bool(it.get("remote"))
                plain = _strip_html(it.get("description"), 1200)
                url = it.get("url") or ""
                loc_str = it.get("location") or ("Remote" if is_rem else "Unspecified")
                raw_posted = it.get("created_at")
                if not url or (remote_only and not is_rem) or (not is_any and company.lower() not in comp.lower()):
                    continue
                if not location_matches(loc_str, location, remote_only):
                    continue
                matched = match_desired_roles(title, plain, roles)
                if not matched or not _is_within_hours(raw_posted, hours_old):
                    continue
                ok, yrs = _matches_level_and_type(title, plain, matched, level, job_type)
                if ok:
                    out.append({
                        "title": title,
                        "company": comp,
                        "location": loc_str,
                        "url": url,
                        "source": "feed:arbeitnow",
                        "source_platform": "Arbeitnow (Startup)",
                        "matched_role": matched,
                        "posted_at": _format_posted_at(raw_posted),
                        "is_remote": is_rem,
                        "min_years_detected": yrs,
                        "description_snippet": plain[:350],
                    })
    except Exception:
        pass
    return out


def _ddgs_portal_search_sync(
    portal_key: str, roles: list[str], company: str, location: str,
    level: str, job_type: str, remote_only: bool, hours_old: int, max_results: int = 10,
) -> list[dict]:
    site_clause = PORTAL_SITE_QUERIES.get(portal_key)
    if not site_clause:
        return []
    is_any = company == "any company"
    loc = "Remote" if remote_only else location
    sfx = LEVELS.get(level, LEVELS["any"]).get("search_suffix", "")
    timelimit = "d" if hours_old <= 24 else ("w" if hours_old <= 168 else "m")

    role_or = " OR ".join(f'"{r}"' for r in roles[:3])
    role_clause = f"({role_or})" if len(roles) > 1 else role_or
    extra = f" {sfx}" if sfx else ""
    loc_term = "" if portal_key in {"ycombinator", "acciojob"} and loc.lower() == "india" else f" {loc}"
    query = (
        f"{site_clause} {role_clause}{extra}{loc_term}"
        if is_any
        else f'{site_clause} "{company}" {role_clause}{extra}'
    )

    found: list[dict] = []
    try:
        with DDGS() as ddgs:
            hits = list(ddgs.text(query, timelimit=timelimit, max_results=max_results))
        for h in hits:
            href = (h.get("href") or "").strip()
            raw_title = h.get("title") or ""
            body = _strip_html(h.get("body"), 350)
            if not href or not raw_title or not is_individual_job_url(href):
                continue
            clean_title, inferred_comp = _clean_discovered_title_company(raw_title, href, company)
            if not is_any and company.lower() not in f"{inferred_comp} {raw_title} {href}".lower():
                continue
            is_rem = "remote" in f"{clean_title} {body}".lower()
            if remote_only and not is_rem:
                continue
            matched = match_desired_roles(clean_title, body, roles)
            if not matched:
                continue
            ok, yrs = _matches_level_and_type(clean_title, body, matched, level, job_type)
            if not ok:
                continue

            found.append({
                "title": clean_title,
                "company": company if not is_any else inferred_comp,
                "location": "Remote" if is_rem else loc,
                "url": href,
                "source": f"portal:{portal_key}",
                "source_platform": format_source_platform(f"portal:{portal_key}", href),
                "matched_role": matched,
                "posted_at": None,
                "is_remote": is_rem,
                "min_years_detected": yrs,
                "description_snippet": body,
            })
    except Exception:
        return []
    return found


async def aggregate_jobs_from_all_sources(
    roles: list[str], company: str, location: str, country: str,
    experience_level: str, job_type: str, sources: list[str],
    remote_only: bool, hours_old: int, max_results: int,
) -> tuple[list[dict], list[str]]:
    settings = get_settings()
    is_any, use_all = company == "any company", "all" in sources
    norm_country = COUNTRY_ALIASES.get(country.strip().lower(), country.strip().lower())
    src_set = set(sources)
    if "ats" in src_set:
        src_set.add("official_careers")

    level_suffix = LEVELS.get(experience_level, LEVELS["any"]).get("search_suffix", "")
    desired_loc = location

    def accept_career_job(
        *, title: str, raw_desc: str, location: str, url: str, raw_posted: Any,
        company: str, source: str, platform: str, is_remote_hint: bool,
    ) -> Optional[dict]:
        if not title or not url:
            return None
        plain = _strip_html(raw_desc, 1200)
        is_rem = is_remote_hint or ("remote" in f"{title} {location}".lower())
        if not location_matches(location, "Remote" if remote_only else desired_loc, remote_only):
            return None
        if not _is_within_hours(raw_posted, hours_old):
            return None
        matched = match_desired_roles(title, plain, roles)
        if not matched:
            return None
        ok, yrs = _matches_level_and_type(title, plain, matched, experience_level, job_type)
        if not ok:
            return None
        return {
            "title": title.strip()[:160],
            "company": company,
            "location": location or ("Remote" if is_rem else "Unspecified"),
            "url": url,
            "source": source,
            "source_platform": platform,
            "matched_role": matched,
            "posted_at": _format_posted_at(raw_posted),
            "is_remote": is_rem,
            "min_years_detected": yrs,
            "description_snippet": plain[:350],
        }

    def accept_career_ddgs_hit(h: dict, source_tag: str, platform_override: Optional[str]) -> Optional[dict]:
        href = (h.get("href") or "").strip()
        raw_title = h.get("title") or ""
        body = _strip_html(h.get("body"), 350)
        if not href or not raw_title or not is_individual_job_url(href):
            return None
        clean_title, inferred_comp = _clean_discovered_title_company(raw_title, href, company)
        target_comp = company if not is_any else inferred_comp
        if not is_any and not is_official_company_domain(href, company):
            return None
        is_rem = "remote" in f"{clean_title} {body}".lower()
        if remote_only and not is_rem:
            return None
        matched = match_desired_roles(clean_title, body, roles)
        if not matched:
            return None
        ok, yrs = _matches_level_and_type(clean_title, body, matched, experience_level, job_type)
        if not ok:
            return None
        return {
            "title": clean_title,
            "company": target_comp,
            "location": "Remote" if is_rem else desired_loc,
            "url": href,
            "source": source_tag,
            "source_platform": platform_override or format_source_platform(source_tag, href),
            "matched_role": matched,
            "posted_at": None,
            "is_remote": is_rem,
            "min_years_detected": yrs,
            "description_snippet": body,
        }

    jobspy_sites = [b for b in ["linkedin", "indeed", "glassdoor"] if use_all or b in src_set]
    if (use_all and norm_country == "india") or "naukri" in src_set:
        jobspy_sites.append("naukri")
    if use_all and norm_country == "usa":
        jobspy_sites.append("zip_recruiter")

    active_portals = [
        pk for pk in ["wellfound", "ycombinator", "internshala", "unstop", "cutshort", "foundit", "acciojob"]
        if use_all or pk in src_set
    ]

    async with httpx.AsyncClient(
        follow_redirects=True,
        timeout=settings.HTTP_TIMEOUT_SECONDS,
        headers={"User-Agent": USER_AGENT},
    ) as client:
        tasks = []

        # 1. Official Company Career Pages (ALWAYS runs for a specific company name, and in All / Official Careers mode)
        if not is_any:
            tasks.append(
                search_specific_company_careers(
                    client, company, roles, location, level_suffix,
                    remote_only, hours_old, accept_career_job, accept_career_ddgs_hit,
                )
            )
        elif use_all or "official_careers" in src_set:
            tasks.append(
                search_all_company_careers(
                    client, roles, location, level_suffix,
                    remote_only, hours_old, accept_career_job, accept_career_ddgs_hit,
                    focused_mode=("official_careers" in src_set),
                )
            )

        # 2. JobSpy major boards
        if jobspy_sites:
            tasks.append(
                asyncio.to_thread(
                    _run_jobspy_sync, roles, company, location, country,
                    experience_level, job_type, jobspy_sites, remote_only, hours_old, max(16, max_results),
                )
            )

        # 3. Startup JSON Feeds
        if use_all or "startups" in src_set:
            tasks.append(fetch_from_startup_feeds(client, roles, company, location, experience_level, job_type, remote_only, hours_old))

        # 4. Indian & Startup Portals
        portal_sem = asyncio.Semaphore(4)

        async def _run_portal(pk: str) -> list[dict]:
            async with portal_sem:
                per_portal = 12 if not use_all else 8
                return await asyncio.to_thread(
                    _ddgs_portal_search_sync, pk, roles, company, location,
                    experience_level, job_type, remote_only, hours_old, per_portal,
                )

        for pk in active_portals:
            tasks.append(_run_portal(pk))

        batches = await asyncio.gather(*tasks, return_exceptions=True)

    valid = [b for b in batches if isinstance(b, list) and b]
    combined, seen, used = [], set(), set()
    for grp in zip_longest(*valid):
        for job in grp:
            if not job or not job.get("url"):
                continue
            nu = _normalize_url(job["url"])
            if nu in seen:
                continue
            seen.add(nu)
            used.add(job["source_platform"])
            combined.append(job)
    return combined, sorted(used)