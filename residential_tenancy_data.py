"""Structured residential-tenancy facts transcribed from the supplied reference.

This is a concise reference summary, not a substitute for current legislation or
tribunal guidance. Do not infer statutory sections or rules that are not listed.
"""

RESIDENTIAL_TENANCY_LAWS = {
    "AB": {
        "jurisdiction": "Alberta",
        "legislation": "Residential Tenancies Act",
        "dispute_body": "Residential Tenancy Dispute Resolution Service (RTDRS)",
        "rent_increase": "No statutory cap; rent may be increased once every 365 days with notice.",
        "maximum_deposit": "1 month's rent",
    },
    "BC": {
        "jurisdiction": "British Columbia",
        "legislation": "Residential Tenancy Act",
        "dispute_body": "Residential Tenancy Branch (RTB)",
        "rent_increase": "Annual inflation-linked cap set by the province.",
        "maximum_deposit": "0.5 month's rent, plus 0.5 month for pet damage.",
    },
    "MB": {
        "jurisdiction": "Manitoba",
        "legislation": "The Residential Tenancies Act",
        "dispute_body": "Residential Tenancies Branch (RTB)",
        "rent_increase": "Annual provincial guideline; some newer or high-rent exemptions apply.",
        "maximum_deposit": "0.5 month's rent, plus 0.5 month for pet damage.",
    },
    "NB": {
        "jurisdiction": "New Brunswick",
        "legislation": "Residential Tenancies Act",
        "dispute_body": "Tenant and Landlord Relations Office (TLRO)",
        "rent_increase": "3% annual cap introduced in February 2025.",
        "maximum_deposit": "1 month's rent; held by the province.",
    },
    "NL": {
        "jurisdiction": "Newfoundland and Labrador",
        "legislation": "Residential Tenancies Act, 2018",
        "dispute_body": "Residential Tenancies Office (Service NL)",
        "rent_increase": "No statutory cap; increases may occur once every 12 months with 6 months' notice.",
        "maximum_deposit": "0.75 month's rent",
    },
    "NS": {
        "jurisdiction": "Nova Scotia",
        "legislation": "Residential Tenancies Act",
        "dispute_body": "Residential Tenancies Program",
        "rent_increase": "5% annual cap through December 31, 2027.",
        "maximum_deposit": "0.5 month's rent",
    },
    "ON": {
        "jurisdiction": "Ontario",
        "legislation": "Residential Tenancies Act, 2006",
        "dispute_body": "Landlord and Tenant Board (LTB)",
        "rent_increase": "Annual provincial guideline; units first occupied after November 15, 2018 are exempt.",
        "maximum_deposit": "1 month's rent (last month's rent only)",
    },
    "PE": {
        "jurisdiction": "Prince Edward Island",
        "legislation": "Residential Tenancy Act",
        "dispute_body": "Residential Tenancy Office (IRAC)",
        "rent_increase": "Annual guideline set by the Director of Residential Tenancy.",
        "maximum_deposit": "1 month's rent",
    },
    "QC": {
        "jurisdiction": "Quebec",
        "legislation": "Civil Code of Québec and Act respecting the Tribunal administratif du logement",
        "dispute_body": "Tribunal administratif du logement (TAL)",
        "rent_increase": "Regulated. Tenants may refuse increases; the TAL sets the rate using calculation criteria.",
        "maximum_deposit": "No deposit permitted; landlords may ask only for the first month's rent in advance.",
    },
    "SK": {
        "jurisdiction": "Saskatchewan",
        "legislation": "The Residential Tenancies Act, 2006",
        "dispute_body": "Office of Residential Tenancies (ORT)",
        "rent_increase": "No statutory cap; notice rules depend on tenancy type.",
        "maximum_deposit": "1 month's rent",
    },
    "NT": {
        "jurisdiction": "Northwest Territories",
        "legislation": "Residential Tenancies Act",
        "dispute_body": "Rental Office",
        "rent_increase": "No statutory cap; increases may occur once every 12 months with 3 months' notice.",
        "maximum_deposit": "1 month's rent",
    },
    "NU": {
        "jurisdiction": "Nunavut",
        "legislation": "Residential Tenancies Act",
        "dispute_body": "Residential Tenancies Office",
        "rent_increase": "No statutory cap; increases may occur once every 12 months with 3 months' notice.",
        "maximum_deposit": "1 month's rent",
    },
    "YT": {
        "jurisdiction": "Yukon",
        "legislation": "Residential Landlord and Tenant Act",
        "dispute_body": "Residential Tenancies Office (RTO)",
        "rent_increase": "CPI-based cap; minimum 1% and maximum 5%, depending on the annual regulation.",
        "maximum_deposit": "1 month's rent",
    },
}

UNIVERSAL_RESIDENTIAL_TENANCY_RULES = (
    "Statutory supremacy: landlords and tenants cannot contract out of statutory rights; "
    "a lease clause that contradicts provincial or territorial law is void.",
    "Self-help evictions are illegal across Canada: a landlord cannot change locks, seize "
    "tenant property, or shut off utilities to force a tenant out without a formal order "
    "from the local tribunal or court.",
    "Common exemptions identified in the supplied reference: situations where the tenant "
    "shares a kitchen or bathroom with the property owner, short-term vacation rentals, "
    "hotels, and student dormitories.",
)


def residential_tenancy_context(province_code: str) -> str:
    """Build the source context for one province or territory."""
    code = (province_code or "ON").upper()
    info = RESIDENTIAL_TENANCY_LAWS.get(code, RESIDENTIAL_TENANCY_LAWS["ON"])
    lines = [
        f"Jurisdiction: {info['jurisdiction']}",
        f"Governing legislation: {info['legislation']}",
        f"Dispute body: {info['dispute_body']}",
        f"Rent increase rule in the supplied reference: {info['rent_increase']}",
        f"Maximum deposit in the supplied reference: {info['maximum_deposit']}",
        "Canada-wide rules in the supplied reference:",
    ]
    lines.extend(f"- {rule}" for rule in UNIVERSAL_RESIDENTIAL_TENANCY_RULES)
    return "\n".join(lines)
