"""Shared legal-domain options and input normalisation for Mataba."""

EMPLOYMENT_LAW = "employment"
RESIDENTIAL_TENANT_LAW = "residential_tenant"
VALID_LEGAL_DOMAINS = {EMPLOYMENT_LAW, RESIDENTIAL_TENANT_LAW}


def normalise_legal_domain(value: str | None) -> str:
    """Return a supported legal-domain key; default safely to employment law."""
    candidate = (value or "").strip().lower()
    return candidate if candidate in VALID_LEGAL_DOMAINS else EMPLOYMENT_LAW
