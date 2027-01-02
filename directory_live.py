"""Fast read-through cache and separate slow refresh for Mataba's public profiles.

The shared Redis REST cache is optional; without it, each Vercel instance has a
temporary in-memory cache and the public API uses CDN caching. No profiles are
shipped with the application.
"""
from __future__ import annotations

import asyncio
import json
import logging
import os
import time
from copy import deepcopy

import httpx

from legal_domains import normalise_legal_domain
from lawyers_data import JURISDICTIONS
from lawyers_service import get_live_profiles, normalise

log = logging.getLogger(__name__)
PUBLIC_BUDGET = 3.35
CACHE_IO = 0.55
WARM_BUDGET = 24.0
LOCAL_TTL = 300
STALE_AFTER = 24 * 60 * 60
RETENTION = 7 * 24 * 60 * 60
_memory = {}


def cache_key(province, domain):
    return f"mataba:lawyers:v5:{province}:{domain}"


def shared_configured():
    return bool(os.getenv("UPSTASH_REDIS_REST_URL") and os.getenv("UPSTASH_REDIS_REST_TOKEN"))


async def redis_command(*args, timeout=CACHE_IO):
    if not shared_configured() or timeout <= 0:
        return None
    url = os.environ["UPSTASH_REDIS_REST_URL"].rstrip("/")
    if not url.startswith("https://"):
        return None
    try:
        async with asyncio.timeout(timeout):
            async with httpx.AsyncClient(timeout=timeout) as client:
                r = await client.post(url, json=list(args), headers={
                    "Authorization": "Bearer " + os.environ["UPSTASH_REDIS_REST_TOKEN"],
                    "Content-Type": "application/json",
                })
                r.raise_for_status()
                data = r.json()
                if data.get("error"):
                    raise ValueError("Cache command failed")
                return data.get("result")
    except (TimeoutError, httpx.HTTPError, ValueError, TypeError):
        log.warning("Shared directory cache unavailable")
        return None


def cacheable(result):
    # Never save a failed/no-data partial retrieval as a real empty directory.
    return bool(result.get("lawyers")) or result.get("status") == "empty"


def valid_snapshot(snapshot, province, domain):
    return (isinstance(snapshot, dict)
            and isinstance(snapshot.get("saved_at"), (float, int))
            and 0 <= time.time() - snapshot["saved_at"] <= RETENTION
            and isinstance(snapshot.get("data"), dict)
            and snapshot["data"].get("province_code") == province
            and snapshot["data"].get("legal_domain") == domain
            and cacheable(snapshot["data"]))


def decorated(snapshot, source):
    data = deepcopy(snapshot["data"])
    data["cache"] = source
    data["stale"] = time.time() - snapshot["saved_at"] >= STALE_AFTER
    return data


async def read_snapshot(province, domain, *, remote=True):
    key = cache_key(province, domain)
    state = _memory.get(key)
    if state and time.monotonic() < state[0] and valid_snapshot(state[1], province, domain):
        return state[1], "memory"
    if remote:
        raw = await redis_command("GET", key)
        if raw:
            try:
                snapshot = json.loads(raw)
                if valid_snapshot(snapshot, province, domain):
                    _memory[key] = (time.monotonic() + LOCAL_TTL, snapshot)
                    return snapshot, "shared"
            except (ValueError, TypeError):
                pass
    return None, None


async def write_snapshot(province, domain, data, *, timeout=CACHE_IO, warmed=False):
    if not cacheable(data):
        return False
    key = cache_key(province, domain)
    snapshot = {"saved_at": time.time(), "data": data}
    # A short lifetime for first-request partial results; the scheduled refresh
    # can replace them with a more comprehensive, durable snapshot.
    ttl = RETENTION if warmed else (LOCAL_TTL if data["status"] == "partial" else 3600)
    _memory[key] = (time.monotonic() + min(ttl, LOCAL_TTL), snapshot)
    if shared_configured():
        return await redis_command("SET", key, json.dumps(snapshot, ensure_ascii=False), "EX", ttl, timeout=timeout) == "OK"
    return False


