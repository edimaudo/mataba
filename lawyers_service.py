"""Discover lawyers from public, firm-wide team pages for Mataba's directory.

This service is deliberately separate from regulator verification. It respects
robots.txt, uses bounded HTTPS requests, and only returns individual lawyer
profiles whose public biography indicates a connection to the selected jurisdiction.
"""
from __future__ import annotations

import concurrent.futures
import logging
import re
import threading
import time
import unicodedata
import urllib.error
import urllib.parse
import urllib.robotparser
import urllib.request
from datetime import datetime, timezone
from typing import Any

from bs4 import BeautifulSoup

from lawyers_data import (
    JURISDICTION_TERMS,
    JURISDICTIONS,
    MAX_LAWYERS_PER_JURISDICTION,
    PROFILE_SOURCES,
    SOURCE_CACHE_SECONDS,
)

logger = logging.getLogger(__name__)
USER_AGENT = "Mataba-Lawyer-Directory/1.0 (+public firm biography discovery)"
FETCH_TIMEOUT_SECONDS = 7
MAX_RESPONSE_BYTES = 3_000_000
MAX_PROFILE_FETCHES_PER_SOURCE = 60
MAX_WORKERS = 5
PAGE_CACHE_SECONDS = 900
ROBOTS_CACHE_SECONDS = 86400

_CACHE: dict[str, tuple[float, dict[str, Any]]] = {}
_PAGE_CACHE: dict[str, tuple[float, str]] = {}
_ROBOTS_CACHE: dict[str, tuple[float, urllib.robotparser.RobotFileParser | None, bool]] = {}
_CACHE_LOCK = threading.RLock()

# Descriptive labels are intentionally broad. They are inferred from visible words
# in a firm's public biography, not represented as certifications or regulator data.
PRACTICE_AREA_TERMS: dict[str, tuple[str, ...]] = {
    "Administrative & public law": ("administrative law", "public law", "judicial review", "public and regulatory"),
    "Bankruptcy & insolvency": ("bankruptcy", "insolvency", "restructuring", "receivership"),
    "Business & corporate": ("corporate law", "corporate and commercial", "corporate-commercial", "commercial transactions", "business law", "mergers and acquisitions", "m&a", "corporate"),
    "Civil & commercial litigation": ("civil litigation", "commercial litigation", "litigation and dispute resolution", "dispute resolution", "civil disputes"),
    "Class actions": ("class action", "class actions"),
    "Construction": ("construction law", "construction litigation", "construction and infrastructure"),
    "Condominium": ("condominium", "condo law"),
    "Criminal law": ("criminal law", "criminal defence", "criminal defense"),
    "Education": ("education law", "school board", "education matters"),
    "Employment & labour": ("employment law", "labour law", "labor law", "workplace law", "labour relations", "labour and employment", "labor and employment", "droit du travail"),
    "Environmental": ("environmental law", "environmental assessment", "environmental regulation"),
    "Family": ("family law", "family lawyer", "divorce", "child custody", "matrimonial law", "collaborative family"),
    "Franchise": ("franchise law", "franchising"),
    "Health law": ("health law", "healthcare law", "health care law", "medical regulation"),
    "Human rights": ("human rights", "discrimination law", "charter litigation"),
    "Immigration": ("immigration law", "business immigration", "refugee law", "citizenship law"),
    "Indigenous law": ("indigenous law", "first nations", "aboriginal law", "indigenous rights"),
    "Insurance": ("insurance law", "insurance coverage", "insurance defence", "insurance defense"),
    "Intellectual property": ("intellectual property", "trademark law", "patent law", "copyright law", "industrial design"),
    "Landlord & tenant": ("landlord and tenant", "landlord-tenant", "residential tenancy", "tenant law", "landlord tenant board"),
    "Mediation & arbitration": ("mediation", "arbitration", "alternative dispute resolution", "adr"),
    "Municipal & land use": ("municipal law", "land use planning", "planning law", "development approvals", "municipal government"),
    "Personal injury": ("personal injury", "medical malpractice", "product liability", "motor vehicle accident"),
    "Privacy & data protection": ("privacy law", "data protection", "cybersecurity", "information technology law"),
    "Real estate": ("real estate law", "real property", "residential real estate", "commercial real estate", "commercial leasing", "property development", "real estate transactions"),
    "Securities & capital markets": ("securities law", "capital markets", "securities regulation"),
    "Tax": ("tax law", "tax litigation", "tax planning", "tax-driven transactions"),
    "Wills, trusts & estates": ("wills and estates", "wills, estates", "estate planning", "trusts and estates", "estate litigation", "elder law", "succession law"),
}


