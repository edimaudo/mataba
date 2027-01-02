"""Live lawyer discovery. No seeded profiles; request deadlines cancel outstanding I/O."""
from __future__ import annotations

import asyncio
import hashlib
import logging
import re
import time
import unicodedata
from datetime import datetime, timezone
from urllib.parse import urlsplit, urljoin, urlunsplit, parse_qs, urlencode
from urllib.robotparser import RobotFileParser

import httpx
from lxml import html

from lawyers_data import JURISDICTIONS, JURISDICTION_TERMS, PROFILE_SOURCES
from legal_domains import normalise_legal_domain

log = logging.getLogger(__name__)
USER_AGENT = "Mataba-Lawyer-Directory/2.0"
MAX_BYTES = 2_000_000
DOMAIN_TERMS = {
    "employment": (
        "employment law", "employment lawyer", "employment lawyers", "labour law", "labor law",
        "workplace law", "labour relations", "labour and employment",
        "labour & employment", "employment and labour", "employment & labour",
        "wrongful dismissal", "employment contracts", "employment litigation",
        "droit du travail", "droit de l'emploi", "relations du travail",
    ),
    "residential_tenant": (
        "residential tenancy", "residential tenancies", "residential landlord",
        "residential lease", "residential rental", "landlord and tenant board",
        "landlord & tenant board", "landlord tenant board", "landlord-tenant board", "residential tenancies act",
        "residential tenancy branch", "residential tenancy dispute",
        "tribunal administratif du logement", "regie du logement",
        "bail residentiel", "baux residentiels", "droit du logement", "droit locatif residentiel",
    ),
}
ROLE = re.compile(r"\b(lawyer|barrister|solicitor|attorney|partner|associate|counsel|avocat|avocate|associe|associee|appele au barreau|called to the bar)\b")
NON_LAWYER = re.compile(r"\b(paralegal|articling student|student-at-law|law student|legal assistant|legal clerk|stagiaire|technicien juridique|notary|notaire)\b")
REJECT_NAMES = {"our team", "our people", "meet our team", "contact us", "view profile", "view bio", "view biography", "learn more", "our lawyers", "legal services", "practice areas", "read more", "not found", "page not found", "access denied", "verify you are human"}

def normalise(value):
    value = unicodedata.normalize("NFKD", str(value or "")).casefold()
    value = "".join(c for c in value if not unicodedata.combining(c))
    return " ".join(value.replace("’", "'").split())

def contains(text, phrase):
    return re.search(r"(?<!\w)" + re.escape(normalise(phrase)) + r"(?!\w)", normalise(text)) is not None

def domain_matches(text, domain):
    return any(contains(text, term) for term in DOMAIN_TERMS.get(domain, ()))

def valid_region(text, province):
    return any(contains(text, term) for term in JURISDICTION_TERMS[province])

def clean_text(node):
    return " ".join(" ".join(node.itertext()).split())

def main_content(raw):
    root = html.fromstring(raw)
    for node in root.xpath("//script|//style|//noscript|//nav|//footer|//aside|//form|//*[@role='navigation']"):
        if node.getparent() is not None:
            node.drop_tree()
    mains = root.xpath("//main|//*[@role='main']")
    return root, mains[0] if mains else root

def host(url):
    return (urlsplit(url).hostname or "").lower().removeprefix("www.")

def safe_url(url, listing):
    try:
        p = urlsplit(url)
        return p.scheme == "https" and bool(p.hostname) and p.username is None and p.password is None and p.port in (None, 443) and host(url) == host(listing)
    except ValueError:
        return False

def name_like(value):
    value = value.strip()
    n = normalise(value)
    return (2 <= len(value.split()) <= 7 and 4 <= len(value) <= 90 and n not in REJECT_NAMES
            and not re.search(r"[0-9@/<>]", value)
            and not any(word in n.split() for word in ("lawyers", "services", "contact", "team", "practice", "privacy", "employment", "tenancy", "website", "people", "firm", "profile", "legal", "search", "view", "bio", "biography", "image")))

def slug_matches_name(url, name):
    # Root-level profile links are otherwise indistinguishable from blog pages.
    slug = normalise(urlsplit(url).path.rstrip("/").split("/")[-1]).replace("-", " ")
    terms = re.findall(r"[^\W\d_]+", normalise(name))
    return bool(len(terms) >= 2 and contains(slug, terms[0]) and contains(slug, terms[-1]))

