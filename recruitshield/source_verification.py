"""Independent public-source checks for employer, recruiter and vacancy claims.

Links supplied in the submitted message are never opened. A verified employer
does not verify the recruiter or the vacancy. Missing or inconclusive public
details stay Unverified.
"""

from __future__ import annotations

import ipaddress
import os
import re
import socket
from html import unescape
from pathlib import Path
from urllib.parse import parse_qs, quote_plus, unquote, urlparse
from xml.etree import ElementTree

import requests

from .privacy import FREE_WEBMAIL_DOMAINS, LOOKALIKE_DOMAIN_RE

SEARCH_TIMEOUT = 6
PAGE_TIMEOUT = 6
MAX_PAGE_BYTES = 180_000
USER_AGENT = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
    "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/122.0.0.0 Safari/537.36"
)
WIKI_USER_AGENT = "HirjoOfferChecker/1.0 (independent public verification; https://mdharis.pythonanywhere.com)"
HEADERS = {
    "User-Agent": USER_AGENT,
    "Accept": "text/html,application/json;q=0.9,*/*;q=0.8",
    "Accept-Language": "en-US,en;q=0.9",
}
WIKI_HEADERS = {
    "User-Agent": WIKI_USER_AGENT,
    "Accept": "application/json",
}
SEARCH_STOPWORDS = frozenset({
    "official", "company", "website", "careers", "career", "contact",
    "recruiter", "the", "and", "for", "jobs", "job",
})
ORG_HINT_RE = re.compile(
    r"\b(?:company|corporation|limited|ltd|inc|plc|organisation|organization|"
    r"firm|multinational|business|enterprise|conglomerate|technology)\b",
    re.I,
)
NON_OFFICIAL_HOSTS = (
    "wikipedia.org", "wikidata.org", "duckduckgo.com", "bing.com",
    "tavily.com", "linkedin.com", "facebook.com", "crunchbase.com",
    "officialpedia.com", "naukri.com", "shine.com", "indeed.com",
    "glassdoor.com", "foundit.in",
)

GENERIC_EMPLOYERS = frozenset({
    "hr", "human resources", "recruitment", "recruitment team",
    "recruitment department", "talent acquisition", "talent acquisition team",
    "onboarding department", "hr onboarding department",
    "employee verification department", "technical recruitment team",
    "recruitment coordinator", "hiring team", "the company", "our company",
    "candidate", "applicant",
})
GENERIC_ROLES = frozenset({
    "position", "job", "role", "interview", "offer", "candidate",
})

EMPLOYER_PATTERNS = (
    re.compile(
        r"\b(?:at|from|with)\s+([A-Z][A-Za-z0-9&'\-]+(?:[ \t]+[A-Z][A-Za-z0-9&'\-]+){0,4})"
    ),
    re.compile(
        r"\b(?:company|employer|organisation|organization)\s*[:\-]\s*([^\n,]{3,60})",
        re.IGNORECASE,
    ),
    re.compile(
        r"(?:Regards|Thanks|Thank you),?\s*\n(?:[^\n]{0,60}\n)?([A-Z][A-Za-z0-9&'\-]+(?:[ \t]+[A-Z][A-Za-z0-9&'\-]+){0,4})\s*$",
        re.IGNORECASE | re.MULTILINE,
    ),
)
ROLE_PATTERNS = (
    re.compile(r"\bPosition:\s*([^\n]{3,60})", re.IGNORECASE),
    re.compile(r"\b(?:position|role|post) of\s+([A-Za-z][A-Za-z0-9 /\-]{2,60})", re.IGNORECASE),
    re.compile(r"\bfor the ([A-Za-z][A-Za-z0-9 /\-]{2,50}) position\b", re.IGNORECASE),
    re.compile(
        r"\b((?:Junior|Senior|Lead|Principal)\s+[A-Z][A-Za-z]+(?:\s+[A-Z][A-Za-z]+){0,3})\b"
    ),
    re.compile(
        r"\b([A-Z][A-Za-z]+(?:\s+[A-Z][A-Za-z]+){0,3})\s+(?:position|role|opening)\b"
    ),
)
EMAIL_RE = re.compile(r"(?<![\w.+-])([\w.+-]+@([\w.-]+\.[A-Za-z]{2,}))(?![\w.-])")
RESULT_LINK_RE = re.compile(
    r'class="result__a"[^>]*href="([^"]+)"[^>]*>(.*?)</a>',
    re.IGNORECASE | re.DOTALL,
)
TAG_RE = re.compile(r"<[^>]+>")


