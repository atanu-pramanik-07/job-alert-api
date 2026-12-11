import asyncio
import re
from typing import Optional
from urllib.parse import quote, urlparse

from ddgs import DDGS


def _li_people_search(keywords: str) -> str:
    return f"https://www.linkedin.com/search/results/people/?keywords={quote(keywords.strip())}"


def _li_posts_search(keywords: str) -> str:
    return f"https://www.linkedin.com/search/results/content/?keywords={quote(keywords.strip())}&sortBy=%22date_posted%22"


def build_quick_referral_links(
    company: str,
    role: str = "",
    location: str = "",
    college: Optional[str] = None,
) -> list[dict]:
    """
    Generates guaranteed-working LinkedIn people & referral-post search links
    (opens directly in the user's logged-in LinkedIn session).
    """
    comp = (company or "").strip()
    if not comp or comp.lower() in {"unknown", "any company"}:
        return []

    role_clean = (role or "").strip()
    loc_clean = (location or "").split(",")[0].strip()
    if loc_clean.lower() in {"unspecified", "remote", "worldwide"}:
        loc_clean = ""

    links: list[dict] = []

    if college and college.strip():
        col = college.strip()
        links.append({
            "label": f"Alumni ({col})",
            "category": "alumni",
            "url": _li_people_search(f"{comp} {col}"),
        })

    links.append({
        "label": "Referral Posts",
        "category": "referral_post",
        "url": _li_posts_search(f"{comp} {role_clean} hiring referral".strip()),
    })
    links.append({
        "label": "Employees",
        "category": "employee",
        "url": _li_people_search(f"{comp} {role_clean} {loc_clean}".strip()),
    })
    links.append({
        "label": "HR & Tech Recruiters",
        "category": "recruiter",
        "url": _li_people_search(f"{comp} technical recruiter OR talent acquisition OR HR {loc_clean}".strip()),
    })
    links.append({
        "label": "Tech Leaders",
        "category": "tech_leader",
        "url": _li_people_search(f"{comp} engineering manager OR tech lead OR staff engineer {loc_clean}".strip()),
    })

    return links


def _clean_profile_title(raw_title: str) -> tuple[str, str]:
    """Splits a typical LinkedIn SERP title like 'Jane Doe - Senior SWE at Stripe | LinkedIn'."""
    cleaned = re.sub(r"\s*[\|\-–—]\s*LinkedIn.*$", "", raw_title or "", flags=re.I).strip()
    parts = re.split(r"\s+[-–—]\s+", cleaned, maxsplit=1)
    name = parts[0].strip() if parts else cleaned
    headline = parts[1].strip() if len(parts) > 1 else ""
    return name[:100] or "LinkedIn Member", headline[:180]


def _is_valid_linkedin_profile(url: str) -> bool:
    parsed = urlparse(url)
    host = (parsed.hostname or "").lower()
    if not (host == "linkedin.com" or host.endswith(".linkedin.com")):
        return False
    return "/in/" in parsed.path.lower()


def _is_valid_linkedin_post(url: str) -> bool:
    parsed = urlparse(url)
    host = (parsed.hostname or "").lower()
    if not (host == "linkedin.com" or host.endswith(".linkedin.com")):
        return False
    path = parsed.path.lower()
    return "/posts/" in path or "/feed/update/" in path


def _normalize_li_url(url: str) -> str:
    parsed = urlparse(url.strip())
    return f"https://www.linkedin.com{parsed.path.rstrip('/')}"


def _ddgs_profiles_sync(query: str, category: str, max_results: int = 8) -> list[dict]:
    found: list[dict] = []
    seen: set[str] = set()
    try:
        with DDGS() as ddgs:
            hits = list(ddgs.text(query, max_results=max_results))
        for hit in hits:
            href = (hit.get("href") or "").strip()
            if not href or not _is_valid_linkedin_profile(href):
                continue
            norm = _normalize_li_url(href)
            if norm.lower() in seen:
                continue
            seen.add(norm.lower())
            name, headline = _clean_profile_title(hit.get("title") or "")
            found.append({
                "name": name,
                "headline": headline or (hit.get("body") or "")[:160],
                "profile_url": norm,
                "category": category,
                "snippet": (hit.get("body") or "")[:240],
            })
    except Exception:
        return []
    return found


