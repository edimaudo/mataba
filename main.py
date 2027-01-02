from __future__ import annotations

from typing import Annotated
from pydantic import BaseModel, Field

import asyncio
import hmac
import os
from fastapi import FastAPI, UploadFile, File, Form, Request, Query
from fastapi.responses import HTMLResponse, JSONResponse
from fastapi.templating import Jinja2Templates

from translations import get_translations, TRANSLATIONS
from lawyers_data import JURISDICTIONS
from directory_live import discover, discover_more, refresh, shared_configured, cacheable
from legal_domains import EMPLOYMENT_LAW, LEGAL_DOMAINS, normalise_legal_domain

app = FastAPI(title="Mataba")
templates = Jinja2Templates(directory="templates")
LANGUAGE_COOKIE = "mataba_language"
LEGAL_DOMAIN_COOKIE = "mataba_legal_domain"
DEFAULT_PROVINCE = "ON"
VALID_PROVINCES = set(JURISDICTIONS)


def get_language(request: Request) -> str:
    """Resolve the selected UI language; English is the default."""
    value = request.cookies.get(LANGUAGE_COOKIE, "en").strip().lower().replace("_", "-")
    return "fr" if value in {"fr", "fr-ca"} else "en"


def get_legal_domain(request: Request) -> str:
    """Resolve the shared legal area used by Audit and Q&A."""
    return normalise_legal_domain(request.cookies.get(LEGAL_DOMAIN_COOKIE, EMPLOYMENT_LAW))


def template_context(request: Request) -> dict:
    language = get_language(request)
    path = request.url.path
    title_keys = {
        "/": "landing_meta_title",
        "/audit": "audit_title",
        "/qa": "qa_title",
        "/lawyers": "lawyers_title",
    }
    # Always render Ontario initially. A deliberate selection is shared only
    # within the current browser tab session, not a legacy persistent cookie.
    province = DEFAULT_PROVINCE
    return {
        "request": request,
        "selected_province": province,
        "legal_domains": LEGAL_DOMAINS,
        "jurisdictions": JURISDICTIONS,
        "language": language,
        "html_lang": "fr-CA" if language == "fr" else "en-CA",
        "legal_domain": get_legal_domain(request),
        "t": get_translations(language),
        "all_translations": TRANSLATIONS,
        "page_title_key": title_keys.get(path, "not_found_title"),
    }


def lawyer_directory_payload(province, language, domain, live_data, query=""):
    jurisdiction = JURISDICTIONS[province]
    locale = "fr" if language.lower().startswith("fr") else "en"
    lawyers = []
    for profile in live_data.get("lawyers", []):
        if profile.get("legal_domain") != domain or not profile.get("profile_url", "").startswith("https://"):
            continue
        if not profile.get("name"):
            continue
        if query and query.casefold() not in " ".join(str(profile.get(k, "")) for k in ("name", "firm", "city")).casefold():
            continue
        lawyers.append(profile)
    return {**live_data, "lawyers": lawyers, "total_profiles": len(lawyers),
            "has_more": live_data.get("has_more", live_data.get("status") in ("partial", "unavailable")),
            "checked_ids": live_data.get("checked_ids", []),
            "province_code": province, "province_name": jurisdiction[f"name_{locale}"],
            "language": locale,
            "legal_domain": domain, "legal_domain_name": get_translations(locale)["legal_domains"][domain]}


@app.get("/", response_class=HTMLResponse)
async def landing(request: Request):
    return templates.TemplateResponse(request=request, name="index.html", context=template_context(request))


@app.exception_handler(404)
async def custom_404_handler(request: Request, __):
    return templates.TemplateResponse(request=request, name="404.html", context=template_context(request), status_code=404)


@app.get("/audit", response_class=HTMLResponse)
async def get_audit(request: Request):
    return templates.TemplateResponse(request=request, name="audit.html", context=template_context(request))


@app.post("/audit")
async def handle_audit(
    request: Request,
    file: UploadFile = File(None),
    clause_text: str = Form(None),
    province: str = Form("ON"),
    legal_domain: str = Form(EMPLOYMENT_LAW),
):
    from utils import extract_text_from_file
    from agents import audit_contract, GeminiNotConfiguredError
    language = get_language(request)
    strings = get_translations(language)
    domain = normalise_legal_domain(legal_domain)
    context = ""

    if file and file.filename:
        file_bytes = await file.read()
        context = extract_text_from_file(file_bytes, file.filename)
        if context == "ERROR_IMAGE_ONLY_PDF":
            return {"answer": f"## {strings['scanned_document_title']}\n\n{strings['scanned_document_message']}"}
    elif clause_text:
        context = clause_text

    if not context or context.startswith("ERROR_") or "Unsupported" in context:
        return {"answer": strings["no_readable_text"]}

    try:
        analysis = await audit_contract(context, province, language, domain)
        return {"answer": analysis}
    except GeminiNotConfiguredError as exc:
        return JSONResponse(status_code=503, content={"answer": str(exc)})