def _clean(value: str) -> str:
    return re.sub(r"\s+", " ", value or "").strip(" .,;:|-")


def _norm(value: str) -> str:
    return re.sub(r"[^a-z0-9]+", " ", (value or "").lower()).strip()


def extract_claims(text: str) -> dict:
    employer = ""
    for pattern in EMPLOYER_PATTERNS:
        match = pattern.search(text or "")
        if not match:
            continue
        candidate = _clean(match.group(1).split(".")[0])
        if (
            _norm(candidate)
            and _norm(candidate) not in GENERIC_EMPLOYERS
            and len(candidate) >= 3
        ):
            employer = candidate
            break
    role = ""
    for pattern in ROLE_PATTERNS:
        match = pattern.search(text or "")
        if not match:
            continue
        candidate = _clean(match.group(1))
        if _norm(candidate) and _norm(candidate) not in GENERIC_ROLES and len(candidate) >= 4:
            role = candidate
            break
    emails = []
    domains = []
    for match in EMAIL_RE.finditer(text or ""):
        emails.append(match.group(1).lower())
        domains.append(match.group(2).lower().lstrip("www."))
    return {
        "employer": employer,
        "role": role,
        "emails": emails,
        "email_domains": domains,
    }


def _host_allowed(host: str) -> bool:
    host = (host or "").lower().rstrip(".")
    if not host or host in {"localhost", "127.0.0.1"}:
        return False
    try:
        infos = socket.getaddrinfo(host, 443, type=socket.SOCK_STREAM)
    except OSError:
        return False
    for info in infos:
        address = info[4][0]
        try:
            ip = ipaddress.ip_address(address)
        except ValueError:
            return False
        if not ip.is_global:
            return False
    return True


def _unwrap_ddg(url: str) -> str:
    parsed = urlparse(url)
    if "duckduckgo.com" in (parsed.hostname or "") and parsed.path.startswith("/l/"):
        target = parse_qs(parsed.query).get("uddg", [""])[0]
        return unquote(target) or url
    return url


def _query_tokens(query: str) -> list[str]:
    return [
        token for token in _norm(query).split()
        if token not in SEARCH_STOPWORDS and len(token) > 2
    ]


def _relevant(query: str, item: dict) -> bool:
    tokens = _query_tokens(query)
    if not tokens:
        return False
    blob = _norm(" ".join([
        item.get("title") or "",
        item.get("snippet") or "",
        item.get("url") or "",
    ]))
    return any(token in blob for token in tokens)


def _load_local_env() -> None:
    path = Path(__file__).resolve().parents[1] / ".env"
    if not path.is_file():
        return
    try:
        lines = path.read_text(encoding="utf-8").splitlines()
    except OSError:
        return
    for raw in lines:
        line = raw.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", 1)
        key = key.strip()
        value = value.strip().strip('"').strip("'")
        if key and key not in os.environ:
            os.environ[key] = value


def _tavily_api_key() -> str:
    _load_local_env()
    return os.environ.get("TAVILY_API_KEY", "").strip()


