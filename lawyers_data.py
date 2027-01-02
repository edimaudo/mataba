"""Public source configuration, not stored lawyer profiles.

Each source is an actual public practice or team page. Individuals are discovered
from current links and biographies at request time; no names are seeded.
"""
from legal_domains import EMPLOYMENT_LAW as E, RESIDENTIAL_TENANT_LAW as R

SOURCE_CACHE_SECONDS = 300

def source(firm, url, prefixes, jurisdictions, domains, *, query_key="", local=False, section_heading=""):
    return {
        "firm": firm, "listing_url": url, "profile_prefixes": prefixes,
        "jurisdictions": jurisdictions, "domains": domains,
        "query_key": query_key, "local": local, "section_heading": section_heading,
    }

# Practice-specific sources first. Broad team pages are deliberately included
# only for regions where the firm actually operates; individual biographies
# must contain evidence of the requested legal domain.
PROFILE_SOURCES = {
    "monkhouse": source("Monkhouse Law", "https://www.monkhouselaw.com/aboutus/", ("/",), ("ON",), (E,), local=True, section_heading="Employment Lawyers"),
    "levitt": source("Levitt LLP", "https://www.levittllp.com/your-team/", ("/",), ("ON",), (E,), local=True),
    "mlt_employment": source("MLT Aikins LLP", "https://www.mltaikins.com/services/labour-employment/", ("/people/",), ("AB","BC","MB","SK"), (E,)),
    "stewart_employment": source("Stewart McKelvey", "https://stewartmckelvey.com/areas_of_law/labour-employment/", ("/people/",), ("NB","NL","NS","PE"), (E,)),
    "lawson_employment": source("Lawson Lundell LLP", "https://www.lawsonlundell.com/practice-area/labour-employment-human-rights", ("/bio/",), ("AB","BC","NT","NU","YT"), (E,)),
    "langlois_employment": source("Langlois Lawyers", "https://langlois.ca/en/practice-areas/labour-employment-law/", ("/en/team/","/en/lawyers/","/en/professionals/"), ("QC",), (E,), local=True),
    "austring_employment": source("Austring Fairman & Fekete", "https://lawyukon.com/practice/labour-and-employment/", ("/lawyer/",), ("YT",), (E,), local=True),
    "marrow_employment": source("Marrow Law LLP", "https://www.marrowlaw.ca/marrow-law", ("/",), ("NU","MB","AB"), (E,)),
    "lddc_tenancy": source("Levitt Di Lella Duggan & Chaplick LLP", "https://lddclawyers.com/team/", ("/team/",), ("ON",), (R,), local=True),
    "cohen_housing": source("Cohen Highley LLP", "https://cohenhighley.com/services/multi-residential-housing/", ("/our-team/meet-our-team/",), ("ON",), (R,), local=True),
    "ahbl_tenancy": source("Alexander Holburn Beaudin + Lang LLP", "https://www.ahbl.ca/practice-area/residential-tenancy/", ("/people/",), ("BC","ON"), (R,)),
    "taylor_tenancy": source("Taylor McCaffrey LLP", "https://www.tmlawyers.com/real-estate-property-development/residential-tenancies/", ("/our-people/",), ("MB","ON"), (R,), query_key="our_people"),
    "mcdougall_tenancy": source("McDougall Gauley LLP", "https://www.mcdougallgauley.com/practice-areas/real-estate-development/leases-landlords-tenants", ("/people/",), ("SK",), (R,), local=True),
    "castle_tenancy": source("Castle & Associates", "https://www.castleandassociates.ca/Lawyers/", ("/lawyers/",), ("AB",), (R,), local=True),
    "quinlan_tenancy": source("Quinlan & Associates", "https://www.qandalaw.ca/our-lawyers/", ("/our-lawyers/",), ("NS",), (R,), local=True),
    "defends_tenancy": source("Défends-toit", "https://defends-toit.quebec/lequipe/", ("/",), ("QC",), (R,), local=True),
    # Additional team pages help with coverage when practice pages do not link
    # to individual lawyers or are unavailable. These are not sample profiles.
    "stewart_team": source("Stewart McKelvey", "https://stewartmckelvey.com/our-team/", ("/people/", "/our-team/"), ("NB","NL","NS","PE"), (E,R)),
    "mlt_team": source("MLT Aikins LLP", "https://www.mltaikins.com/people/", ("/people/",), ("AB","BC","MB","SK"), (E,R)),
    "lawson_team": source("Lawson Lundell LLP", "https://www.lawsonlundell.com/team", ("/bio/",), ("AB","BC","NT","NU","YT"), (E,R)),
    "sorbara_team": source("SorbaraLAW", "https://www.sorbaralaw.com/our-team/", ("/lawyer/",), ("ON",), (E,R), local=True),
    "langlois_team": source("Langlois Lawyers", "https://langlois.ca/en/team/", ("/en/team/","/en/lawyers/","/en/professionals/"), ("QC",), (E,R), local=True),
    "patterson_team": source("Patterson Law LLP", "https://pattersonlaw.ca/people/", ("/people/",), ("NS",), (E,R), local=True),
    "horwood_team": source("Horwood Law", "https://horwoodlaw.ca/team/", ("/team/",), ("NL",), (E,R), local=True),
    "austring_team": source("Austring Fairman & Fekete", "https://lawyukon.com/lawyers/", ("/lawyer/",), ("YT",), (E,R), local=True),
    "marrow_team": source("Marrow Law LLP", "https://www.marrowlaw.ca/marrow-law", ("/",), ("NU","AB","MB"), (R,)),
}