def _normalise(value: str) -> str:
    value = unicodedata.normalize("NFKD", value or "")
    value = "".join(ch for ch in value if not unicodedata.combining(ch))
    return re.sub(r"\s+", " ", value).strip().lower()


def _now_utc() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def _origin(url: str) -> str:
    parsed = urllib.parse.urlparse(url)
    return f"{parsed.scheme}://{parsed.netloc}"


def _robots_allowed(url: str) -> bool:
    origin = _origin(url)
    now = time.monotonic()
    with _CACHE_LOCK:
        cached = _ROBOTS_CACHE.get(origin)
        if cached and now - cached[0] < ROBOTS_CACHE_SECONDS:
            return bool(cached[2] and cached[1] and cached[1].can_fetch(USER_AGENT, url))

    parser = urllib.robotparser.RobotFileParser()
    parser.set_url(urllib.parse.urljoin(origin, "/robots.txt"))
    policy_available = False
    try:
        request = urllib.request.Request(parser.url, headers={"User-Agent": USER_AGENT, "Accept": "text/plain,*/*;q=0.5"})
        with urllib.request.urlopen(request, timeout=FETCH_TIMEOUT_SECONDS) as response:
            if response.status == 200:
                parser.parse(response.read(500_000).decode("utf-8", errors="replace").splitlines())
                policy_available = True
            else:
                policy_available = False
    except urllib.error.HTTPError as exc:
        if exc.code == 404:
            parser.parse([])
            policy_available = True
    except Exception as exc:
        logger.debug("Could not read robots.txt for %s: %s", origin, exc)

    with _CACHE_LOCK:
        _ROBOTS_CACHE[origin] = (now, parser, policy_available)
    return bool(policy_available and parser.can_fetch(USER_AGENT, url))


def _fetch_html(url: str) -> str | None:
    parsed = urllib.parse.urlparse(url)
    if parsed.scheme != "https" or not parsed.netloc or not _robots_allowed(url):
        return None

    now = time.monotonic()
    with _CACHE_LOCK:
        cached = _PAGE_CACHE.get(url)
        if cached and now - cached[0] < PAGE_CACHE_SECONDS:
            return cached[1]

    try:
        request = urllib.request.Request(url, headers={
            "User-Agent": USER_AGENT,
            "Accept": "text/html,application/xhtml+xml;q=0.9,*/*;q=0.5",
        })
        with urllib.request.urlopen(request, timeout=FETCH_TIMEOUT_SECONDS) as response:
            final_url = urllib.parse.urlparse(response.geturl())
            if final_url.scheme != "https" or final_url.netloc.lower() != parsed.netloc.lower():
                return None
            content_type = (response.headers.get("Content-Type") or "").lower()
            if response.status != 200 or (content_type and "html" not in content_type):
                return None
            raw = response.read(MAX_RESPONSE_BYTES + 1)
            if len(raw) > MAX_RESPONSE_BYTES:
                return None
            content = raw.decode(response.headers.get_content_charset() or "utf-8", errors="replace")
        with _CACHE_LOCK:
            _PAGE_CACHE[url] = (time.monotonic(), content)
        return content
    except Exception as exc:
        logger.debug("Could not fetch directory source %s: %s", url, exc)
        return None


def _profile_path_matches(path: str, source: dict[str, Any], listing_url: str) -> bool:
    path = urllib.parse.urlparse(path).path.rstrip("/") + "/"
    listing_path = urllib.parse.urlparse(listing_url).path.rstrip("/") + "/"
    if path == listing_path:
        return False
    prefixes = source.get("profile_prefixes", ())
    matching = [prefix for prefix in prefixes if path.startswith(prefix)]
    if not matching:
        return False
    prefix = max(matching, key=len)
    remainder = path[len(prefix):].strip("/")
    segments = [part for part in remainder.split("/") if part]
    ignored = {"page", "search", "category", "tag", "author", "feed", "contact", "our-team", "our-people", "people", "team"}
    return bool(segments and len(segments) <= 3 and not any(part.lower() in ignored or part.isdigit() for part in segments))


