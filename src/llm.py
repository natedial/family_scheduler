"""LLM provider configuration and client setup."""

import os
from dataclasses import dataclass, field
from typing import Any, Mapping

DEFAULT_OPENROUTER_BASE_URL = "https://openrouter.ai/api/v1"


@dataclass(frozen=True)
class ProviderDefinition:
    provider_type: str
    api_key_env: str
    default_model: str
    token_parameter: str
    base_url: str | None = None
    headers: dict[str, str] = field(default_factory=dict)


@dataclass(frozen=True)
class LLMSettings:
    profile: str | None
    provider: str
    provider_type: str
    api_key: str
    model: str
    max_tokens: int
    token_parameter: str
    timeout_seconds: float
    base_url: str | None = None
    headers: dict[str, str] = field(default_factory=dict)


DEFAULT_PROVIDER_DEFINITIONS: dict[str, ProviderDefinition] = {
    "anthropic": ProviderDefinition(
        provider_type="anthropic",
        api_key_env="ANTHROPIC_API_KEY",
        default_model="claude-sonnet-4-6",
        token_parameter="max_tokens",
    ),
    "openai": ProviderDefinition(
        provider_type="openai_compatible",
        api_key_env="OPENAI_API_KEY",
        default_model="gpt-5",
        token_parameter="max_completion_tokens",
    ),
    "openrouter": ProviderDefinition(
        provider_type="openai_compatible",
        api_key_env="OPENROUTER_API_KEY",
        default_model="openai/gpt-5",
        token_parameter="max_tokens",
        base_url=DEFAULT_OPENROUTER_BASE_URL,
    ),
}


def _normalize_openai_base_url(base_url: str | None) -> str | None:
    if not base_url:
        return None

    normalized = base_url.rstrip("/")
    if normalized.endswith("/chat/completions"):
        normalized = normalized[: -len("/chat/completions")]
    return normalized


def _normalize_headers(headers: Mapping[str, str] | None) -> dict[str, str]:
    if not headers:
        return {}

    normalized = {key: value for key, value in headers.items() if value}
    if "X-OpenRouter-Title" not in normalized and "X-Title" in normalized:
        normalized["X-OpenRouter-Title"] = normalized.pop("X-Title")
    return normalized


def _provider_definition_from_config(provider: str, llm_config: Mapping[str, Any]) -> ProviderDefinition:
    defaults = DEFAULT_PROVIDER_DEFINITIONS.get(provider)
    provider_config = dict(llm_config.get("providers", {}).get(provider, {}))

    if defaults is None and not provider_config:
        supported = ", ".join(sorted(DEFAULT_PROVIDER_DEFINITIONS))
        raise ValueError(f"Unknown provider: {provider!r}. Supported providers: {supported}.")

    provider_type = provider_config.get(
        "type",
        defaults.provider_type if defaults else "openai_compatible",
    )
    api_key_env = provider_config.get(
        "api_key_env",
        defaults.api_key_env if defaults else None,
    )
    default_model = provider_config.get(
        "default_model",
        defaults.default_model if defaults else None,
    )
    token_parameter = provider_config.get(
        "token_parameter",
        defaults.token_parameter if defaults else "max_tokens",
    )
    base_url = provider_config.get(
        "base_url",
        defaults.base_url if defaults else None,
    )
    headers = _normalize_headers(provider_config.get("headers"))

    if provider == "openrouter":
        base_url = llm_config.get("openrouter_base_url", base_url)
        if llm_config.get("openrouter_site_url") and "HTTP-Referer" not in headers:
            headers["HTTP-Referer"] = llm_config["openrouter_site_url"]
        if llm_config.get("openrouter_site_name") and "X-OpenRouter-Title" not in headers:
            headers["X-OpenRouter-Title"] = llm_config["openrouter_site_name"]

    if not api_key_env:
        raise ValueError(f"Provider {provider!r} is missing an api_key_env setting.")
    if not default_model:
        raise ValueError(f"Provider {provider!r} is missing a default_model setting.")

    if provider_type == "openai_compatible":
        base_url = _normalize_openai_base_url(base_url)

    return ProviderDefinition(
        provider_type=provider_type,
        api_key_env=api_key_env,
        default_model=default_model,
        token_parameter=token_parameter,
        base_url=base_url,
        headers=headers,
    )


def _resolve_effective_llm_config(llm_config: Mapping[str, Any]) -> tuple[dict[str, Any], str | None]:
    effective_config = dict(llm_config)
    profiles = llm_config.get("profiles", {})
    profile = os.environ.get("LLM_PROFILE", llm_config.get("profile"))

    if profile:
        if profile not in profiles:
            available = ", ".join(sorted(profiles)) or "<none>"
            raise ValueError(f"Unknown llm profile: {profile!r}. Available profiles: {available}.")
        profile_config = dict(profiles[profile])
        effective_config.update(profile_config)

    provider_override = os.environ.get("LLM_PROVIDER")
    if provider_override:
        effective_config["provider"] = provider_override

    model_override = os.environ.get("LLM_MODEL")
    if model_override:
        effective_config["model"] = model_override

    effective_config["providers"] = llm_config.get("providers", {})
    effective_config["profiles"] = profiles
    return effective_config, profile


def resolve_llm_settings(llm_config: Mapping[str, Any]) -> LLMSettings:
    effective_config, profile = _resolve_effective_llm_config(llm_config)
    provider = effective_config.get("provider", "anthropic")
    definition = _provider_definition_from_config(provider, effective_config)

    api_key = os.environ.get(definition.api_key_env)
    if not api_key:
        raise EnvironmentError(f"{definition.api_key_env} not set")

    return LLMSettings(
        profile=profile,
        provider=provider,
        provider_type=definition.provider_type,
        api_key=api_key,
        model=effective_config.get("model", definition.default_model),
        max_tokens=effective_config.get("max_tokens", 1024),
        token_parameter=definition.token_parameter,
        timeout_seconds=effective_config.get("timeout_seconds", 60.0),
        base_url=definition.base_url,
        headers=definition.headers,
    )
