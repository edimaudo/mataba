# Mataba application update

This update covers the shared interface, the Audit and Q&A pages, translations, and the full Lawyer Directory request path. It is a replacement-file bundle for the existing Mataba FastAPI/Jinja application; it does not contain a migration script.

## Files included

- `templates/base.html` — navy-and-gold KaziLaw palette, Inter typography, balanced persistent navigation, collapsible jurisdiction/legal-area controls, shared Audit/Q&A legal-area preference, theme control, and granular text scaling.
- `templates/index.html` — refreshed landing page and prominent paths into Audit, Q&A, and the Lawyer Directory.
- `templates/audit.html` — refreshed document-review interface using the shared province and legal-area context.
- `templates/qa.html` — refreshed Q&A interface using the same shared context as Audit.
- `templates/lawyers.html` — general Lawyer Directory with name/firm/city search, a practice-area filter, profile cards, and regulator links.
- `translations.py` — English and Canadian French labels and general directory copy.
- `main.py` — API payload carries `practice_areas`; `/api/lawyers` also supports `practice_area` and `q` query parameters.
- `lawyers_data.py` — firm-wide public lawyer-team sources and official law-society links by jurisdiction.
- `lawyers_service.py` — public profile discovery, jurisdiction matching, lawyer/profile checks, practice-area extraction, caching, request limits, and robots.txt checks.
- `tests/test_app_update.py` — UI, shared preference, directory-source, extraction, and API-payload checks.

## Behaviour

### Shared application context

The header shows Audit, Legal Q&A, and Lawyer Directory on every page. Province/territory and legal-area controls are in a collapsible panel beneath the header. Audit and Q&A share the same legal-area selection through browser local storage and a cookie; selecting a legal area in one workflow is used by the other. The directory uses the selected province/territory but does not show a legal-area selector.

The interface uses Inter throughout and restores the KaziLaw navy (`#002147`) and gold (`#D4AF37`) palette. Text sizing is adjustable in 5% increments from 90% to 150%, defaulting to 100%.

### Lawyer Directory scope

The directory is no longer limited to employment and labour law. It discovers individual lawyer profiles from firm-wide team pages, then extracts practice-area labels from each public biography. Configured sources include MLT Aikins, Stewart McKelvey, SorbaraLAW, Langlois, and Lawson Lundell. These sources span western, Atlantic, Ontario, Quebec, and northern jurisdictions, subject to the jurisdiction evidence available on each lawyer's public profile.

The directory is not an exhaustive list of Canadian lawyers. It does not scrape law-society member databases. Practice-area labels are keyword-derived from public profile text and are not certifications or a substitute for a lawyer's own confirmation of scope. Users should use the linked regulator directory to confirm current practising status and continue broader searches.

The API now preserves each profile's `practice_areas` field. The page's search and practice-area filter operate on those returned values; the API can also filter directly with `?practice_area=Family` or search with `?q=Toronto`.

## Existing files retained

This bundle changes only the paths listed above. It expects the existing Mataba project to retain its supporting modules and data files, including `agents.py`, `utils.py`, `legal_domains.py`, `residential_tenancy_data.py`, `data/canadian-residential-lease-laws.md`, `requirements.txt`, and `vercel.json`. The lazy Gemini client behaviour is not changed.

## Verification

The included tests cover template rendering and visible navigation, collapsible controls, shared legal-area persistence, granular text sizing, general-practice directory copy and sources, practice-area extraction, and API filtering. Run the tests in the existing project environment with `pytest -q`.
