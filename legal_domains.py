"""Canonical legal-area IDs used across all Mataba workflows."""

EMPLOYMENT_LAW = "employment"
RESIDENTIAL_TENANT_LAW = "residential_tenant"
LEGAL_DOMAINS = (EMPLOYMENT_LAW, RESIDENTIAL_TENANT_LAW)
VALID_LEGAL_DOMAINS = frozenset(LEGAL_DOMAINS)


def normalise_legal_domain(value: str | None) -> str:
    candidate = (value or "").strip().lower()
    return candidate if candidate in VALID_LEGAL_DOMAINS else EMPLOYMENT_LAW
