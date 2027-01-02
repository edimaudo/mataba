"""Offline regression tests. Synthetic fixture HTML is test-only, not runtime data."""
import asyncio
import os
import time
import unittest
from unittest.mock import patch

import httpx
from fastapi.testclient import TestClient
from lxml import html

import directory_live as cache
import lawyers_service as service
import main
from legal_domains import LEGAL_DOMAINS
from lawyers_data import JURISDICTIONS, PROFILE_SOURCES

def fixture(province, domain, number=9, status="ok"):
    return {"province_code":province,"legal_domain":domain,"lawyers":[
        {"name":f"Fixture Counsel {i}","firm":"Test Firm","city":"Toronto",
         "profile_url":f"https://example.org/people/{i}", "legal_domain":domain}
        for i in range(number)],"status":status,"checked_at":"2027-01-02T05:00:00+00:00","sources_checked":[]}

class TemplateTests(unittest.TestCase):
    def test_navigation_and_default(self):
        with patch.dict(os.environ, {"GEMINI_API_KEY":""}):
            client = TestClient(main.app)
            for path in ("/","/audit","/qa","/lawyers"):
                for language in ("en","fr"):
                    r = client.get(path, cookies={"mataba_language":language})
                    self.assertEqual(r.status_code,200)
                    doc = html.fromstring(r.content)
                    nav = doc.xpath("//*[contains(concat(' ',normalize-space(@class),' '),' primary-nav ')]/a")
                    self.assertEqual([a.get("href") for a in nav], [] if path == "/" else ["/audit","/qa","/lawyers"])
                    if path != "/":
                        self.assertEqual(doc.xpath("//select[@id='province-select']/option[@selected]/@value"),["ON"])
                        self.assertEqual(doc.xpath("//select[@id='legal-domain-select']/option/@value"),list(LEGAL_DOMAINS))
                    if path == "/lawyers":
                        self.assertNotIn("Browse lawyers by province or territory",r.text)
                        self.assertNotIn("practice-area-filter",r.text)
                        self.assertNotIn("directory-regulator", r.text)
                        self.assertNotIn("Public biographies are not exhaustive", r.text)
                        self.assertNotIn("Profils publics non exhaustifs", r.text)
                        self.assertNotIn("directory-retry", r.text)
                        self.assertNotIn("Try again", r.text)
                        self.assertIn("directory-more", r.text)
                        self.assertIn("Get more results", r.text)
                        self.assertNotIn("use the official directory", r.text)
                        self.assertIn("mataba-province-v2", r.text)
            r=client.get("/lawyers",cookies={"mataba_province":"BC","mataba_legal_domain":"residential_tenant"})
            doc=html.fromstring(r.content)
            self.assertEqual(doc.xpath("//select[@id='province-select']/option[@selected]/@value"),["ON"])
            self.assertEqual(doc.xpath("//select[@id='legal-domain-select']/option[@selected]/@value"),["residential_tenant"])

