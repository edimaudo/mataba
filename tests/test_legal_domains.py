import unittest
from legal_domains import EMPLOYMENT_LAW, RESIDENTIAL_TENANT_LAW, normalise_legal_domain
from residential_tenancy_data import RESIDENTIAL_TENANCY_LAWS, residential_tenancy_context


class LegalDomainTests(unittest.TestCase):
    def test_supported_domains_and_safe_default(self):
        self.assertEqual(normalise_legal_domain("employment"), EMPLOYMENT_LAW)
        self.assertEqual(normalise_legal_domain("residential_tenant"), RESIDENTIAL_TENANT_LAW)
        self.assertEqual(normalise_legal_domain("unknown"), EMPLOYMENT_LAW)
        self.assertEqual(normalise_legal_domain(None), EMPLOYMENT_LAW)

    def test_reference_covers_all_canadian_jurisdictions(self):
        expected = {"AB", "BC", "MB", "NB", "NL", "NS", "ON", "PE", "QC", "SK", "NT", "NU", "YT"}
        self.assertEqual(set(RESIDENTIAL_TENANCY_LAWS), expected)

    def test_context_uses_requested_jurisdiction_and_universal_rules(self):
        ontario = residential_tenancy_context("ON")
        self.assertIn("Landlord and Tenant Board (LTB)", ontario)
        self.assertIn("units first occupied after November 15, 2018", ontario)
        self.assertIn("Self-help evictions are illegal", ontario)
        self.assertIn("No deposit permitted", residential_tenancy_context("QC"))


if __name__ == "__main__":
    unittest.main()