def search_public(query: str) -> list[dict]:
    """Search public sources. Returns title/url/snippet dicts."""
    query = _clean(query)[:180]
    if not query:
        return []
    results = []
    results.extend(_search_tavily(query))
    results.extend(_search_wikidata(query))
    results.extend(_search_wikipedia(query))
    results.extend(_search_duckduckgo_api(query))
    results.extend(_search_bing_rss(query))
    results.extend(_search_duckduckgo(query))
    seen = set()
    unique = []
    for item in results:
        if item.get("source") in {"bing", "duckduckgo", "tavily"} and not _relevant(query, item):
            continue
        key = (item.get("url") or item.get("title") or "").lower()
        if not key or key in seen:
            continue
        seen.add(key)
        unique.append(item)
    return unique[:12]


def _search_tavily(query: str) -> list[dict]:
    api_key = _tavily_api_key()
    if not api_key:
        return []
    try:
        response = requests.post(
            "https://api.tavily.com/search",
            headers={
                "Authorization": f"Bearer {api_key}",
                "Content-Type": "application/json",
            },
            json={
                "query": query,
                "search_depth": "basic",
                "max_results": 8,
                "include_answer": False,
                "include_raw_content": False,
            },
            timeout=SEARCH_TIMEOUT + 4,
        )
        response.raise_for_status()
        payload = response.json()
    except (requests.RequestException, ValueError):
        return []
    found = []
    for item in payload.get("results") or []:
        found.append({
            "title": item.get("title") or "",
            "url": item.get("url") or "",
            "snippet": item.get("content") or "",
            "source": "tavily",
        })
    return found


def _search_wikidata(query: str) -> list[dict]:
    subject = " ".join(_query_tokens(query)[:6]) or query
    try:
        response = requests.get(
            "https://www.wikidata.org/w/api.php",
            params={
                "action": "wbsearchentities",
                "search": subject,
                "language": "en",
                "format": "json",
                "limit": 5,
            },
            headers=WIKI_HEADERS,
            timeout=SEARCH_TIMEOUT,
        )
        response.raise_for_status()
        payload = response.json()
    except (requests.RequestException, ValueError):
        return []
    found = []
    for item in payload.get("search", []):
        entity_id = item.get("id") or ""
        label = item.get("label") or ""
        description = item.get("description") or ""
        official = ""
        if entity_id and _label_matches_employer(subject, label):
            official = _wikidata_official_website(entity_id)
        found.append({
            "title": label,
            "url": official or ("https://www.wikidata.org/wiki/" + entity_id),
            "snippet": description,
            "source": "wikidata",
            "official_website": official,
        })
    return found


def _wikidata_official_website(entity_id: str) -> str:
    try:
        response = requests.get(
            "https://www.wikidata.org/w/api.php",
            params={
                "action": "wbgetentities",
                "ids": entity_id,
                "props": "claims",
                "format": "json",
            },
            headers=WIKI_HEADERS,
            timeout=SEARCH_TIMEOUT,
        )
        response.raise_for_status()
        claims = response.json().get("entities", {}).get(entity_id, {}).get("claims", {})
    except (requests.RequestException, ValueError, AttributeError):
        return ""
    for statement in claims.get("P856", []):
        value = (
            statement.get("mainsnak", {})
            .get("datavalue", {})
            .get("value")
        )
        if isinstance(value, str) and value.startswith(("http://", "https://")):
            return value
    return ""


def _search_wikipedia(query: str) -> list[dict]:
    subject = " ".join(_query_tokens(query)[:6]) or query
    try:
        response = requests.get(
            "https://en.wikipedia.org/w/api.php",
            params={
                "action": "query",
                "list": "search",
                "srsearch": subject,
                "srlimit": 5,
                "format": "json",
            },
            headers=WIKI_HEADERS,
            timeout=SEARCH_TIMEOUT,
        )
        response.raise_for_status()
        payload = response.json()
    except (requests.RequestException, ValueError):
        return []
    found = []
    for item in payload.get("query", {}).get("search", []):
        title = item.get("title") or ""
        found.append({
            "title": title,
            "url": "https://en.wikipedia.org/wiki/" + quote_plus(title.replace(" ", "_")),
            "snippet": TAG_RE.sub("", unescape(item.get("snippet") or "")),
            "source": "wikipedia",
        })
    return found