def listing_evidence(a, label, url, source, root, province, domain):
    """Accept a published individual lawyer listing only with explicit evidence.

    An explicitly named source section is scoped to its own heading; a broad
    firm-level practice advertisement cannot establish an individual's practice.
    """
    if not name_like(label):
        return None
    local = source.get("local") and source["jurisdictions"] == (province,)
    heading = source.get("section_heading")
    if heading and local and domain_matches(heading, domain) and slug_matches_name(url, label):
        preceding = a.xpath("preceding::*[self::h2 or self::h1][1]")
        if preceding and normalise(clean_text(preceding[0])) == normalise(heading):
            return {"name": label, "firm": source["firm"], "city": "",
                    "profile_url": url, "legal_domain": domain, "status": "unverified",
                    "evidence_url": source["listing_url"]}
    # A self-contained profile card can supply all needed evidence without a
    # second network fetch. Never use an entire team list as one person's card.
    for card in list(a.iterancestors())[:4]:
        if card is root:
            break
        if card.tag not in ("div", "article", "li", "section"):
            continue
        card_text = clean_text(card)
        if len(card_text) > 650:
            break
        others = {urljoin(source["listing_url"], x.get("href"))
                  for x in card.xpath(".//a[@href]") if name_like(clean_text(x))}
        if any(u.split("#")[0].rstrip("/") != url.rstrip("/") for u in others):
            break
        n = normalise(card_text)
        if (domain_matches(card_text, domain) and ROLE.search(n) and not NON_LAWYER.search(n)
                and (valid_region(card_text, province) or local)
                and not any(valid_region(card_text, other) for other in JURISDICTIONS if other != province)):
            return {"name": label, "firm": source["firm"], "city": "",
                    "profile_url": url, "legal_domain": domain, "status": "unverified",
                    "evidence_url": source["listing_url"]}
    return None

def extract_candidates(raw, source, province, domain):
    _, root = main_content(raw)
    listing = source["listing_url"]
    result = {}
    for a in root.xpath(".//a[@href]"):
        url = urljoin(listing, a.get("href"))
        if not safe_url(url, listing):
            continue
        p = urlsplit(url)
        path = p.path.rstrip("/") + "/"
        query_key = source.get("query_key")
        query = parse_qs(p.query)
        qualified_query = bool(query_key and query.get(query_key) and len(query[query_key]) == 1)
        label = clean_text(a)
        if qualified_query:
            url = urlunsplit((p.scheme, p.netloc, p.path, urlencode({query_key: query[query_key][0]}), ""))
        else:
            if path.casefold() == urlsplit(listing).path.rstrip("/").casefold() + "/":
                continue
            prefixes = [x for x in source["profile_prefixes"] if path.casefold().startswith(x.casefold())]
            if not prefixes:
                continue
            prefix = max(prefixes, key=len)
            slug = path[len(prefix):].strip("/")
            if not slug or "/" in slug or "." in slug or slug.casefold() in {"page", "contact", "search", "team", "lawyers", "our-people"}:
                continue
            url = urlunsplit((p.scheme, p.netloc, p.path, "", ""))
            if prefix == "/" and not (name_like(label) and slug_matches_name(url, label)):
                continue
        context = clean_text(a.getparent()) if a.getparent() is not None else label
        direct = listing_evidence(a, label, url, source, root, province, domain)
        priority = int(valid_region(context[:400], province)) + int(len(source["domains"]) == 1)
        existing = result.get(url)
        if not existing or direct or (name_like(label) and not name_like(existing[1]) and not existing[2]):
            result[url] = (priority, label, direct)
    return sorted(((url, label, priority, direct) for url, (priority, label, direct) in result.items()), key=lambda x: -x[2])

def parse_profile(raw, url, label, source, province, domain):
    document, content = main_content(raw)
    # Remove cross-links to other bios and unrelated site news from the evidence.
    for node in content.xpath(".//*[contains(@class,'related-post') or contains(@class,'related-people') or contains(@class,'breadcrumb')]"):
        if node.getparent() is not None:
            node.drop_tree()
    text = clean_text(content)
    if not domain_matches(text, domain):
        return None
    headings = document.xpath("//h1")
    headline = clean_text(headings[0]) if headings else ""
    title = re.split(r"\s+[|–—-]\s+", headline, 1)[0]
    if not name_like(title):
        # Do not turn arbitrary service pages into a person's profile.
        return None
    if name_like(label) and not (normalise(label) in normalise(title) or normalise(title) in normalise(label)):
        return None
    intro = normalise(text[:650])
    first_nonlawyer = NON_LAWYER.search(intro)
    first_role = ROLE.search(intro)
    if first_nonlawyer and (not first_role or first_nonlawyer.start() < first_role.start()):
        return None
    if not ROLE.search(normalise(text)):
        return None
    # Require some explicit evidence, except for a configured single-province firm.
    if not valid_region(text, province) and not (source.get("local") and source["jurisdictions"] == (province,)):
        return None
    # Display city only when a clear city is present near the bio's contact/role information.
    region_names = {normalise(j["name_en"]) for j in JURISDICTIONS.values()} | {normalise(j["name_fr"]) for j in JURISDICTIONS.values()}
    city = next((t.title() for t in JURISDICTION_TERMS[province] if normalise(t) not in region_names and t not in ("nwt","newfoundland","labrador") and contains(text[:1000], t)), "")
    return {"name": title, "firm": source["firm"], "city": city, "profile_url": url,
            "legal_domain": domain, "status": "unverified"}

