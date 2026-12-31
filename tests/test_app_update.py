from pathlib import Path
from types import SimpleNamespace
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from jinja2 import Environment, FileSystemLoader

ROOT = Path(__file__).resolve().parents[1]
TEMPLATES = ROOT / "templates"
ENV = Environment(loader=FileSystemLoader(TEMPLATES), autoescape=True)


def translations(language="en"):
    from translations import get_translations
    return get_translations(language)


def template_context(path="/", language="en"):
    t = translations(language)
    return {
        "request": SimpleNamespace(path=path),
        "language": language,
        "html_lang": "fr-CA" if language == "fr" else "en-CA",
        "legal_domain": "employment",
        "t": t,
        "all_translations": {"en": translations("en"), "fr": translations("fr")},
        "page_title_key": "landing_meta_title" if path == "/" else "lawyers_title",
    }


def test_shared_layout_restores_navy_gold_and_inter():
    base = (TEMPLATES / "base.html").read_text(encoding="utf-8")
    assert "--navy: #002147" in base
    assert "--gold: #D4AF37" in base
    assert "font-family: Inter" in base
    assert "fonts.googleapis.com/css2?family=Inter" in base


def test_main_navigation_is_visible_on_landing_page():
    rendered = ENV.get_template("base.html").render(**template_context("/"))
    assert 'href="/audit"' in rendered
    assert 'href="/qa"' in rendered
    assert 'href="/lawyers"' in rendered


def test_context_selectors_are_centered_on_the_lower_header_row():
    base = (TEMPLATES / "base.html").read_text(encoding="utf-8")
    assert '.context-row' in base
    assert 'class="context-row"' in base
    assert 'Jurisdiction & legal area' not in base
    assert 'Choose the province or territory' not in base
    assert 'id="legal-domain-select"' in base
    rendered_lawyers = ENV.get_template("base.html").render(**template_context("/lawyers"))
    assert 'id="province-select"' in rendered_lawyers
    assert 'id="legal-domain-select"' not in rendered_lawyers


def test_accessibility_uses_granular_scale_with_default_100_percent():
    base = (TEMPLATES / "base.html").read_text(encoding="utf-8")
    assert 'id="text-size-range" type="range" min="90" max="150" step="5" value="100"' in base
    assert "function resetFontSize() { setFontSize(100); }" in base
    assert "mataba-font-scale" in base
    assert "changeFontSize('medium')" not in base


def test_audit_and_qa_both_use_shared_legal_domain_control():
    base = (TEMPLATES / "base.html").read_text(encoding="utf-8")
    assert "localStorage.setItem('mataba-legal-domain', selected)" in base
    assert "mataba_legal_domain=${selected}" in base
    assert "mataba:legaldomainchange" in base
    for page in ("audit.html", "qa.html"):
        content = (TEMPLATES / page).read_text(encoding="utf-8")
        assert "legal-domain-select" in content
        assert "dynamic-legal-domain-text" in content


def test_translations_have_general_directory_copy_in_both_locales():
    assert translations("en")["lawyers_title"] == "Lawyer Directory"
    assert translations("fr")["lawyers_title"] == "Répertoire des avocats"
    assert "practice" in translations("en")["lawyers_subtitle"].lower()


def test_lawyer_page_exposes_search_and_practice_area_filter():
    rendered = ENV.get_template("lawyers.html").render(**template_context("/lawyers"))
    assert "Lawyer Directory" in rendered
    assert "Employment Lawyer Directory" not in rendered
    assert "directory-search" in rendered
    assert "practice-area-filter" in rendered
    assert "practice_areas" in rendered
    assert "regulator" in rendered.lower()


def test_directory_sources_are_firm_wide_not_employment_only():
    from lawyers_data import PROFILE_SOURCES, JURISDICTIONS
    assert "sorbara_ontario" in PROFILE_SOURCES
    assert "langlois_quebec" in PROFILE_SOURCES
    assert "mlt_aikins" in PROFILE_SOURCES
    assert "stewart_mckelvey" in PROFILE_SOURCES
    assert "lawson_lundell" in PROFILE_SOURCES
    assert "sorbara_ontario" in JURISDICTIONS["ON"]["source_ids"]
    assert "employment" not in " ".join(PROFILE_SOURCES.keys()).lower()


def test_profile_practice_area_extraction_supports_multiple_areas():
    from lawyers_service import _extract_practice_areas
    areas = _extract_practice_areas(
        "Her practice includes family law, real estate transactions, estate planning, "
        "and civil litigation."
    )
    assert "Family" in areas
    assert "Real estate" in areas
    assert "Wills, trusts & estates" in areas
    assert "Civil & commercial litigation" in areas


