"""Source configuration for Mataba's general Canadian Lawyer Directory.

The directory discovers lawyer biographies from public, firm-wide team pages.
It does not scrape regulator membership databases and is not exhaustive.
"""

MAX_LAWYERS_PER_JURISDICTION = 60
SOURCE_CACHE_SECONDS = 1800

ALL_PROVINCES = ("AB", "BC", "MB", "NB", "NL", "NS", "ON", "PE", "QC", "SK", "NT", "NU", "YT")
ATLANTIC_PROVINCES = ("NB", "NL", "NS", "PE")

# These are broad team pages, not employment-practice landing pages. The service
# extracts only lawyers with individual public profiles and explicit jurisdiction
# signals; users must verify current practising status with the regulator.
PROFILE_SOURCES = {
    "mlt_aikins": {
        "name_en": "MLT Aikins – Our People",
        "name_fr": "MLT Aikins – notre équipe",
        "firm_en": "MLT Aikins LLP",
        "listing_url": "https://www.mltaikins.com/people/",
        "profile_prefixes": ("/people/",),
        "jurisdictions": ALL_PROVINCES,
        "max_candidates": 90,
    },
    "stewart_mckelvey": {
        "name_en": "Stewart McKelvey – Our Team",
        "name_fr": "Stewart McKelvey – notre équipe",
        "firm_en": "Stewart McKelvey",
        "listing_url": "https://stewartmckelvey.com/our-team/",
        "profile_prefixes": ("/our-team/", "/people/"),
        "jurisdictions": ATLANTIC_PROVINCES,
        "max_candidates": 80,
    },
    "sorbara_ontario": {
        "name_en": "SorbaraLAW – Our Team",
        "name_fr": "SorbaraLAW – notre équipe",
        "firm_en": "SorbaraLAW",
        "listing_url": "https://www.sorbaralaw.com/our-team/",
        "profile_prefixes": ("/lawyer/",),
        "jurisdictions": ("ON",),
        "max_candidates": 70,
    },
    "langlois_quebec": {
        "name_en": "Langlois – Our Team",
        "name_fr": "Langlois – notre équipe",
        "firm_en": "Langlois Lawyers",
        "listing_url": "https://langlois.ca/en/team/",
        "profile_prefixes": ("/en/team/", "/en/lawyers/", "/en/professionals/"),
        "jurisdictions": ("QC",),
        "max_candidates": 80,
    },
    "lawson_lundell": {
        "name_en": "Lawson Lundell – Team",
        "name_fr": "Lawson Lundell – équipe",
        "firm_en": "Lawson Lundell LLP",
        "listing_url": "https://www.lawsonlundell.com/team",
        "profile_prefixes": ("/bio/",),
        "jurisdictions": ("AB", "BC", "NT"),
        "max_candidates": 90,
    },
}

