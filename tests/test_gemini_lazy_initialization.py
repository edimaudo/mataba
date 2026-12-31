import importlib
import os
import sys
import types as py_types
import unittest
from unittest.mock import patch


class GeminiLazyInitializationTests(unittest.TestCase):
    def setUp(self):
        # Mock the optional SDK in this test environment. The production app still
        # uses google-genai from requirements.txt; this test only checks import timing.
        fake_google = py_types.ModuleType("google")
        fake_genai = py_types.ModuleType("google.genai")
        fake_sdk_types = py_types.ModuleType("google.genai.types")
        self.client_constructions = []
        fake_genai.Client = lambda **kwargs: self.client_constructions.append(kwargs) or object()
        fake_genai.types = fake_sdk_types
        fake_google.genai = fake_genai
        self.modules_patch = patch.dict(sys.modules, {
            "google": fake_google,
            "google.genai": fake_genai,
            "google.genai.types": fake_sdk_types,
        })
        self.modules_patch.start()
        sys.modules.pop("agents", None)
        self.agents = importlib.import_module("agents")

    def tearDown(self):
        sys.modules.pop("agents", None)
        self.modules_patch.stop()

    def test_import_does_not_require_api_key(self):
        # Importing agents above must not construct a Gemini client or require a key.
        self.assertTrue(callable(self.agents.audit_contract))
        self.assertTrue(callable(self.agents.ask_qa))
        self.assertEqual(self.client_constructions, [])

    def test_missing_key_is_reported_only_when_ai_client_is_requested(self):
        with patch.dict(os.environ, {"GEMINI_API_KEY": ""}, clear=False):
            with patch.object(self.agents, "_client", None):
                with patch.object(self.agents, "_client_api_key", None):
                    with self.assertRaises(self.agents.GeminiNotConfiguredError) as context:
                        self.agents._get_gemini_client()
        self.assertIn("Mataba's AI features are not configured", str(context.exception))


if __name__ == "__main__":
    unittest.main()