def test_api_payload_includes_practice_area_data_and_filters_it():
    import sys
    import types
    # The endpoint's payload helper is independent of the model and document
    # extraction modules; stub those unchanged dependencies for this focused test.
    agents = types.ModuleType("agents")
    agents.audit_contract = None
    agents.ask_qa = None
    agents.GeminiNotConfiguredError = RuntimeError
    sys.modules.setdefault("agents", agents)
    utils = types.ModuleType("utils")
    utils.extract_text_from_file = lambda *_args, **_kwargs: ""
    sys.modules.setdefault("utils", utils)
    legal_domains = types.ModuleType("legal_domains")
    legal_domains.EMPLOYMENT_LAW = "employment"
    legal_domains.normalise_legal_domain = lambda value: value if value in {"employment", "residential_tenant"} else "employment"
    sys.modules.setdefault("legal_domains", legal_domains)
    from main import lawyer_directory_payload
    sample = {
        "lawyers": [
            {
                "name": "Alex Example", "firm": "Example LLP", "city": "Toronto",
                "profile_url": "https://example.com/alex",
                "practice_areas": ["Family", "Real estate"],
            },
            {
                "name": "Jordan Example", "firm": "Example LLP", "city": "Toronto",
                "profile_url": "https://example.com/jordan",
                "practice_areas": ["Tax"],
            },
        ]
    }
    all_results = lawyer_directory_payload("ON", "en", sample)
    assert all_results["practice_areas"] == ["Family", "Real estate", "Tax"]
    assert len(all_results["lawyers"]) == 2
    family_results = lawyer_directory_payload("ON", "en", sample, practice_area="Family")
    assert len(family_results["lawyers"]) == 1
    assert family_results["lawyers"][0]["name"] == "Alex Example"


def test_all_primary_pages_render_against_shared_base():
    contexts = {
        "index.html": template_context("/"),
        "audit.html": template_context("/audit"),
        "qa.html": template_context("/qa"),
        "lawyers.html": template_context("/lawyers"),
    }
    for page, context in contexts.items():
        rendered = ENV.get_template(page).render(**context)
        assert "Mataba" in rendered
        assert "Inter" in rendered or "fonts.googleapis.com" in rendered


def test_updated_directory_copy_does_not_limit_directory_to_employment():
    import re
    data = (ROOT / "lawyers_data.py").read_text(encoding="utf-8")
    service = (ROOT / "lawyers_service.py").read_text(encoding="utf-8")
    main = (ROOT / "main.py").read_text(encoding="utf-8")
    assert "WORKPLACE_TERMS" not in data
    assert "_has_workplace_practice" not in service
    assert "practice_areas" in service
    assert 'practice_area: str = Query(""' in main
    assert 'q: str = Query(""' in main


def test_header_has_no_logo_and_uses_a_flat_right_sidebar():
    base = (TEMPLATES / "base.html").read_text(encoding="utf-8")
    assert 'brand-mark' not in base
    assert 'brand-link' not in base
    assert 'class="header-sidebar"' in base
    assert 'box-shadow: none' in base
    assert 'transform: translateY' not in base
    for control_id in ("language-select", "accessibility-toggle", "theme-toggle"):
        assert f'id="{control_id}"' in base
    assert 'height: 2.45rem' in base
    assert 'min-height: 2.45rem' in base
    assert 'max-height: 2.45rem' in base


def test_landing_page_uses_requested_core_capabilities_and_no_removed_ctas():
    rendered = ENV.get_template("index.html").render(**template_context("/"))
    assert "CORE CAPABILITIES" in rendered
    assert "Compliance Check" in rendered
    assert "Cross-referenced with legal standards across Canada." in rendered
    assert "Issue Detection" in rendered
    assert "Highlights potential issues that may need clarification or further review." in rendered
    assert "Advocacy Drafts" in rendered
    assert "Get clear next steps to help you communicate with HR and legal counsel." in rendered
    assert "Browse the Lawyer Directory" not in rendered
    assert "What you can do" not in rendered


def test_no_eyebrow_labels_remain_in_primary_pages():
    for page in ("base.html", "index.html", "audit.html", "qa.html", "lawyers.html"):
        content = (TEMPLATES / page).read_text(encoding="utf-8")
        assert "eyebrow" not in content.lower()
        assert "uppercase tracking-" not in content
        assert "tracking-[." not in content
    directory = (TEMPLATES / "lawyers.html").read_text(encoding="utf-8")
    assert "Selected jurisdiction" not in directory