JURISDICTIONS = {
    "AB": {
        "name_en": "Alberta", "name_fr": "Alberta",
        "regulator_name_en": "Law Society of Alberta – Find a Lawyer",
        "regulator_name_fr": "Law Society of Alberta – trouver un avocat",
        "regulator_url": "https://www.lawsociety.ab.ca/public/findalawyer/",
        "source_ids": ("mlt_aikins", "lawson_lundell"),
    },
    "BC": {
        "name_en": "British Columbia", "name_fr": "Colombie-Britannique",
        "regulator_name_en": "Law Society of British Columbia – Lawyer Directory",
        "regulator_name_fr": "Law Society of British Columbia – répertoire des avocats",
        "regulator_url": "https://www.lawsociety.bc.ca/lsbc/apps/lkup/directory/mbr-search.cfm",
        "source_ids": ("mlt_aikins", "lawson_lundell"),
    },
    "MB": {
        "name_en": "Manitoba", "name_fr": "Manitoba",
        "regulator_name_en": "Law Society of Manitoba – Lawyer Lookup",
        "regulator_name_fr": "Law Society of Manitoba – recherche d’avocats",
        "regulator_url": "https://portal.lawsociety.mb.ca/lookup/",
        "source_ids": ("mlt_aikins",),
    },
    "NB": {
        "name_en": "New Brunswick", "name_fr": "Nouveau-Brunswick",
        "regulator_name_en": "Law Society of New Brunswick – Public Directory",
        "regulator_name_fr": "Barreau du Nouveau-Brunswick – répertoire public",
        "regulator_url": "https://lsbnb.alinityapp.com/client/publicdirectory",
        "source_ids": ("stewart_mckelvey", "mlt_aikins"),
    },
    "NL": {
        "name_en": "Newfoundland and Labrador", "name_fr": "Terre-Neuve-et-Labrador",
        "regulator_name_en": "Law Society of Newfoundland and Labrador – Find a Lawyer",
        "regulator_name_fr": "Law Society of Newfoundland and Labrador – trouver un avocat",
        "regulator_url": "https://lsnl.ca/public/finding-a-lawyer/",
        "source_ids": ("stewart_mckelvey", "mlt_aikins"),
    },
    "NS": {
        "name_en": "Nova Scotia", "name_fr": "Nouvelle-Écosse",
        "regulator_name_en": "Nova Scotia Barristers' Society – Lawyer Search",
        "regulator_name_fr": "Nova Scotia Barristers’ Society – recherche d’avocats",
        "regulator_url": "https://members.nsbs.org/NSBSMember/NSBSWEB/Lawyer_Search/Search_Page.aspx",
        "source_ids": ("stewart_mckelvey", "mlt_aikins"),
    },
    "ON": {
        "name_en": "Ontario", "name_fr": "Ontario",
        "regulator_name_en": "Law Society of Ontario – Lawyer and Paralegal Referral Service",
        "regulator_name_fr": "Barreau de l’Ontario – service de référence des avocats et parajuristes",
        "regulator_url": "https://lso.ca/public-resources/finding-a-lawyer-or-paralegal/law-society-referral-service",
        "source_ids": ("sorbara_ontario", "mlt_aikins"),
    },
    "PE": {
        "name_en": "Prince Edward Island", "name_fr": "Île-du-Prince-Édouard",
        "regulator_name_en": "Law Society of Prince Edward Island – Find a Lawyer",
        "regulator_name_fr": "Law Society of Prince Edward Island – trouver un avocat",
        "regulator_url": "https://lawsocietypei.ca/find-a-lawyer",
        "source_ids": ("stewart_mckelvey", "mlt_aikins"),
    },
    "QC": {
        "name_en": "Quebec", "name_fr": "Québec",
        "regulator_name_en": "Barreau du Québec – Find a Lawyer",
        "regulator_name_fr": "Barreau du Québec – trouver un avocat",
        "regulator_url": "https://www.barreau.qc.ca/fr/trouver-un-avocat/",
        "source_ids": ("langlois_quebec", "mlt_aikins"),
    },
    "SK": {
        "name_en": "Saskatchewan", "name_fr": "Saskatchewan",
        "regulator_name_en": "Law Society of Saskatchewan – Public Directory",
        "regulator_name_fr": "Law Society of Saskatchewan – répertoire public",
        "regulator_url": "https://lss.alinityapp.com/client/publicdirectory",
        "source_ids": ("mlt_aikins",),
    },
    "NT": {
        "name_en": "Northwest Territories", "name_fr": "Territoires du Nord-Ouest",
        "regulator_name_en": "Law Society of the Northwest Territories",
        "regulator_name_fr": "Law Society of the Northwest Territories",
        "regulator_url": "https://lawsociety.nt.ca/",
        "source_ids": ("lawson_lundell", "mlt_aikins"),
    },
    "NU": {
        "name_en": "Nunavut", "name_fr": "Nunavut",
        "regulator_name_en": "Law Society of Nunavut",
        "regulator_name_fr": "Law Society of Nunavut",
        "regulator_url": "https://lawsociety.nu.ca/",
        "source_ids": ("mlt_aikins",),
    },
    "YT": {
        "name_en": "Yukon", "name_fr": "Yukon",
        "regulator_name_en": "Law Society of Yukon",
        "regulator_name_fr": "Law Society of Yukon",
        "regulator_url": "https://lawsocietyyukon.com/",
        "source_ids": ("mlt_aikins",),
    },
}

# Jurisdiction cues used only to limit firm biographies to a plausible local connection.
JURISDICTION_TERMS = {
    "AB": ("alberta", "calgary", "edmonton", "red deer", "lethbridge"),
    "BC": ("british columbia", "vancouver", "victoria", "kelowna", "kamloops", "surrey"),
    "MB": ("manitoba", "winnipeg", "brandon"),
    "NB": ("new brunswick", "fredericton", "moncton", "saint john", "st. john"),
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