class DiscoveryTests(unittest.IsolatedAsyncioTestCase):
    async def test_real_parser_and_no_six_cap(self):
        source={"firm":"Test Firm","listing_url":"https://example.org/team/","profile_prefixes":("/people/",),"jurisdictions":("ON",),"domains":("employment","residential_tenant"),"local":False}
        names=["Alex Amber","Blair Birch","Casey Cedar","Devon Dune","Ellis Elm","Finley Fern","Gale Grove","Harper Hazel","Indigo Ivy","Jordan Juniper"]
        # Explicitly build distinct sources. Candidate links and bios are synthetic test data only.
        listing="<main>"+"".join(f'<a href="/people/{i}">{n}</a>' for i,n in enumerate(names))+"</main>"
        async def handler(request):
            path=request.url.path
            if path=="/robots.txt":return httpx.Response(200,text="User-agent: *\nAllow: /")
            if path=="/team/":return httpx.Response(200,text=listing)
            if path.startswith("/people/"):
                i=int(path.split("/")[-1])
                area="Employment law and wrongful dismissal" if i<9 else "Residential tenancy and Landlord and Tenant Board"
                return httpx.Response(200,text=f"<main><h1>{names[i]}</h1><p>Partner and lawyer in Toronto, Ontario. {area}</p></main>")
            return httpx.Response(404)
        real=httpx.AsyncClient
        with patch.object(service,"PROFILE_SOURCES",{"fixture":source}),patch.object(service.httpx,"AsyncClient",side_effect=lambda **kw:real(transport=httpx.MockTransport(handler),**kw)):
            e=await service.get_live_profiles("ON","employment",budget=2)
            r=await service.get_live_profiles("ON","residential_tenant",budget=2)
        self.assertEqual(len(e["lawyers"]),9)
        self.assertEqual(len(r["lawyers"]),1)
        self.assertEqual(e["status"],"ok")
        self.assertFalse(service.domain_matches("Commercial leasing and real estate", "residential_tenant"))
    async def test_fast_public_listing_excludes_paralegals(self):
        source={"firm":"Test Firm","listing_url":"https://example.org/team/","profile_prefixes":("/",),"jurisdictions":("ON",),"domains":("employment",),"local":True,"section_heading":"Employment Lawyers"}
        listing='<main><h2>Employment Lawyers</h2><a href="/alex-amber/">Alex Amber</a><a href="/blair-birch/">Blair Birch</a><h2>Paralegals</h2><a href="/casey-cedar/">Casey Cedar</a></main>'
        async def handler(request):
            if request.url.path=="/robots.txt": return httpx.Response(200,text="User-agent: *\nAllow: /")
            if request.url.path=="/team/": return httpx.Response(200,text=listing)
            await asyncio.sleep(2)
            return httpx.Response(503)
        real=httpx.AsyncClient
        with patch.object(service,"PROFILE_SOURCES",{"fixture":source}),patch.object(service.httpx,"AsyncClient",side_effect=lambda **kw:real(transport=httpx.MockTransport(handler),**kw)):
            result=await service.get_live_profiles("ON","employment",budget=.2)
        self.assertEqual([p["name"] for p in result["lawyers"]],["Alex Amber","Blair Birch"])
        self.assertEqual(result["status"],"partial")
    async def test_view_bio_label_is_not_a_person_name(self):
        source={"firm":"Test Firm","listing_url":"https://example.org/team/","profile_prefixes":("/team/",),"jurisdictions":("ON",),"domains":("residential_tenant",),"local":True}
        result=service.parse_profile(b"<main><h1>Alex Amber</h1><p>Partner. Residential tenancy law in Ontario.</p></main>","https://example.org/team/alex-amber/","View BIO",source,"ON","residential_tenant")
        self.assertEqual(result["name"],"Alex Amber")
    async def test_continuation_skips_checked_biographies(self):
        source={"firm":"Test Firm","listing_url":"https://example.org/team/","profile_prefixes":("/people/",),"jurisdictions":("ON",),"domains":("employment",),"local":False}
        names=["Alex Amber","Blair Birch","Casey Cedar","Devon Dune","Ellis Elm","Finley Fern"]
        listing="<main>"+"".join(f'<a href="/people/{i}">{n}</a>' for i,n in enumerate(names))+"</main>"
        fetched=[]
        async def handler(request):
            path=request.url.path
            if path=="/robots.txt": return httpx.Response(200,text="User-agent: *\nAllow: /")
            if path=="/team/": return httpx.Response(200,text=listing)
            i=int(path.split("/")[-1])
            fetched.append(i)
            await asyncio.sleep(.07)
            return httpx.Response(200,text=f"<main><h1>{names[i]}</h1><p>Lawyer in Ontario. Employment law.</p></main>")
        real=httpx.AsyncClient
        with patch.object(service,"PROFILE_SOURCES",{"fixture":source}),patch.object(service.httpx,"AsyncClient",side_effect=lambda **kw:real(transport=httpx.MockTransport(handler),**kw)):
            first=await service.get_live_profiles("ON","employment",budget=.11)
            self.assertTrue(first["has_more"])
            self.assertGreater(len(first["lawyers"]),0)
            self.assertLess(len(first["lawyers"]),len(names))
            previous={int(p["profile_url"].split("/")[-1]) for p in first["lawyers"]}
            fetched.clear()
            second=await service.get_live_profiles("ON","employment",budget=2,skip_ids=first["checked_ids"])
        self.assertFalse(second["has_more"])
        self.assertFalse(previous.intersection(fetched))
        self.assertEqual(len(first["lawyers"])+len(second["lawyers"]),len(names))
    async def test_all_jurisdictions_supported(self):
        self.assertEqual(len(JURISDICTIONS),13)
        for province in JURISDICTIONS:
            for domain in LEGAL_DOMAINS:
                self.assertTrue(any(province in s["jurisdictions"] and domain in s["domains"] for s in PROFILE_SOURCES.values()),(province,domain))