JURISDICTIONS = {
    "AB": {
        "name_en": "Alberta", "name_fr": "Alberta",
        "regulator_name_en": "Law Society of Alberta – Find a Lawyer",
        "regulator_name_fr": "Law Society of Alberta – trouver un avocat",
        "regulator_url": "https://www.lawsociety.ab.ca/public/findalawyer/",
    },
    "BC": {
        "name_en": "British Columbia", "name_fr": "Colombie-Britannique",
        "regulator_name_en": "Law Society of British Columbia – Lawyer Directory",
        "regulator_name_fr": "Law Society of British Columbia – répertoire des avocats",
        "regulator_url": "https://www.lawsociety.bc.ca/lsbc/apps/lkup/directory/mbr-search.cfm",
    },
    "MB": {
        "name_en": "Manitoba", "name_fr": "Manitoba",
        "regulator_name_en": "Law Society of Manitoba – Lawyer Lookup",
        "regulator_name_fr": "Law Society of Manitoba – recherche d’avocats",
        "regulator_url": "https://portal.lawsociety.mb.ca/lookup/",
    },
    "NB": {
        "name_en": "New Brunswick", "name_fr": "Nouveau-Brunswick",
        "regulator_name_en": "Law Society of New Brunswick – Public Directory",
        "regulator_name_fr": "Barreau du Nouveau-Brunswick – répertoire public",
        "regulator_url": "https://lsbnb.alinityapp.com/client/publicdirectory",
    },
    "NL": {
        "name_en": "Newfoundland and Labrador", "name_fr": "Terre-Neuve-et-Labrador",
        "regulator_name_en": "Law Society of Newfoundland and Labrador – Find a Lawyer",
        "regulator_name_fr": "Law Society of Newfoundland and Labrador – trouver un avocat",
        "regulator_url": "https://lsnl.ca/public/finding-a-lawyer/",
    },
    "NS": {
        "name_en": "Nova Scotia", "name_fr": "Nouvelle-Écosse",
        "regulator_name_en": "Nova Scotia Barristers' Society – Lawyer Search",
        "regulator_name_fr": "Nova Scotia Barristers’ Society – recherche d’avocats",
        "regulator_url": "https://members.nsbs.org/NSBSMember/NSBSWEB/Lawyer_Search/Search_Page.aspx",
    },
    "ON": {
        "name_en": "Ontario", "name_fr": "Ontario",
        "regulator_name_en": "Law Society of Ontario – Lawyer and Paralegal Referral Service",
        "regulator_name_fr": "Barreau de l’Ontario – service de référence des avocats et parajuristes",
        "regulator_url": "https://lso.ca/public-resources/finding-a-lawyer-or-paralegal/law-society-referral-service",
    },
    "PE": {
        "name_en": "Prince Edward Island", "name_fr": "Île-du-Prince-Édouard",
        "regulator_name_en": "Law Society of Prince Edward Island – Find a Lawyer",
        "regulator_name_fr": "Law Society of Prince Edward Island – trouver un avocat",
        "regulator_url": "https://lawsocietypei.ca/find-a-lawyer",
    },
    "QC": {
        "name_en": "Quebec", "name_fr": "Québec",
        "regulator_name_en": "Barreau du Québec – Find a Lawyer",
        "regulator_name_fr": "Barreau du Québec – trouver un avocat",
        "regulator_url": "https://www.barreau.qc.ca/fr/trouver-un-avocat/",
    },
    "SK": {
        "name_en": "Saskatchewan", "name_fr": "Saskatchewan",
        "regulator_name_en": "Law Society of Saskatchewan – Public Directory",
        "regulator_name_fr": "Law Society of Saskatchewan – répertoire public",
        "regulator_url": "https://lss.alinityapp.com/client/publicdirectory",
    },
    "NT": {
        "name_en": "Northwest Territories", "name_fr": "Territoires du Nord-Ouest",
        "regulator_name_en": "Law Society of the Northwest Territories",
        "regulator_name_fr": "Law Society of the Northwest Territories",
        "regulator_url": "https://lawsociety.nt.ca/",
    },
    "NU": {
        "name_en": "Nunavut", "name_fr": "Nunavut",
        "regulator_name_en": "Law Society of Nunavut",
        "regulator_name_fr": "Law Society of Nunavut",
        "regulator_url": "https://lawsociety.nu.ca/",
    },
    "YT": {
        "name_en": "Yukon", "name_fr": "Yukon",
        "regulator_name_en": "Law Society of Yukon",
        "regulator_name_fr": "Law Society of Yukon",
        "regulator_url": "https://lawsocietyyukon.com/",
    },
}

# Jurisdiction cues used only to limit firm biographies to a plausible local connection.
JURISDICTION_TERMS = {
    "AB": ("alberta", "calgary", "edmonton", "red deer", "lethbridge"),
    "BC": ("british columbia", "vancouver", "victoria", "kelowna", "kamloops", "surrey"),
    "MB": ("manitoba", "winnipeg", "brandon"),
    "NB": ("new brunswick", "fredericton", "moncton", "saint john", "st john"),
    "NL": ("newfoundland and labrador", "st. john's", "st john's", "newfoundland", "labrador"),
    "NS": ("nova scotia", "halifax", "sydney", "dartmouth", "truro"),
    "ON": ("ontario", "toronto", "ottawa", "london", "hamilton", "kingston", "windsor", "waterloo", "guelph", "markham", "mississauga"),
    "PE": ("prince edward island", "charlottetown", "summerside"),
    "QC": ("quebec", "québec", "montreal", "montréal", "quebec city", "ville de québec", "sherbrooke", "trois-rivières"),
    "SK": ("saskatchewan", "saskatoon", "regina", "prince albert"),
    "NT": ("northwest territories", "nwt", "yellowknife"),
    "NU": ("nunavut", "iqaluit"),
    "YT": ("yukon", "whitehorse"),
}

