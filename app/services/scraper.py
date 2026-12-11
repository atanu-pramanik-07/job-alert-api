import asyncio
import ipaddress
import re
from dataclasses import dataclass, field
from typing import Optional
from urllib.parse import urljoin, urlparse

import httpx
from bs4 import BeautifulSoup

from app.config import get_settings

USER_AGENT = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
    "AppleWebKit/537.36 (KHTML, like Gecko) "
    "Chrome/131.0.0.0 Safari/537.36"
)

MAX_REDIRECTS = 5
MAX_HTML_BYTES = 1_000_000  # 1 MB cap per scraped page

TRUSTED_DOMAINS = {
    "greenhouse.io",
    "lever.co",
    "ashbyhq.com",
    "myworkdayjobs.com",
    "smartrecruiters.com",
    "oraclecloud.com",
    "icims.com",
    "jobvite.com",
    "bamboohr.com",
    "workable.com",
    "recruitee.com",
    "breezy.hr",
    "rippling.com",
    "dover.com",
    "linkedin.com",
    "indeed.com",
    "naukri.com",
    "glassdoor.com",
    "glassdoor.co.in",
    "internshala.com",
    "foundit.in",
    "unstop.com",
    "acciojob.com",
    "wellfound.com",
    "ycombinator.com",
    "workatastartup.com",
    "cutshort.io",
    "instahyre.com",
    "remotive.com",
    "arbeitnow.com",
    "hackerearth.com",
    "ziprecruiter.com",
    "careers.google.com",
    "google.com",
    "amazon.jobs",
    "careers.microsoft.com",
    "metacareers.com",
    "jobs.apple.com",
}

BLOCKED_SHORTENER_OR_SCAM_DOMAINS = {
    "bit.ly",
    "tinyurl.com",
    "t.co",
    "rb.gy",
    "shorturl.at",
    "cutt.ly",
    "is.gd",
    "wa.me",
    "chat.whatsapp.com",
    "t.me",
    "telegram.me",
    "telegram.dog",
    "forms.gle",
}

EXPIRED_PATTERNS = [
    r"no longer accepting applications",
    r"this job (has )?expired",
    r"position (has been )?(filled|closed)",
    r"hiring (is )?closed",
    r"job (not found|is no longer available|has closed|expired)",
    r"application(s)? (are |have )?closed",
    r"this (internship|opportunity|opening) (is no longer|has closed|has expired)",
    r"we couldn'?t find that job",
]

SCAM_PATTERNS = [
    r"registration fee",
    r"security deposit",
    r"processing fee",
    r"training fee",
    r"pay (to|for) apply",
    r"send money",
    r"upi\s*(id|payment)",
    r"whatsapp\s*(only|us at|\+?\d)",
    r"telegram\s*(only|channel|interview|@\w+)",
    r"earn\s*(rs\.?|₹|\$)?\s*\d+[k,]?\s*(daily|per day|weekly)\s*from home",
    r"guaranteed\s*(job|placement|selection)",
    r"no interview required",
    r"pay\s*after\s*placement\s*deposit",
]


class SSRFBlockedError(ValueError):
    """Raised only when a URL uses an invalid scheme or targets a private/local IP."""


@dataclass
class ScrapedPage:
    requested_url: str
    final_url: str
    domain: str
    http_status: Optional[int]
    is_https: bool
    is_trusted_domain: bool
    is_blocked_domain: bool
    is_dead: bool
    is_expired: bool
    bot_protected: bool
    ssrf_blocked: bool = False
    title: str = ""
    text: str = ""
    flags: list[str] = field(default_factory=list)
    error: Optional[str] = None


def extract_root_domain(url: str) -> str:
    host = (urlparse(url).hostname or "").lower()
    if host.startswith("www."):
        host = host[4:]
    return host


def is_domain_in_set(host: str, domain_set: set[str]) -> bool:
    return bool(host) and any(host == d or host.endswith(f".{d}") for d in domain_set)