class Fetcher:
    def __init__(self, client):
        self.client = client
        self.robots = {}
        self.locks = {}
        self.limits = {}
        self.global_limit = asyncio.Semaphore(10)

    async def request(self, url, origin, limit=MAX_BYTES):
        async with self.global_limit, self.limits.setdefault(host(origin), asyncio.Semaphore(2)):
            for _ in range(3):
                if not safe_url(url, origin):
                    return None, 0
                try:
                    async with self.client.stream("GET", url, follow_redirects=False) as response:
                        status = response.status_code
                        if status in (301,302,303,307,308):
                            if not response.headers.get("location"):
                                return None, status
                            url = urljoin(url, response.headers["location"])
                            continue
                        if status != 200:
                            return None, status
                        body = bytearray()
                        async for chunk in response.aiter_bytes():
                            body.extend(chunk)
                            if len(body) > limit:
                                return None, status
                        return bytes(body), status
                except (httpx.HTTPError, ValueError):
                    return None, 0
            return None, 0

    async def fetch(self, url, origin):
        key = host(origin)
        async with self.locks.setdefault(key, asyncio.Lock()):
            if key not in self.robots:
                robots_url = urljoin(origin, "/robots.txt")
                raw, status = await self.request(robots_url, origin, 500_000)
                if status == 404:
                    parser = RobotFileParser(robots_url)
                    parser.parse([])
                    self.robots[key] = parser
                elif raw is not None:
                    parser = RobotFileParser(robots_url)
                    parser.parse(raw.decode("utf-8", "replace").splitlines())
                    self.robots[key] = parser
                else:
                    self.robots[key] = False
            parser = self.robots[key]
        if not parser or not parser.can_fetch(USER_AGENT, url):
            return None
        raw, _ = await self.request(url, origin)
        return raw

def candidate_id(source_id, url):
    # Opaque per-source progress marker; never interpret client input as a URL.
    return hashlib.sha256(f"{source_id}\0{url}".encode()).hexdigest()[:32]


async def get_live_profiles(province, legal_domain, *, budget=3.0, skip_ids=()):
    """Retrieve as many substantiated matches as fit within the time budget."""
    province = province if province in JURISDICTIONS else "ON"
    domain = normalise_legal_domain(legal_domain)
    sources = [(sid, cfg) for sid, cfg in PROFILE_SOURCES.items()
               if province in cfg["jurisdictions"] and domain in cfg["domains"]]
    states = {sid: {"source_id": sid, "url": cfg["listing_url"], "result": "pending", "checked": 0, "matches": 0} for sid, cfg in sources}
    profiles = {}
    completed = set()
    skip_ids = set(skip_ids)
    failures = set()
    async with httpx.AsyncClient(timeout=httpx.Timeout(3.0, connect=1.5), headers={"User-Agent": USER_AGENT, "Accept": "text/html, application/xhtml+xml, text/plain"}) as client:
        fetcher = Fetcher(client)
        async def scan(sid, cfg):
            state = states[sid]
            raw = await fetcher.fetch(cfg["listing_url"], cfg["listing_url"])
            if raw is None:
                state["result"] = "unavailable"
                return
            try:
                candidates = extract_candidates(raw, cfg, province, domain)
            except (ValueError, TypeError, html.etree.ParserError):
                state["result"] = "unavailable"
                return
            if not candidates:
                state["result"] = "unavailable"  # JS-only or changed listing markup is not a genuine empty search.
                return
            state["result"] = "scanning"
            state["candidates"] = len(candidates)
            pending = []
            for url, label, priority, direct in candidates:
                marker = candidate_id(sid, url)
                if marker in skip_ids:
                    state["checked"] += 1
                    continue
                if direct:
                    completed.add(marker)
                    state["checked"] += 1
                    state["matches"] += 1
                    profiles[(normalise(direct["name"]),normalise(direct["firm"]))] = direct
                else:
                    pending.append((url, label, priority))
            queue = iter(pending)
            async def worker():
                for url, label, _ in queue:
                    try:
                        raw = await fetcher.fetch(url, cfg["listing_url"])
                        if raw is None:
                            failures.add(sid)
                            continue
                        profile = parse_profile(raw, url, label, cfg, province, domain)
                        completed.add(candidate_id(sid, url))
                        state["checked"] += 1
                        if profile:
                            state["matches"] += 1
                            unique = (normalise(profile["name"]), normalise(profile["firm"]))
                            profiles[unique] = profile
                    except (ValueError, TypeError, html.etree.ParserError):
                        failures.add(sid)
            await asyncio.gather(*(worker() for _ in range(min(3, len(pending)))))
            state["result"] = "partial" if sid in failures else "complete"
        try:
            async with asyncio.timeout(budget):
                await asyncio.gather(*(scan(sid, cfg) for sid, cfg in sources))
        except TimeoutError:
            pass
    partial = any(s["result"] != "complete" for s in states.values())
    checked = sum(s["checked"] for s in states.values())
    lawyers = sorted(profiles.values(), key=lambda p: normalise(p["name"]))
    status = ("partial" if partial else "ok") if lawyers else ("empty" if checked and not partial else "partial" if checked else "unavailable")
    return {"lawyers": lawyers, "status": status, "legal_domain": domain,
            "province_code": province, "sources_checked": list(states.values()),
            "checked_ids": sorted(completed), "has_more": partial,
            "checked_at": datetime.now(timezone.utc).isoformat(timespec="seconds")}
