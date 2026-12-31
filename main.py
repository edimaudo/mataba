from __future__ import annotations

import asyncio
from fastapi import FastAPI, UploadFile, File, Form, Request, Query
from fastapi.responses import HTMLResponse, JSONResponse
from fastapi.templating import Jinja2Templates

from utils import extract_text_from_file
from agents import audit_contract, ask_qa, GeminiNotConfiguredError
from translations import get_translations, TRANSLATIONS
from lawyers_data import JURISDICTIONS, MAX_LAWYERS_PER_JURISDICTION
from lawyers_service import get_live_profiles
from legal_domains import EMPLOYMENT_LAW, normalise_legal_domain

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
    return {
        "request": request,
        "language": language,
        "html_lang": "fr-CA" if language == "fr" else "en-CA",
        "legal_domain": get_legal_domain(request),
        "t": get_translations(language),
        "all_translations": TRANSLATIONS,
        "page_title_key": title_keys.get(path, "not_found_title"),
    }


def lawyer_directory_payload(
    province: str,
    language: str,
    live_data: dict | None = None,
    practice_area: str = "",
    query: str = "",
) -> dict:
    """Build a bilingual general-practice directory response from public profiles."""
    code = province.upper() if province else DEFAULT_PROVINCE
    if code not in VALID_PROVINCES:
        code = DEFAULT_PROVINCE
    locale = "fr" if str(language).lower().startswith("fr") else "en"
    jurisdiction = JURISDICTIONS[code]
    live_data = live_data or {"lawyers": []}

    lawyers = []
    normalized_area = practice_area.strip().casefold()
    normalized_query = query.strip().casefold()
    for raw_profile in live_data.get("lawyers", []):
        areas = raw_profile.get("practice_areas", [])
        if not isinstance(areas, list):
            areas = []
        profile = {
            "name": str(raw_profile.get("name", "")).strip(),
            "firm": str(raw_profile.get("firm", "")).strip(),
            "city": str(raw_profile.get("city", "")).strip(),
            "profile_url": str(raw_profile.get("profile_url", "")).strip(),
            "practice_areas": sorted({str(area).strip() for area in areas if str(area).strip()}),
            "status": "unverified",
        }
        if not profile["name"] or not profile["profile_url"].startswith("https://"):
            continue
        if normalized_area and normalized_area not in {area.casefold() for area in profile["practice_areas"]}:
            continue
        if normalized_query:
            haystack = " ".join((profile["name"], profile["firm"], profile["city"], *profile["practice_areas"])).casefold()
            if normalized_query not in haystack:
                continue
        lawyers.append(profile)

    messages = {
        "view_profile": "Voir le profil",
        "verify_status": "Répertoire officiel du barreau",
        "empty_body": "Aucun profil public correspondant à cette sélection n’est actuellement disponible. Utilisez le répertoire officiel pour poursuivre votre recherche dans tous les domaines de pratique.",
        "directory_note": "Les profils affichés proviennent de pages publiques d’équipes de cabinets participants et ne constituent pas une liste exhaustive. Les domaines sont extraits des biographies publiques et ne sont pas des certifications. Vérifiez le statut d’exercice actuel auprès du barreau.",
        "all_areas": "Tous les domaines de pratique",
        "filter_area": "Filtrer par domaine de pratique",
        "search_placeholder": "Rechercher un nom, un cabinet, une ville ou un domaine",
    }
    if locale == "en":
        messages = {
            "view_profile": "View profile",
            "verify_status": "Official law-society directory",
            "empty_body": "No public profiles currently match this selection. Use the official directory to continue your search across practice areas.",
            "directory_note": "Profiles are drawn from public team pages of participating firms and are not exhaustive. Practice areas are extracted from public biographies and are not certifications. Confirm current practising status with the regulator.",
            "all_areas": "All practice areas",
            "filter_area": "Filter by practice area",
            "search_placeholder": "Search a name, firm, city or practice area",
        }

    return {
        "province_code": code,
        "province_name": jurisdiction[f"name_{locale}"],
        "regulator_name": jurisdiction[f"regulator_name_{locale}"],
        "regulator_url": jurisdiction["regulator_url"],
        "lawyers": lawyers,
        "practice_areas": sorted({area for lawyer in lawyers for area in lawyer["practice_areas"]}),
        "language": locale,
        "messages": messages,
        "checked_at": live_data.get("checked_at", ""),
        "sources_checked": live_data.get("sources_checked", []),
        "source_refresh_seconds": live_data.get("source_refresh_seconds", 0),
        "total_profiles": len(lawyers),
    }


@app.get("/", response_class=HTMLResponse)
async def landing(request: Request):
    return templates.TemplateResponse("index.html", template_context(request))


@app.exception_handler(404)
async def custom_404_handler(request: Request, __):
    return templates.TemplateResponse("404.html", template_context(request), status_code=404)


@app.get("/audit", response_class=HTMLResponse)
async def get_audit(request: Request):
    return templates.TemplateResponse("audit.html", template_context(request))


@app.post("/audit")
async def handle_audit(
    request: Request,
    file: UploadFile = File(None),
    clause_text: str = Form(None),
    province: str = Form("ON"),
    legal_domain: str = Form(EMPLOYMENT_LAW),
):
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
    from agents import translate_legal_result
    try:
        translated = await translate_legal_result(text, selected_language)
        return {"answer": translated}
    except GeminiNotConfiguredError as exc:
        return JSONResponse(status_code=503, content={"answer": str(exc)})


@app.get("/qa", response_class=HTMLResponse)
async def get_qa(request: Request):
    return templates.TemplateResponse("qa.html", template_context(request))


@app.post("/qa")
async def handle_qa(
    request: Request,
    question: str = Form(...),
    province: str = Form("ON"),
    legal_domain: str = Form(EMPLOYMENT_LAW),
):
    language = get_language(request)
    domain = normalise_legal_domain(legal_domain)
    try:
        answer = await ask_qa(question, province, language, domain)
        return {"answer": answer}
    except GeminiNotConfiguredError as exc:
        return JSONResponse(status_code=503, content={"answer": str(exc)})


@app.get("/lawyers", response_class=HTMLResponse)
async def get_lawyers_page(request: Request):
    return templates.TemplateResponse("lawyers.html", template_context(request))


@app.get("/api/lawyers", response_class=JSONResponse)
async def get_lawyer_directory(
    province: str = Query(DEFAULT_PROVINCE, min_length=2, max_length=2),
    language: str = Query("en", max_length=5),
    practice_area: str = Query("", max_length=80),
    q: str = Query("", max_length=120),
):
    """Return public lawyer profiles with practice-area labels for the selected province."""
    code = province.upper() if province else DEFAULT_PROVINCE
    if code not in VALID_PROVINCES:
        code = DEFAULT_PROVINCE
    live_data = await asyncio.to_thread(get_live_profiles, code, MAX_LAWYERS_PER_JURISDICTION)
    return JSONResponse(lawyer_directory_payload(code, language, live_data, practice_area, q))


if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="127.0.0.1", port=8000)