async def assert_safe_public_url(url: str) -> None:
    """Async SSRF guard: resolves DNS off the event loop and blocks private/local IPs."""
    parsed = urlparse(url)
    if parsed.scheme not in {"http", "https"} or not parsed.hostname:
        raise SSRFBlockedError("URL must start with http:// or https:// and include a valid hostname.")

    loop = asyncio.get_running_loop()
    try:
        infos = await loop.getaddrinfo(parsed.hostname, None)
    except OSError as exc:
        raise ConnectionError(f"Could not resolve hostname: {parsed.hostname}") from exc

    for info in infos:
        ip_obj = ipaddress.ip_address(info[4][0])
        if (
            ip_obj.is_private
            or ip_obj.is_loopback
            or ip_obj.is_link_local
            or ip_obj.is_reserved
            or ip_obj.is_multicast
        ):
            raise SSRFBlockedError("Access to private or local network addresses is blocked.")


def clean_html_to_text(html: str, max_chars: int = 12000) -> tuple[str, str]:
    soup = BeautifulSoup(html, "lxml")
    title = soup.title.get_text(" ", strip=True) if soup.title else ""

    for tag in soup(["script", "style", "noscript", "svg", "iframe", "footer", "nav"]):
        tag.decompose()

    text = soup.get_text(separator="\n", strip=True)
    text = re.sub(r"\n{2,}", "\n", text)
    text = re.sub(r"[ \t]{2,}", " ", text)
    return title[:300], text[:max_chars]


