"""Bounded live discovery using Mataba's existing public biography crawler."""
import concurrent.futures as cf
import threading
import time
from legal_domains import normalise_legal_domain
from lawyers_data import JURISDICTIONS, PROFILE_SOURCES, MAX_LAWYERS_PER_JURISDICTION
import lawyers_service as crawler

DOMAIN_TERMS = {
    'employment': ('employment law','labour law','labor law','workplace law','labour relations','labour and employment','employment and labour','employment & labour','wrongful dismissal','droit du travail','droit de l’emploi'),
    'residential_tenant': ('residential tenancy','residential tenancies','residential landlord','residential lease','landlord and tenant','landlord & tenant','landlord-tenant','landlord tenant board','tenant law','tribunal administratif du logement','bail résidentiel','droit locatif','locateur et locataire'),
}
CACHE_TTL = 300
DEADLINE = 3.5
_cache = {}
_lock = threading.Lock()

def matches_domain(text, domain):
    normalized = crawler._normalise(text)
    return any(crawler._normalise(term) in normalized for term in DOMAIN_TERMS[domain])

def _profile(candidate, source, province, domain):
    html = crawler._fetch_html(candidate['profile_url'])
    if not html:
        return None, False
    soup = crawler.BeautifulSoup(html, 'html.parser')
    content = crawler._main_content(soup)
    text = content.get_text(' ', strip=True)
    if not matches_domain(text, domain):
        return None, True
    # Existing parser reuses the cached HTML and checks name, role and jurisdiction.
    return crawler._profile_from_candidate(candidate, source, province), True

def discover(province, legal_domain):
    province = province if province in JURISDICTIONS else 'ON'
    domain = normalise_legal_domain(legal_domain)
    key = (province, domain)
    with _lock:
        cached = _cache.get(key)
        if cached and time.monotonic() - cached[0] < (CACHE_TTL if cached[1]['status'] in ('ok','empty') else 30):
            return cached[1]
    end = time.monotonic() + DEADLINE
    sources = [(sid, PROFILE_SOURCES[sid]) for sid in JURISDICTIONS[province]['source_ids'] if sid in PROFILE_SOURCES and province in PROFILE_SOURCES[sid]['jurisdictions']]
    pool = cf.ThreadPoolExecutor(max_workers=10)
    profiles, seen, checked = [], set(), []
    incomplete = False
    successful = 0
    try:
        indexes = {pool.submit(crawler._fetch_html, s['listing_url']):(sid,s) for sid,s in sources}
        done, pending = cf.wait(indexes, timeout=min(1.5, max(0,end-time.monotonic())))
        incomplete = bool(pending)
        jobs = {}
        for f in done:
            sid,s = indexes[f]
            try:
                html = f.result()
                candidates = crawler._extract_candidates(html,s['listing_url'],s) if html else []
            except Exception:
                candidates = []
            checked.append({'source_id':sid,'url':s['listing_url'],'candidates':len(candidates)})
            if not candidates:
                incomplete = True
            for c in candidates:
                jobs[pool.submit(_profile,c,s,province,domain)] = sid
        for f in pending:
            f.cancel()
        done, pending = cf.wait(jobs,timeout=max(0,end-time.monotonic()))
        incomplete |= bool(pending)
        for f in done:
            try:
                p, ok = f.result()
                successful += int(ok)
                incomplete |= not ok
                if p and p['profile_url'] not in seen:
                    seen.add(p['profile_url']); profiles.append(p)
            except Exception:
                incomplete = True
        for f in pending:
            f.cancel()
    finally:
        pool.shutdown(wait=False,cancel_futures=True)
    profiles.sort(key=lambda p:p['name'].casefold())
    status = 'unavailable' if not successful else ('partial' if incomplete else ('ok' if profiles else 'empty'))
    result = {'lawyers':profiles[:MAX_LAWYERS_PER_JURISDICTION], 'status':status,'legal_domain':domain,'sources_checked':checked,'checked_at':crawler._now_utc()}
    if status in ('ok','empty') or profiles:
        with _lock:
            _cache[key] = (time.monotonic(),result)
    return result