@app.post("/translate-result")
async def translate_result(request: Request, text: str = Form(...), language: str = Form(None)):
    """Translate displayed legal analysis to the UI language without losing it."""
    selected_language = "fr" if (language or get_language(request)).lower().startswith("fr") else "en"
    from agents import translate_legal_result, GeminiNotConfiguredError
    try:
        translated = await translate_legal_result(text, selected_language)
        return {"answer": translated}
    except GeminiNotConfiguredError as exc:
        return JSONResponse(status_code=503, content={"answer": str(exc)})


@app.get("/qa", response_class=HTMLResponse)
async def get_qa(request: Request):
    return templates.TemplateResponse(request=request, name="qa.html", context=template_context(request))


@app.post("/qa")
async def handle_qa(
    request: Request,
    question: str = Form(...),
    province: str = Form("ON"),
    legal_domain: str = Form(EMPLOYMENT_LAW),
):
    from agents import ask_qa, GeminiNotConfiguredError
    language = get_language(request)
    domain = normalise_legal_domain(legal_domain)
    try:
        answer = await ask_qa(question, province, language, domain)
        return {"answer": answer}
    except GeminiNotConfiguredError as exc:
        return JSONResponse(status_code=503, content={"answer": str(exc)})


@app.get("/lawyers", response_class=HTMLResponse)
async def get_lawyers_page(request: Request):
    return templates.TemplateResponse(request=request, name="lawyers.html", context=template_context(request))


@app.get("/api/lawyers", response_class=JSONResponse)
async def get_lawyer_directory(
    province: str = Query(DEFAULT_PROVINCE, min_length=2, max_length=2),
    language: str = Query("en", max_length=5),
    legal_domain: str = Query(EMPLOYMENT_LAW, max_length=80),
    q: str = Query("", max_length=120),
):
    # Explicit query parameters make this response safe for shared CDN caching.
    code = province.upper() if province.upper() in VALID_PROVINCES else DEFAULT_PROVINCE
    domain = normalise_legal_domain(legal_domain)
    data = await discover(code, domain)
    payload = lawyer_directory_payload(code, language, domain, data, q)
    headers = {"Cache-Control": "no-store"}
    if cacheable(data):
        ttl = 60 if data["status"] == "partial" or data.get("stale") else 300
        headers = {"Cache-Control": "public, max-age=30",
                   "Vercel-CDN-Cache-Control": f"public, s-maxage={ttl}, stale-while-revalidate=120"}
    return JSONResponse(payload, headers=headers)


class DirectoryContinuation(BaseModel):
    province: str = Field(default=DEFAULT_PROVINCE, min_length=2, max_length=2)
    language: str = Field(default="en", max_length=5)
    legal_domain: str = Field(default=EMPLOYMENT_LAW, max_length=80)
    # Bound request size, not directory result count.
    checked_ids: list[Annotated[str, Field(pattern=r"^[a-f0-9]{32}$")]] = Field(default_factory=list, max_length=10000)


@app.post("/api/lawyers/more", response_class=JSONResponse)
async def more_lawyer_directory(body: DirectoryContinuation):
    code = body.province.upper() if body.province.upper() in VALID_PROVINCES else DEFAULT_PROVINCE
    domain = normalise_legal_domain(body.legal_domain)
    data = await discover_more(code, domain, body.checked_ids)
    return JSONResponse(lawyer_directory_payload(code, body.language, domain, data),
                        headers={"Cache-Control": "no-store"})


@app.get("/api/lawyers/refresh/{province}", response_class=JSONResponse)
async def refresh_lawyers(province: str, request: Request):
    """Authenticated scheduled refresh, independent of the user-facing time budget."""
    secret = os.getenv("CRON_SECRET", "")
    authorization = request.headers.get("authorization", "")
    if not secret or not hmac.compare_digest(authorization, "Bearer " + secret):
        return JSONResponse({"error": "Unauthorized"}, status_code=401, headers={"Cache-Control": "no-store"})
    code = province.upper()
    if code not in VALID_PROVINCES:
        return JSONResponse({"error": "Invalid jurisdiction"}, status_code=400, headers={"Cache-Control": "no-store"})
    if not shared_configured():
        return JSONResponse({"error": "Shared cache is not configured"}, status_code=503, headers={"Cache-Control": "no-store"})
    results = {}
    for domain in LEGAL_DOMAINS:
        results[domain] = await refresh(code, domain)
    return JSONResponse({"province": code, "results": results}, headers={"Cache-Control": "no-store"})


if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="127.0.0.1", port=8000)