async def discover(province, legal_domain):
    """Return cached data first; never wait on upstream discovery for 18 seconds."""
    province = province if province in JURISDICTIONS else "ON"
    domain = normalise_legal_domain(legal_domain)
    deadline = time.monotonic() + PUBLIC_BUDGET
    snapshot, source = await read_snapshot(province, domain)
    if snapshot:
        return decorated(snapshot, source)
    # Reserve time for formatting and an optional remote write.
    budget = max(0.05, deadline - time.monotonic() - 0.35)
    try:
        async with asyncio.timeout(budget + 0.10):
            data = await get_live_profiles(province, domain, budget=budget)
    except Exception as exc:
        log.warning("Directory live lookup failed: %s", type(exc).__name__)
        data = {"lawyers": [], "status": "unavailable", "province_code": province,
                "legal_domain": domain, "sources_checked": [], "checked_at": ""}
    # If a new crawl fails, preserve a previously fetched real result even
    # when the short in-process freshness window has expired.
    old = _memory.get(cache_key(province, domain))
    if old and valid_snapshot(old[1], province, domain) and old[1]["data"]["lawyers"]:
        prior = old[1]
        if not data["lawyers"] or (data["status"] == "partial" and len(data["lawyers"]) < len(prior["data"]["lawyers"])):
            return {**decorated(prior, "memory-fallback"), "stale": True}
    if cacheable(data):
        await write_snapshot(province, domain, data,
                             timeout=max(0, min(CACHE_IO, deadline - time.monotonic())))
    return {**data, "cache": "miss", "stale": False}


def merge_profiles(*groups):
    """Preserve displayed order and deduplicate a person at the same firm."""
    result = {}
    for group in groups:
        for profile in group:
            identity = (normalise(profile["name"]), normalise(profile["firm"]))
            result[identity] = profile
    return list(result.values())


async def discover_more(province, legal_domain, checked_ids=()):
    """Continue a bounded crawl without discarding already fetched profiles.

    Client progress markers are skip hints only. They cannot mark the
    shared cache complete or insert lawyer data into it.
    """
    province = province if province in JURISDICTIONS else "ON"
    domain = normalise_legal_domain(legal_domain)
    deadline = time.monotonic() + PUBLIC_BUDGET
    snapshot, source = await read_snapshot(province, domain)
    if not snapshot:
        old = _memory.get(cache_key(province, domain))
        if old and valid_snapshot(old[1], province, domain):
            snapshot, source = old[1], "memory-fallback"
    prior = snapshot["data"] if snapshot else {}
    trusted = set(prior.get("checked_ids", ()))
    hints = set(checked_ids)
    if snapshot and prior.get("status") in ("ok", "empty") and not decorated(snapshot, source)["stale"]:
        return {**decorated(snapshot, source), "has_more": False, "checked_ids": sorted(trusted | hints)}
    skip = trusted | hints
    budget = max(0.05, deadline - time.monotonic() - 0.35)
    try:
        async with asyncio.timeout(budget + 0.10):
            fresh = await get_live_profiles(province, domain, budget=budget, skip_ids=skip)
    except Exception as exc:
        log.warning("Directory continuation failed: %s", type(exc).__name__)
        fresh = {"lawyers": [], "status": "unavailable", "province_code": province,
                 "legal_domain": domain, "sources_checked": [], "checked_at": "",
                 "has_more": True, "checked_ids": []}

    new_checked = set(fresh.get("checked_ids", ()))
    profiles = merge_profiles(prior.get("lawyers", []), fresh.get("lawyers", []))
    more = fresh.get("has_more", fresh.get("status") in ("partial", "unavailable"))
    result = {**fresh, "lawyers": profiles,
              "status": ("partial" if more else "ok") if profiles else fresh["status"],
              "checked_at": fresh.get("checked_at") or prior.get("checked_at", ""),
              "checked_ids": sorted(skip | new_checked), "has_more": more,
              "cache": "continued", "stale": bool(snapshot and decorated(snapshot, source)["stale"] and not new_checked)}

    # Never write untrusted skip hints into the cache, and never label a
    # client-specific incomplete scan as globally complete.
    canonical = {**result, "checked_ids": sorted(trusted | new_checked)}
    if hints - trusted - new_checked:
        canonical["status"] = "partial"
        canonical["has_more"] = True
    if cacheable(canonical) and (new_checked or fresh.get("lawyers") or (not snapshot and canonical["status"] == "empty")):
        await write_snapshot(province, domain, canonical,
                             timeout=max(0, min(CACHE_IO, deadline - time.monotonic())))
    return result


async def refresh(province, domain):
    """Scheduled job: fetch outside the public request path, retain last good results."""
    prior, _ = await read_snapshot(province, domain)
    try:
        async with asyncio.timeout(WARM_BUDGET + 0.5):
            data = await get_live_profiles(province, domain, budget=WARM_BUDGET)
    except Exception as exc:
        log.warning("Directory refresh failed: %s", type(exc).__name__)
        return {"status": "unavailable", "stored": False}
    # Do not replace a stronger snapshot with a smaller incomplete crawl.
    if not cacheable(data) or (prior and prior["data"]["lawyers"] and not data["lawyers"]) or (data["status"] == "partial" and prior
            and len(prior["data"]["lawyers"]) > len(data["lawyers"])):
        return {"status": data["status"], "stored": False, "retained": bool(prior)}
    stored = await write_snapshot(province, domain, data, timeout=1.5, warmed=True)
    return {"status": data["status"], "stored": stored, "profiles": len(data["lawyers"])}