async def fetch_and_analyze_url(url: str, client: Optional[httpx.AsyncClient] = None) -> ScrapedPage:
    settings = get_settings()
    flags: list[str] = []
    initial_domain = extract_root_domain(url)
    any_blocked_domain = is_domain_in_set(initial_domain, BLOCKED_SHORTENER_OR_SCAM_DOMAINS)
    if any_blocked_domain:
        flags.append(f"BLOCKED_SHORTENER_OR_CHAT_DOMAIN: {initial_domain}")

    try:
        await assert_safe_public_url(url)
    except SSRFBlockedError as exc:
        return ScrapedPage(
            requested_url=url,
            final_url=url,
            domain=initial_domain,
            http_status=None,
            is_https=url.startswith("https://"),
            is_trusted_domain=False,
            is_blocked_domain=True,
            is_dead=True,
            is_expired=False,
            bot_protected=False,
            ssrf_blocked=True,
            flags=flags + [f"UNSAFE_OR_INVALID_URL: {exc}"],
            error=str(exc),
        )
    except ConnectionError as exc:
        return ScrapedPage(
            requested_url=url,
            final_url=url,
            domain=initial_domain,
            http_status=None,
            is_https=url.startswith("https://"),
            is_trusted_domain=is_domain_in_set(initial_domain, TRUSTED_DOMAINS),
            is_blocked_domain=any_blocked_domain,
            is_dead=True,
            is_expired=False,
            bot_protected=False,
            ssrf_blocked=False,
            flags=flags + [f"DNS_RESOLUTION_FAILED: {exc}"],
            error=str(exc),
        )

    owns_client = client is None
    if owns_client:
        client = httpx.AsyncClient(
            follow_redirects=False,
            timeout=settings.HTTP_TIMEOUT_SECONDS,
            headers={"User-Agent": USER_AGENT, "Accept-Language": "en-US,en;q=0.9"},
        )

    current_url = url
    try:
        status: Optional[int] = None
        content_type = ""
        html_body = ""

        for _ in range(MAX_REDIRECTS + 1):
            async with client.stream("GET", current_url, follow_redirects=False) as resp:
                status = resp.status_code
                if status in {301, 302, 303, 307, 308} and resp.headers.get("location"):
                    next_url = urljoin(current_url, resp.headers["location"])
                    await assert_safe_public_url(next_url)
                    next_domain = extract_root_domain(next_url)
                    if is_domain_in_set(next_domain, BLOCKED_SHORTENER_OR_SCAM_DOMAINS):
                        any_blocked_domain = True
                        flags.append(f"REDIRECTED_TO_BLOCKED_DOMAIN: {next_domain}")
                    current_url = next_url
                    continue

                content_type = resp.headers.get("content-type", "").lower()
                if status == 200 and "html" in content_type:
                    chunks: list[bytes] = []
                    total = 0
                    async for chunk in resp.aiter_bytes(chunk_size=16384):
                        chunks.append(chunk)
                        total += len(chunk)
                        if total >= MAX_HTML_BYTES:
                            break
                    html_body = b"".join(chunks).decode(resp.encoding or "utf-8", errors="ignore")
                break
        else:
            flags.append("TOO_MANY_REDIRECTS")
            return ScrapedPage(
                requested_url=url,
                final_url=current_url,
                domain=extract_root_domain(current_url),
                http_status=status,
                is_https=current_url.startswith("https://"),
                is_trusted_domain=False,
                is_blocked_domain=any_blocked_domain,
                is_dead=True,
                is_expired=False,
                bot_protected=False,
                flags=flags,
                error="Exceeded maximum redirect hops.",
            )

        final_domain = extract_root_domain(current_url)
        is_https = current_url.startswith("https://")
        trusted = is_domain_in_set(final_domain, TRUSTED_DOMAINS)
        if is_domain_in_set(final_domain, BLOCKED_SHORTENER_OR_SCAM_DOMAINS):
            any_blocked_domain = True

        if not is_https:
            flags.append("NO_HTTPS_ENCRYPTION")

        is_dead = status is None or status in {404, 410, 451} or (500 <= status < 600)
        bot_protected = status in {401, 403, 429, 999}

        if is_dead:
            flags.append(f"HTTP_DEAD_STATUS: {status}")
        if bot_protected:
            flags.append(f"HTTP_BOT_PROTECTION: {status}")

        title, text = "", ""
        is_expired = False

        if status == 200 and html_body:
            title, text = clean_html_to_text(html_body)
            lower_text = f"{title}\n{text}".lower()

            for pattern in EXPIRED_PATTERNS:
                if re.search(pattern, lower_text):
                    is_expired = True
                    flags.append(f"EXPIRED_SIGNAL: {pattern}")
                    break

            for pattern in SCAM_PATTERNS:
                if re.search(pattern, lower_text):
                    flags.append(f"SCAM_KEYWORD_DETECTED: {pattern}")

            if re.search(r"[a-z0-9._%+-]+@(gmail|yahoo|hotmail|outlook)\.com", lower_text):
                flags.append("PERSONAL_EMAIL_RECRUITER_DETECTED")

        return ScrapedPage(
            requested_url=url,
            final_url=current_url,
            domain=final_domain,
            http_status=status,
            is_https=is_https,
            is_trusted_domain=trusted,
            is_blocked_domain=any_blocked_domain,
            is_dead=is_dead,
            is_expired=is_expired,
            bot_protected=bot_protected,
            title=title,
            text=text,
            flags=flags,
        )
    except SSRFBlockedError as exc:
        return ScrapedPage(
            requested_url=url,
            final_url=current_url,
            domain=extract_root_domain(current_url),
            http_status=None,
            is_https=current_url.startswith("https://"),
            is_trusted_domain=False,
            is_blocked_domain=True,
            is_dead=True,
            is_expired=False,
            bot_protected=False,
            ssrf_blocked=True,
            flags=flags + [f"UNSAFE_REDIRECT_TARGET: {exc}"],
            error=str(exc),
        )
    except Exception as exc:
        domain = extract_root_domain(current_url)
        return ScrapedPage(
            requested_url=url,
            final_url=current_url,
            domain=domain,
            http_status=None,
            is_https=current_url.startswith("https://"),
            is_trusted_domain=is_domain_in_set(domain, TRUSTED_DOMAINS),
            is_blocked_domain=any_blocked_domain,
            is_dead=True,
            is_expired=False,
            bot_protected=False,
            flags=flags + [f"NETWORK_ERROR: {type(exc).__name__}"],
            error=str(exc),
        )
    finally:
        if owns_client:
            await client.aclose()