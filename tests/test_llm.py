import os
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))

from llm import DEFAULT_OPENROUTER_BASE_URL, resolve_llm_settings


class ResolveLLMSettingsTests(unittest.TestCase):
    def setUp(self):
        self.original_env = os.environ.copy()

    def tearDown(self):
        os.environ.clear()
        os.environ.update(self.original_env)

    def test_openai_provider_uses_provider_map(self):
        os.environ["OPENAI_API_KEY"] = "test-key"

        settings = resolve_llm_settings(
            {
                "provider": "openai",
                "model": "gpt-5.5",
                "max_tokens": 2048,
                "timeout_seconds": 15,
                "providers": {
                    "openai": {
                        "api_key_env": "OPENAI_API_KEY",
                    }
                },
            }
        )

        self.assertEqual(settings.provider, "openai")
        self.assertEqual(settings.provider_type, "openai_compatible")
        self.assertEqual(settings.api_key, "test-key")
        self.assertEqual(settings.model, "gpt-5.5")
        self.assertEqual(settings.max_tokens, 2048)
        self.assertEqual(settings.token_parameter, "max_completion_tokens")
        self.assertEqual(settings.timeout_seconds, 15)
        self.assertIsNone(settings.base_url)
        self.assertEqual(settings.headers, {})

    def test_profile_selects_provider_and_model(self):
        os.environ["OPENROUTER_API_KEY"] = "router-key"

        settings = resolve_llm_settings(
            {
                "profile": "fast",
                "profiles": {
                    "fast": {
                        "provider": "openrouter",
                        "model": "openai/gpt-4.1-mini",
                        "max_tokens": 777,
                    }
                },
            }
        )

        self.assertEqual(settings.profile, "fast")
        self.assertEqual(settings.provider, "openrouter")
        self.assertEqual(settings.model, "openai/gpt-4.1-mini")
        self.assertEqual(settings.max_tokens, 777)

    def test_provider_default_model_is_used_when_model_is_omitted(self):
        os.environ["OPENAI_API_KEY"] = "test-key"

        settings = resolve_llm_settings({"provider": "openai"})

        self.assertEqual(settings.model, "gpt-5")

    def test_openrouter_legacy_settings_are_normalized(self):
        os.environ["OPENROUTER_API_KEY"] = "router-key"

        settings = resolve_llm_settings(
            {
                "provider": "openrouter",
                "openrouter_base_url": "https://openrouter.ai/api/v1/chat/completions",
                "openrouter_site_url": "https://example.com",
                "openrouter_site_name": "Family Scheduler",
            }
        )

        self.assertEqual(settings.api_key, "router-key")
        self.assertEqual(settings.base_url, DEFAULT_OPENROUTER_BASE_URL)
        self.assertEqual(settings.token_parameter, "max_tokens")
        self.assertEqual(settings.headers["HTTP-Referer"], "https://example.com")
        self.assertEqual(settings.headers["X-OpenRouter-Title"], "Family Scheduler")

    def test_openrouter_header_alias_is_upgraded(self):
        os.environ["OPENROUTER_API_KEY"] = "router-key"

        settings = resolve_llm_settings(
            {
                "provider": "openrouter",
                "providers": {
                    "openrouter": {
                        "headers": {
                            "X-Title": "Legacy Header",
                        }
                    }
                },
            }
        )

        self.assertNotIn("X-Title", settings.headers)
        self.assertEqual(settings.headers["X-OpenRouter-Title"], "Legacy Header")

    def test_env_overrides_profile_selection(self):
        os.environ["OPENAI_API_KEY"] = "test-key"
        os.environ["LLM_PROFILE"] = "openai_profile"
        os.environ["LLM_MODEL"] = "gpt-5.5"

        settings = resolve_llm_settings(
            {
                "profile": "ignored_profile",
                "profiles": {
                    "ignored_profile": {
                        "provider": "anthropic",
                        "model": "claude-sonnet-4-6",
                    },
                    "openai_profile": {
                        "provider": "openai",
                    },
                },
            }
        )

        self.assertEqual(settings.profile, "openai_profile")
        self.assertEqual(settings.provider, "openai")
        self.assertEqual(settings.model, "gpt-5.5")


if __name__ == "__main__":
    unittest.main()