def _extract_candidates(html: str, listing_url: str, source: dict[str, Any]) -> list[dict[str, str]]:
    soup = BeautifulSoup(html, "html.parser")
    listing = urllib.parse.urlparse(listing_url)
    found: dict[str, dict[str, str]] = {}
    for anchor in soup.select("a[href]"):
        href = urllib.parse.urljoin(listing_url, anchor.get("href", "").strip())
        parsed = urllib.parse.urlparse(href)
        if parsed.scheme != "https" or parsed.netloc.lower() != listing.netloc.lower():
            continue
        if not _profile_path_matches(parsed.path, source, listing_url):
            continue
        canonical = urllib.parse.urlunparse((parsed.scheme, parsed.netloc, parsed.path.rstrip("/"), "", "", ""))
        found.setdefault(canonical, {"profile_url": canonical, "link_text": anchor.get_text(" ", strip=True)})
        if len(found) >= int(source.get("max_candidates", 60)):
            break
    return list(found.values())


def _main_content(soup: BeautifulSoup) -> BeautifulSoup:
    content = None
    for selector in ("main", "article", '[role="main"]', ".entry-content", ".profile-content", ".lawyer-profile"):
        content = soup.select_one(selector)
        if content:
            break
    root = BeautifulSoup(str(content if content else soup), "html.parser")
    for selector in ("script", "style", "noscript", "nav", "footer", "header", "aside", "form", ".breadcrumb"):
        for node in root.select(selector):
            node.decompose()
    return root


def _valid_name(name: str) -> bool:
    cleaned = re.sub(r"\s+", " ", name or "").strip(" |–—:-")
    if len(cleaned) < 4 or len(cleaned) > 100 or len(cleaned.split()) < 2:
        return False
    rejected = {"our people", "our team", "meet our team", "lawyers", "team", "people", "view profile", "learn more"}
    return _normalise(cleaned) not in rejected and not any(token in _normalise(cleaned) for token in ("privacy policy", "terms of use", "contact us"))


def _candidate_name(content: BeautifulSoup, soup: BeautifulSoup, link_text: str) -> str:
    for selector in ("h1", "h2"):
        for node in content.select(selector):
            candidate = node.get_text(" ", strip=True)
            if _valid_name(candidate):
                return candidate
    for selector in ('meta[property="og:title"]', 'meta[name="author"]'):
        node = soup.select_one(selector)
        candidate = (node.get("content", "") if node else "").strip()
        candidate = re.split(r"\s+[|–—]\s+", candidate, maxsplit=1)[0]
        if _valid_name(candidate):
            return candidate
    candidate = re.sub(r"\b(view profile|view more|learn more)\b", "", link_text, flags=re.I).strip()
    return candidate if _valid_name(candidate) else ""


def _has_lawyer_role(text: str) -> bool:
    normalized = _normalise(text)
    if any(word in normalized for word in ("paralegal", "articling student", "law student", "legal assistant", "notary")):
        # Some mixed team biographies mention non-lawyer roles; allow them only when
        # a clear lawyer title is also in the profile's main text.
        if not any(word in normalized for word in ("lawyer", "barrister", "solicitor", "attorney", "called to the bar")):
            return False
    return any(word in normalized for word in ("lawyer", "barrister", "solicitor", "attorney", "called to the bar", "partner", "associate counsel"))


def _extract_practice_areas(text: str) -> list[str]:
    normalized = _normalise(text)
    matches = [label for label, cues in PRACTICE_AREA_TERMS.items() if any(_normalise(cue) in normalized for cue in cues)]
    return matches


def _region_present(text: str, province: str) -> bool:
    normalized = _normalise(text)
    return any(re.search(r"(?<![\w])" + re.escape(_normalise(term)) + r"(?![\w])", normalized) for term in JURISDICTION_TERMS.get(province, ()))