def _search_duckduckgo_api(query: str) -> list[dict]:
    subject = " ".join(_query_tokens(query)[:6]) or query
    try:
        response = requests.get(
            "https://api.duckduckgo.com/",
            params={
                "q": subject,
                "format": "json",
                "no_html": 1,
                "skip_disambig": 1,
            },
            headers=WIKI_HEADERS,
            timeout=SEARCH_TIMEOUT,
        )
        response.raise_for_status()
        payload = response.json()
    except (requests.RequestException, ValueError):
        return []
    heading = payload.get("Heading") or ""
    abstract = payload.get("AbstractText") or payload.get("Abstract") or ""
    url = payload.get("AbstractURL") or ""
    if not heading:
        return []
    return [{
        "title": heading,
        "url": url,
        "snippet": abstract,
        "source": "duckduckgo_api",
    }]


def _search_bing_rss(query: str) -> list[dict]:
    try:
        response = requests.get(
            "https://www.bing.com/search",
            params={"q": query, "format": "rss"},
            headers={**HEADERS, "Accept": "application/rss+xml,application/xml,text/xml;q=0.9,*/*;q=0.8"},
            timeout=SEARCH_TIMEOUT,
        )
        response.raise_for_status()
        root = ElementTree.fromstring(response.text)
    except (requests.RequestException, ElementTree.ParseError):
        return []
    found = []
    for item in root.findall("./channel/item"):
        found.append({
            "title": item.findtext("title") or "",
            "url": item.findtext("link") or "",
            "snippet": TAG_RE.sub("", unescape(item.findtext("description") or "")),
            "source": "bing",
        })
    return found


def _search_duckduckgo(query: str) -> list[dict]:
    try:
        response = requests.post(
            "https://html.duckduckgo.com/html/",
            data={"q": query, "kl": "wt-wt"},
            headers={**HEADERS, "Referer": "https://html.duckduckgo.com/"},
            timeout=SEARCH_TIMEOUT,
        )
        response.raise_for_status()
        html = response.text
    except requests.RequestException:
        return []
    found = []
    for href, title in RESULT_LINK_RE.findall(html):
        url = _unwrap_ddg(unescape(href))
        found.append({
            "title": TAG_RE.sub("", unescape(title)).strip(),
            "url": url,
            "snippet": "",
            "source": "duckduckgo",
        })
    return found


def fetch_public_page(url: str) -> str:
    parsed = urlparse(url)
    if parsed.scheme not in {"http", "https"}:
        return ""
    host = (parsed.hostname or "").lower()
    if not _host_allowed(host):
        return ""
    try:
        response = requests.get(
            url,
            headers=HEADERS,
            timeout=PAGE_TIMEOUT,
            allow_redirects=True,
            stream=True,
        )
        response.raise_for_status()
        final_host = (urlparse(response.url).hostname or "").lower()
        if not _host_allowed(final_host):
            return ""
        content = b""
        for chunk in response.iter_content(8192):
            content += chunk
            if len(content) >= MAX_PAGE_BYTES:
                break
        return content.decode(response.encoding or "utf-8", errors="ignore")
    except requests.RequestException:
        return ""


def _name_in_text(name: str, text: str) -> bool:
    needle = _norm(name)
    haystack = _norm(text)
    return bool(needle) and needle in haystack


def _host_is_non_official(host: str) -> bool:
    return any(host == suffix or host.endswith("." + suffix) for suffix in NON_OFFICIAL_HOSTS)


def _hosts_related(left: str, right: str) -> bool:
    left = (left or "").lower().lstrip("www.")
    right = (right or "").lower().lstrip("www.")
    return bool(left and right) and (
        left == right or left.endswith("." + right) or right.endswith("." + left)
    )