def _ddgs_referral_posts_sync(company: str, role: str, max_results: int = 8) -> list[dict]:
    role_clause = f' "{role}"' if role else ""
    query = (
        f'(site:linkedin.com/posts OR site:linkedin.com/feed/update) '
        f'"{company}"{role_clause} ("referral" OR "referring" OR "hiring" OR "dm me" OR "send resume")'
    )
    posts: list[dict] = []
    seen: set[str] = set()
    try:
        with DDGS() as ddgs:
            hits = list(ddgs.text(query, max_results=max_results))
        for hit in hits:
            href = (hit.get("href") or "").strip()
            if not href or not _is_valid_linkedin_post(href):
                continue
            norm = _normalize_li_url(href)
            if norm.lower() in seen:
                continue
            seen.add(norm.lower())
            title = re.sub(r"\s*[\|\-–—]\s*LinkedIn.*$", "", hit.get("title") or "", flags=re.I).strip()
            posts.append({
                "title": title[:160] or f"{company} Referral / Hiring Post",
                "post_url": norm,
                "snippet": (hit.get("body") or "")[:280],
            })
    except Exception:
        return []
    return posts


async def discover_company_network(
    company: str,
    role: str = "",
    location: str = "India",
    college: Optional[str] = None,
    max_per_category: int = 6,
) -> dict:
    """
    Concurrently discovers:
      1. College Alumni working at the company (if college is supplied)
      2. Employees in the target role (for referrals)
      3. HR, Talent Acquisition & Tech Recruiters (for cold outreach)
      4. Tech Leaders & Hiring Managers (for cold emails)
      5. Live LinkedIn Referral / Hiring Posts
    """
    comp = company.strip()
    role_clean = (role or "").strip()
    loc_clean = (location or "").split(",")[0].strip()
    loc_clause = f' "{loc_clean}"' if loc_clean and loc_clean.lower() not in {"remote", "worldwide", "unspecified"} else ""
    role_clause = f' "{role_clean}"' if role_clean else ""

    q_emp = f'site:linkedin.com/in "{comp}"{role_clause}{loc_clause}'
    q_rec = f'site:linkedin.com/in "{comp}" ("technical recruiter" OR "talent acquisition" OR "recruiter" OR "HR"){loc_clause}'
    q_lead = f'site:linkedin.com/in "{comp}" ("engineering manager" OR "tech lead" OR "staff engineer" OR "head of engineering" OR "VP engineering" OR "CTO"){loc_clause}'

    tasks = {
        "employees": asyncio.to_thread(_ddgs_profiles_sync, q_emp, "employee", max_per_category + 2),
        "recruiters": asyncio.to_thread(_ddgs_profiles_sync, q_rec, "recruiter", max_per_category + 2),
        "tech_leaders": asyncio.to_thread(_ddgs_profiles_sync, q_lead, "tech_leader", max_per_category + 2),
        "referral_posts": asyncio.to_thread(_ddgs_referral_posts_sync, comp, role_clean, max_per_category + 2),
    }

    if college and college.strip():
        q_alumni = f'site:linkedin.com/in "{comp}" "{college.strip()}"'
        tasks["alumni"] = asyncio.to_thread(_ddgs_profiles_sync, q_alumni, "alumni", max_per_category + 2)

    keys = list(tasks.keys())
    raw_results = await asyncio.gather(*tasks.values(), return_exceptions=True)
    data = {k: (r if isinstance(r, list) else []) for k, r in zip(keys, raw_results)}
    data.setdefault("alumni", [])

    # Deduplicate profiles across categories (priority: alumni -> recruiters -> tech_leaders -> employees)
    seen_urls: set[str] = set()
    for bucket in ["alumni", "recruiters", "tech_leaders", "employees"]:
        deduped = []
        for prof in data[bucket]:
            u = prof["profile_url"].lower()
            if u in seen_urls:
                continue
            seen_urls.add(u)
            deduped.append(prof)
            if len(deduped) >= max_per_category:
                break
        data[bucket] = deduped

    data["referral_posts"] = data["referral_posts"][:max_per_category]
    data["quick_links"] = build_quick_referral_links(comp, role_clean, location, college)
    return data