def _extract_city(text: str, province: str) -> str:
    terms = JURISDICTION_TERMS.get(province, ())
    province_words = {
        "alberta", "british columbia", "manitoba", "new brunswick", "newfoundland and labrador",
        "newfoundland", "labrador", "nova scotia", "ontario", "prince edward island",
        "quebec", "québec", "saskatchewan", "northwest territories", "nwt", "nunavut", "yukon",
    }
    for term in terms:
        if term in province_words:
            continue
        if re.search(r"(?<![\w])" + re.escape(_normalise(term)) + r"(?![\w])", _normalise(text)):
            if term in {"st. john's", "st john's"}:
                return "St. John's"
            return term.title()
    return ""


def _profile_from_candidate(candidate: dict[str, str], source: dict[str, Any], province: str) -> dict[str, Any] | None:
    html = _fetch_html(candidate["profile_url"])
    if not html:
        return None
    soup = BeautifulSoup(html, "html.parser")
    content = _main_content(soup)
    profile_text = content.get_text(" ", strip=True)
    if not profile_text or not _has_lawyer_role(profile_text) or not _region_present(profile_text, province):
        return None

    name = _candidate_name(content, soup, candidate.get("link_text", ""))
    if not _valid_name(name):
        return None

    practice_areas = _extract_practice_areas(profile_text)
    return {
        "name": name,
        "firm": source["firm_en"],
        "city": _extract_city(profile_text, province),
        "profile_url": candidate["profile_url"],
        "practice_areas": practice_areas,
        "profile_source_name": source["name_en"],
        "profile_source_url": source["listing_url"],
        "status": "unverified",
    }


def get_live_profiles(province: str, max_results: int = MAX_LAWYERS_PER_JURISDICTION) -> dict[str, Any]:
    """Return locally relevant public lawyer bios and extracted practice-area labels."""
    code = (province or "ON").upper()
    if code not in JURISDICTIONS:
        code = "ON"
    limit = max(1, min(int(max_results), MAX_LAWYERS_PER_JURISDICTION))
    cache_key = f"{code}:{limit}"
    now = time.monotonic()
    with _CACHE_LOCK:
        cached = _CACHE.get(cache_key)
        if cached and now - cached[0] < SOURCE_CACHE_SECONDS:
            return cached[1]

    lawyers: list[dict[str, Any]] = []
    seen_names: set[str] = set()
    sources_checked: list[dict[str, str]] = []

    for source_id in JURISDICTIONS[code].get("source_ids", ()):
        source = PROFILE_SOURCES.get(source_id)
        if not source or code not in source.get("jurisdictions", ()):
            continue
        index_html = _fetch_html(source["listing_url"])
        candidates = _extract_candidates(index_html, source["listing_url"], source) if index_html else []
        matched: list[dict[str, Any]] = []
        if candidates:
            batch_size = MAX_WORKERS * 2
            for start in range(0, min(len(candidates), MAX_PROFILE_FETCHES_PER_SOURCE), batch_size):
                batch = candidates[start:start + batch_size]
                with concurrent.futures.ThreadPoolExecutor(max_workers=MAX_WORKERS) as executor:
                    futures = [executor.submit(_profile_from_candidate, candidate, source, code) for candidate in batch]
                    for future in concurrent.futures.as_completed(futures):
                        try:
                            profile = future.result()
                        except Exception as exc:
                            logger.debug("Could not parse a lawyer profile from %s: %s", source_id, exc)
                            profile = None
                        if profile:
                            key = _normalise(profile["name"])
                            if key not in seen_names:
                                seen_names.add(key)
                                matched.append(profile)
                if len(matched) >= limit - len(lawyers):
                    break

        lawyers.extend(matched)
        sources_checked.append({
            "source_id": source_id,
            "name": source["name_en"],
            "url": source["listing_url"],
            "result": "profiles_found" if matched else ("no_matching_profiles" if candidates else "unavailable_or_no_profile_links"),
        })
        if len(lawyers) >= limit:
            break

    result = {
        "lawyers": lawyers[:limit],
        "checked_at": _now_utc(),
        "sources_checked": sources_checked,
        "source_refresh_seconds": SOURCE_CACHE_SECONDS,
    }
    with _CACHE_LOCK:
        _CACHE[cache_key] = (time.monotonic(), result)
    return result


def _reset_caches_for_tests() -> None:
    """Clear in-memory page and profile caches between unit tests."""
    with _CACHE_LOCK:
        _CACHE.clear()
        _PAGE_CACHE.clear()
        _ROBOTS_CACHE.clear()