def _matching_official_hosts(employer: str, results: list[dict]) -> list[str]:
    slug = re.sub(r"[^a-z0-9]", "", employer.lower())
    tokens = [token for token in _norm(employer).split() if len(token) > 2]
    hosts = []
    for item in results:
        official = item.get("official_website") or item.get("url") or ""
        host = (urlparse(official).hostname or "").lower().lstrip("www.")
        if not host or _host_is_non_official(host):
            continue
        if LOOKALIKE_DOMAIN_RE.search(host):
            continue
        host_slug = re.sub(r"[^a-z0-9]", "", host)
        title_hit = _name_in_text(employer, item.get("title") or "")
        host_hit = bool(slug) and slug[:8] in host_slug
        token_hit = any(token in host_slug for token in tokens)
        if title_hit and (host_hit or token_hit):
            if not any(_hosts_related(host, existing) for existing in hosts):
                hosts.append(host)
    return hosts


def _official_host(employer: str, results: list[dict]) -> str:
    hosts = _matching_official_hosts(employer, results)
    if len(hosts) == 1:
        return hosts[0]
    return ""


LEGAL_SUFFIXES = (
    " limited", " ltd", " inc", " plc", " corporation", " corp",
    " llc", " pvt", " private", " company", " co",
)


def _label_matches_employer(employer: str, label: str) -> bool:
    target = _norm(employer)
    title = _norm(label)
    if not target or not title:
        return False
    if title == target:
        return True
    return any(title == target + suffix or title.startswith(target + suffix + " ") for suffix in LEGAL_SUFFIXES)


def _wikipedia_summary(title: str) -> str:
    try:
        response = requests.get(
            "https://en.wikipedia.org/api/rest_v1/page/summary/" + quote_plus(title.replace(" ", "_")),
            headers=WIKI_HEADERS,
            timeout=SEARCH_TIMEOUT,
        )
        response.raise_for_status()
        payload = response.json()
    except (requests.RequestException, ValueError):
        return ""
    return " ".join([
        payload.get("description") or "",
        payload.get("extract") or "",
    ])


def _wikipedia_match(employer: str, results: list[dict]) -> dict | None:
    for item in results:
        if item.get("source") not in {"wikipedia", "wikidata", "duckduckgo_api"}:
            continue
        if not _label_matches_employer(employer, item.get("title") or ""):
            continue
        snippet = item.get("snippet") or ""
        if item.get("source") == "wikipedia" and not ORG_HINT_RE.search(snippet):
            snippet = _wikipedia_summary(item.get("title") or "") or snippet
            item = dict(item)
            item["snippet"] = snippet
        if ORG_HINT_RE.search(snippet):
            return item
    return None


def _check(status: str, verified: bool, detail: str, evidence: str = "", official_host: str = "") -> dict:
    return {
        "status": status,
        "verified": verified,
        "detail": detail,
        "evidence": evidence,
        "official_host": official_host,
    }


def _independent_official_host(employer: str, search, fetch) -> str:
    results = search(f"{employer} official website")
    host = _official_host(employer, results)
    if not host:
        return ""
    page_text = fetch(f"https://{host}")
    if _name_in_text(employer, page_text):
        return host
    return ""


def verify_employer(claims: dict, search=search_public, fetch=fetch_public_page) -> dict:
    employer = claims.get("employer") or ""
    if not employer:
        return _check(
            "Unverified",
            False,
            "The message does not name an employer that can be checked independently.",
        )
    results = search(f"{employer} official company")
    wiki = _wikipedia_match(employer, results)
    hosts = _matching_official_hosts(employer, results)
    if len(hosts) > 1 and not wiki:
        return _check(
            "Unverified",
            False,
            "Public search found more than one possible official website for the named employer.",
        )
    host = _official_host(employer, results) or _independent_official_host(employer, search, fetch)
    page_text = fetch(f"https://{host}") if host else ""
    if host and _name_in_text(employer, page_text):
        return _check(
            "Verified",
            True,
            "A public official website matching the named employer was found independently.",
            host,
            host,
        )
    if wiki:
        source = wiki.get("source")
        detail = (
            "A public encyclopedia entry matching the named employer was found independently."
            if source == "wikipedia"
            else "A public knowledge source matching the named employer was found independently."
        )
        return _check(
            "Verified",
            True,
            detail,
            wiki.get("official_website") or wiki.get("url") or wiki.get("title") or "",
            host,
        )
    if results:
        return _check(
            "Unverified",
            False,
            "Public search results did not independently confirm the named employer.",
        )
    return _check(
        "Unverified",
        False,
        "No public details were available to confirm the named employer.",
    )