class CacheTests(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        cache._memory.clear()
    async def test_cache_key_and_refresh(self):
        hits=[]
        async def get(province,domain,**kwargs):
            hits.append((province,domain)); return fixture(province,domain)
        with patch.object(cache,"get_live_profiles",side_effect=get),patch.object(cache,"shared_configured",return_value=False):
            start=time.perf_counter()
            first=await cache.discover("ON","employment")
            cold=time.perf_counter()-start
            start=time.perf_counter()
            repeated=await cache.discover("ON","employment")
            warm=time.perf_counter()-start
            r=await cache.discover("ON","residential_tenant")
            b=await cache.discover("BC","employment")
        self.assertEqual(len(first["lawyers"]),9)
        self.assertEqual(repeated["cache"],"memory")
        self.assertEqual(len(hits),3)
        self.assertEqual(r["legal_domain"],"residential_tenant")
        self.assertEqual(b["province_code"],"BC")
        print(f"Mocked retrieval {cold:.4f}s; memory hit {warm:.4f}s")
    async def test_get_more_appends_and_repeated_search_returns_expanded_cache(self):
        first=fixture("ON","employment",2,"partial")
        first.update(checked_ids=["a"*32,"b"*32],has_more=True)
        next_data=fixture("ON","employment",4,"ok")
        next_data["lawyers"]=next_data["lawyers"][1:] # one duplicate, two new
        next_data.update(checked_ids=["c"*32,"d"*32],has_more=False)
        with patch.object(cache,"shared_configured",return_value=False), patch.object(cache,"get_live_profiles",side_effect=[first,next_data]) as fetch:
            original=await cache.discover("ON","employment")
            expanded=await cache.discover_more("ON","employment",original["checked_ids"])
            self.assertEqual(fetch.call_args.kwargs["skip_ids"],{"a"*32,"b"*32})
            repeated=await cache.discover("ON","employment")
            exhausted=await cache.discover_more("ON","employment",expanded["checked_ids"])
            self.assertEqual(fetch.call_count,2)
        self.assertEqual(len(expanded["lawyers"]),4)
        self.assertEqual(len(repeated["lawyers"]),4)
        self.assertEqual(repeated["cache"],"memory")
        self.assertFalse(expanded["has_more"])
        self.assertFalse(exhausted["has_more"])

    async def test_client_hints_are_not_persisted_as_verified_progress(self):
        result=fixture("ON","employment",1,"ok")
        result.update(checked_ids=["b"*32],has_more=False)
        with patch.object(cache,"shared_configured",return_value=False),patch.object(cache,"get_live_profiles",return_value=result):
            continuation=await cache.discover_more("ON","employment",["a"*32])
            cached=await cache.discover("ON","employment")
        self.assertEqual(continuation["checked_ids"],["a"*32,"b"*32])
        self.assertEqual(cached["checked_ids"],["b"*32])
        self.assertTrue(cached["has_more"])

    async def test_slow_source_is_bounded_and_not_cached(self):
        async def slow(*args,**kwargs):
            await asyncio.sleep(8)
        with patch.object(cache,"get_live_profiles",side_effect=slow),patch.object(cache,"shared_configured",return_value=False):
            start=time.perf_counter()
            result=await cache.discover("ON","employment")
            elapsed=time.perf_counter()-start
        self.assertLess(elapsed,4)
        self.assertEqual(result["status"],"unavailable")
        self.assertFalse(cache._memory)
        print(f"Simulated slow source: {elapsed:.3f}s")
    async def test_shared_cache_hit(self):
        import json
        payload=fixture("ON","employment")
        snapshot={"saved_at":time.time(),"data":payload}
        async def redis(*args,**kwargs):return json.dumps(snapshot)
        with patch.object(cache,"redis_command",side_effect=redis),patch.object(cache,"get_live_profiles",side_effect=AssertionError("Cache hit should not crawl")):
            result=await cache.discover("ON","employment")
        self.assertEqual(result["cache"],"shared")
        self.assertEqual(len(result["lawyers"]),9)
    async def test_refresh_does_not_replace_good_cache_on_failure(self):
        await cache.write_snapshot("ON","employment",fixture("ON","employment"),warmed=True)
        with patch.object(cache,"get_live_profiles",return_value=fixture("ON","employment",0,"unavailable")):
            out=await cache.refresh("ON","employment")
        self.assertTrue(out["retained"])
        self.assertEqual(len((await cache.discover("ON","employment"))["lawyers"]),9)

class APIIntegrationTests(unittest.TestCase):
    def test_more_endpoint_bypasses_http_cache(self):
        result=fixture("ON","employment")
        result.update(checked_ids=["a"*32],has_more=False)
        with TestClient(main.app) as client, patch.object(main,"discover_more",return_value=result) as more:
            r=client.post("/api/lawyers/more",json={"province":"ON","legal_domain":"employment","checked_ids":["a"*32]})
            self.assertEqual(r.status_code,200)
            self.assertEqual(r.json()["total_profiles"],9)
            self.assertFalse(r.json()["has_more"])
            self.assertEqual(r.headers["Cache-Control"],"no-store")
            more.assert_awaited_once_with("ON","employment",["a"*32])
            self.assertEqual(client.post("/api/lawyers/more",json={"checked_ids":["https://example.org"]}).status_code,422)

    def test_response_caching_and_refresh_auth(self):
        with TestClient(main.app) as client, patch.object(main,"discover",return_value=fixture("ON","employment")):
            r=client.get("/api/lawyers")
            self.assertEqual(r.status_code,200)
            self.assertEqual(r.json()["province_code"],"ON")
            self.assertEqual(r.json()["total_profiles"],9)
            self.assertEqual(len(r.json()["lawyers"]),9)
            self.assertNotIn("regulator_url",r.json())
            self.assertIn("s-maxage",r.headers["Vercel-CDN-Cache-Control"])
            self.assertEqual(client.get("/api/lawyers/refresh/ON").status_code,401)
        with TestClient(main.app) as client,patch.object(main,"discover",return_value=fixture("ON","employment",0,"unavailable")):
            r=client.get("/api/lawyers")
            self.assertEqual(r.headers["Cache-Control"],"no-store")
            self.assertNotIn("Vercel-CDN-Cache-Control",r.headers)

if __name__ == "__main__":
    unittest.main()
