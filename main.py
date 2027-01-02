from __future__ import annotations
import asyncio
from fastapi import FastAPI, UploadFile, File, Form, Request, Query
from fastapi.responses import HTMLResponse, JSONResponse
from fastapi.templating import Jinja2Templates
from utils import extract_text_from_file
from agents import audit_contract, ask_qa, GeminiNotConfiguredError
from translations import get_translations, TRANSLATIONS
from lawyers_data import JURISDICTIONS
from legal_domains import EMPLOYMENT_LAW, normalise_legal_domain
from directory_live import discover

app = FastAPI(title='Mataba')
templates = Jinja2Templates(directory='templates')
def get_language(request):
    return 'fr' if request.cookies.get('mataba_language','en').lower().replace('_','-') in ('fr','fr-ca') else 'en'
def get_legal_domain(request):
    return normalise_legal_domain(request.cookies.get('mataba_legal_domain',EMPLOYMENT_LAW))
def template_context(request):
    language = get_language(request)
    keys = {'/':'landing_meta_title','/audit':'audit_title','/qa':'qa_title','/lawyers':'lawyers_title'}
    return dict(request=request,language=language,html_lang='fr-CA' if language=='fr' else 'en-CA',legal_domain=get_legal_domain(request),t=get_translations(language),all_translations=TRANSLATIONS,page_title_key=keys.get(request.url.path,'not_found_title'))
@app.get('/',response_class=HTMLResponse)
async def landing(request:Request):
    return templates.TemplateResponse('index.html',template_context(request))
@app.exception_handler(404)
async def custom_404_handler(request:Request, __):
    return templates.TemplateResponse('404.html',template_context(request),status_code=404)
@app.get('/audit',response_class=HTMLResponse)
async def get_audit(request:Request):
    return templates.TemplateResponse('audit.html',template_context(request))
@app.post('/audit')
async def handle_audit(request:Request,file:UploadFile=File(None),clause_text:str=Form(None),province:str=Form('ON'),legal_domain:str=Form(EMPLOYMENT_LAW)):
    language=get_language(request); strings=get_translations(language); context=''
    if file and file.filename:
        context=extract_text_from_file(await file.read(),file.filename)
        if context=='ERROR_IMAGE_ONLY_PDF':
            return {'answer':f"## {strings['scanned_document_title']}\n\n{strings['scanned_document_message']}"}
    elif clause_text:
        context=clause_text
    if not context or context.startswith('ERROR_') or 'Unsupported' in context:
        return {'answer':strings['no_readable_text']}
    try:
        return {'answer':await audit_contract(context,province,language,normalise_legal_domain(legal_domain))}
    except GeminiNotConfiguredError as exc:
        return JSONResponse(status_code=503,content={'answer':str(exc)})
@app.post('/translate-result')
async def translate_result(request:Request,text:str=Form(...),language:str=Form(None)):
    from agents import translate_legal_result
    try:
        return {'answer':await translate_legal_result(text,'fr' if (language or get_language(request)).lower().startswith('fr') else 'en')}
    except GeminiNotConfiguredError as exc:
        return JSONResponse(status_code=503,content={'answer':str(exc)})
@app.get('/qa',response_class=HTMLResponse)
async def get_qa(request:Request):
    return templates.TemplateResponse('qa.html',template_context(request))
@app.post('/qa')
async def handle_qa(request:Request,question:str=Form(...),province:str=Form('ON'),legal_domain:str=Form(EMPLOYMENT_LAW)):
    try:
        return {'answer':await ask_qa(question,province,get_language(request),normalise_legal_domain(legal_domain))}
    except GeminiNotConfiguredError as exc:
        return JSONResponse(status_code=503,content={'answer':str(exc)})
@app.get('/lawyers',response_class=HTMLResponse)
async def get_lawyers_page(request:Request):
    return templates.TemplateResponse('lawyers.html',template_context(request))
@app.get('/api/lawyers')
async def get_lawyer_directory(request:Request,province:str=Query('ON',min_length=2,max_length=2),language:str=Query('en',max_length=5),legal_domain:str|None=Query(None,max_length=80)):
    code=province.upper() if province.upper() in JURISDICTIONS else 'ON'
    domain=normalise_legal_domain(legal_domain or get_legal_domain(request)); locale='fr' if language.lower().startswith('fr') else 'en'
    try:
        data=await asyncio.wait_for(asyncio.to_thread(discover,code,domain), timeout=4.0)
    except asyncio.TimeoutError:
        data={'lawyers':[],'status':'unavailable','legal_domain':domain,'sources_checked':[]}
    j=JURISDICTIONS[code]
    payload={**data,'province_code':code,'province_name':j[f'name_{locale}'],'regulator_name':j[f'regulator_name_{locale}'],'regulator_url':j['regulator_url'],'language':locale,'total_profiles':len(data['lawyers'])}
    cacheable = legal_domain is not None and (data['status'] in ('ok','empty') or bool(data['lawyers']))
    ttl = 300 if data['status'] in ('ok','empty') else 30
    return JSONResponse(payload, headers={'Cache-Control': f'public, max-age={ttl}, s-maxage={ttl}' if cacheable else 'no-store'})
if __name__=='__main__':
    import uvicorn
    uvicorn.run(app,host='127.0.0.1',port=8000)