def verify_recruiter(claims: dict, employer_check: dict, search=search_public, fetch=fetch_public_page) -> dict:
    domains = claims.get("email_domains") or []
    official_host = (employer_check.get("official_host") or "") if employer_check.get("verified") else ""
    if not domains:
        return _check(
            "Unverified",
            False,
            "The message does not provide a recruiter contact that can be matched to an official source.",
        )
    if any(domain in FREE_WEBMAIL_DOMAINS for domain in domains):
        return _check(
            "Unverified",
            False,
            "The recruiter contact uses a free webmail domain, which does not establish hiring authority.",
        )
    if any(LOOKALIKE_DOMAIN_RE.search(domain) for domain in domains):
        return _check(
            "Unverified",
            False,
            "The recruiter contact uses a careers-style or lookalike domain that still needs independent checking.",
        )
    if not official_host:
        return _check(
            "Unverified",
            False,
            "The recruiter cannot be confirmed until the employer is independently established.",
        )
    matching = [domain for domain in domains if domain == official_host or domain.endswith("." + official_host)]
    if not matching:
        return _check(
            "Unverified",
            False,
            "The recruiter contact does not match the independently found employer domain.",
        )
    page = fetch(f"https://{official_host}")
    published = any(email in page.lower() for email in claims.get("emails") or [])
    if published:
        return _check(
            "Verified",
            True,
            "The recruiter contact appears on the independently found employer website.",
            official_host,
        )
    careers = search(f"site:{official_host} careers contact recruiter")
    for item in careers:
        host = (urlparse(item.get("url") or "").hostname or "").lower().lstrip("www.")
        if host == official_host or host.endswith("." + official_host):
            careers_page = fetch(item["url"])
            if any(email in careers_page.lower() for email in claims.get("emails") or []):
                return _check(
                    "Verified",
                    True,
                    "The recruiter contact appears on an independently found employer careers page.",
                    item["url"],
                )
    return _check(
        "Unverified",
        False,
        "The recruiter contact was not found on an official employer source.",
    )


def verify_vacancy(claims: dict, employer_check: dict, search=search_public, fetch=fetch_public_page) -> dict:
    role = claims.get("role") or ""
    employer = claims.get("employer") or ""
    if not role:
        return _check(
            "Unverified",
            False,
            "The message does not name a vacancy that can be checked independently.",
        )
    official_host = (employer_check.get("official_host") or "") if employer_check.get("verified") else ""
    query = f"{role} {employer} careers".strip()
    results = search(query)
    if official_host:
        for path in ("/careers", "/careers.html", "/jobs"):
            results.append({
                "title": f"{employer} careers",
                "url": f"https://{official_host}{path}",
                "snippet": "",
                "source": "official_careers",
            })
        root = official_host[4:] if official_host.startswith("www.") else official_host
        results.append({
            "title": f"{employer} careers",
            "url": f"https://career.{root}/",
            "snippet": "",
            "source": "official_careers",
        })
    for item in results:
        url = item.get("url") or ""
        host = (urlparse(url).hostname or "").lower().lstrip("www.")
        title_hit = _name_in_text(role, item.get("title") or "") or _name_in_text(role, item.get("snippet") or "")
        official_hit = bool(official_host) and (host == official_host or host.endswith("." + official_host))
        if official_hit and title_hit:
            page = fetch(url)
            if _name_in_text(role, page):
                return _check(
                    "Verified",
                    True,
                    "The named vacancy appears on an independently found official careers source.",
                    url,
                )
        if official_hit:
            page = fetch(url)
            if _name_in_text(role, page):
                return _check(
                    "Verified",
                    True,
                    "The named vacancy appears on an independently found official careers source.",
                    url,
                )
    if not employer:
        return _check(
            "Unverified",
            False,
            "The vacancy cannot be confirmed without an independently established employer.",
        )
    return _check(
        "Unverified",
        False,
        "No public official source confirmed this specific vacancy.",
    )


def verify_offer_sources(text: str, search=search_public, fetch=fetch_public_page) -> dict:
    claims = extract_claims(text)
    employer = verify_employer(claims, search=search, fetch=fetch)
    recruiter = verify_recruiter(claims, employer, search=search, fetch=fetch)
    vacancy = verify_vacancy(claims, employer, search=search, fetch=fetch)
    return {
        "claims": {
            "employer": claims.get("employer") or "",
            "role": claims.get("role") or "",
            "recruiter_contact_present": bool(claims.get("emails")),
        },
        "employer": employer,
        "recruiter": recruiter,
        "opportunity": vacancy,
        "links_in_message_opened": False,
        "official_source_used": any(
            item.get("verified") for item in (employer, recruiter, vacancy)
        ),
        "note": (
            "Links supplied in the message are never opened. "
            "Public search is used only for claimed employer, recruiter and vacancy details. "
            "If those details are not available, the check stays Unverified. "
            "Verifying one check does not verify the other two."
        ),
    }


def apply_source_verification(text: str, report: dict, search=search_public, fetch=fetch_public_page) -> dict:
    attached = dict(report)
    investigation = dict(attached.get("investigation") or {})
    checks = verify_offer_sources(text, search=search, fetch=fetch)
    questions = []
    mapping = (
        ("employer", "Is the employer authentic?", checks["employer"]),
        ("recruiter", "Is the recruiter authorized?", checks["recruiter"]),
        ("opportunity", "Is the specific vacancy, offer or request genuine?", checks["opportunity"]),
    )
    for key, question, result in mapping:
        questions.append({
            "id": key,
            "question": question,
            "verified": bool(result["verified"]),
            "status": result["status"],
            "detail": result["detail"],
            "evidence": result.get("evidence") or "",
        })
    investigation["three_questions"] = questions
    investigation["employer_verified"] = checks["employer"]["verified"]
    investigation["recruiter_verified"] = checks["recruiter"]["verified"]
    investigation["opportunity_verified"] = checks["opportunity"]["verified"]
    investigation["source_verification"] = {
        "links_in_message_opened": False,
        "official_source_used": checks["official_source_used"],
        "claims": checks["claims"],
        "note": checks["note"],
        "employer": checks["employer"],
        "recruiter": checks["recruiter"],
        "opportunity": checks["opportunity"],
    }
    unknowns = []
    if not checks["employer"]["verified"]:
        unknowns.append("The employer has not been independently verified.")
    if not checks["recruiter"]["verified"]:
        unknowns.append("The recruiter's authority to hire for that employer has not been confirmed.")
    if not checks["opportunity"]["verified"]:
        unknowns.append("The vacancy, interview, assessment and onboarding request have not been matched to an official source.")
    investigation["unknowns"] = unknowns
    attached["investigation"] = investigation
    verified_bits = [
        name for name, flag in (
            ("employer", checks["employer"]["verified"]),
            ("recruiter", checks["recruiter"]["verified"]),
            ("vacancy", checks["opportunity"]["verified"]),
        ) if flag
    ]
    if verified_bits:
        attached["limitation"] = (
            "Independent public checks confirmed: "
            + ", ".join(verified_bits)
            + ". Unconfirmed checks stay unverified. A score is not a fraud probability."
        )
    else:
        attached["limitation"] = (
            "No employer, vacancy or sender was verified. A score is not a fraud probability."
        )
    return attached
