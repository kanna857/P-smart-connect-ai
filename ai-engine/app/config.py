"""Server-side configuration for SmartConnect AI Engine.

API keys and provider credentials live strictly in server-side environment
variables and are NEVER serialized to mobile clients or public endpoints.
"""

from functools import lru_cache
from typing import Literal

from pydantic import SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict

LLMProviderMode = Literal[
    "auto",
    "rule_based",
    "none",
    "openai",
    "openai_compatible",
    "gemini",
]

_PLACEHOLDER_MARKERS = (
    "placeholder",
    "your-ai-provider",
    "your-openai",
    "your-gemini",
    "changeme",
)


def _extract_real_secret(secret: SecretStr | None) -> str | None:
    if not secret:
        return None
    raw = secret.get_secret_value().strip()
    if not raw:
        return None
    lowered = raw.lower()
    if any(marker in lowered for marker in _PLACEHOLDER_MARKERS):
        return None
    return raw


class AIEngineSettings(BaseSettings):
    """Pydantic settings for AI Engine OCR and LLM extraction providers."""

    model_config = SettingsConfigDict(
        env_file=(".env", "../.env"),
        env_file_encoding="utf-8",
        case_sensitive=False,
        extra="ignore",
    )

    ai_llm_provider: LLMProviderMode = "auto"
    ai_provider_api_key: SecretStr | None = None
    openai_api_key: SecretStr | None = None
    gemini_api_key: SecretStr | None = None
    ai_llm_base_url: str | None = None
    ai_llm_model: str | None = None
    ai_extraction_timeout_seconds: float = 15.0
    ai_llm_max_chars: int = 4000
    ai_llm_temperature: float = 0.0
    ai_send_layout_boxes: bool = True

    def resolve_llm_connection(self) -> tuple[str, str, str, str] | None:
        """Return `(provider_kind, api_key, base_url, model)` if an LLM provider is active.

        Returns `None` when cloud AI is disabled (`rule_based` / `none`) or when
        no non-placeholder API key is configured, triggering automatic fallback
        to `RuleBasedContactExtractor`.
        """
        mode = self.ai_llm_provider
        if mode in ("rule_based", "none"):
            return None

        openai_key = _extract_real_secret(self.openai_api_key)
        gemini_key = _extract_real_secret(self.gemini_api_key)
        generic_key = _extract_real_secret(self.ai_provider_api_key)

        resolved_kind: str | None = None
        api_key: str | None = None

        if mode == "openai":
            api_key = openai_key or generic_key
            resolved_kind = "openai" if api_key else None
        elif mode == "openai_compatible":
            api_key = generic_key or openai_key
            resolved_kind = "openai_compatible" if api_key else None
        elif mode == "gemini":
            api_key = gemini_key or generic_key
            resolved_kind = "gemini" if api_key else None
        else:
            # auto selection based on available server-side credentials
            if openai_key:
                resolved_kind = "openai"
                api_key = openai_key
            elif gemini_key:
                resolved_kind = "gemini"
                api_key = gemini_key
            elif generic_key:
                if generic_key.startswith("AIza"):
                    resolved_kind = "gemini"
                elif self.ai_llm_base_url:
                    resolved_kind = "openai_compatible"
                else:
                    resolved_kind = "openai"
                api_key = generic_key

        if not resolved_kind or not api_key:
            return None

        if resolved_kind == "gemini":
            base_url = (
                self.ai_llm_base_url or "https://generativelanguage.googleapis.com/v1beta"
            ).rstrip("/")
            model = self.ai_llm_model or "gemini-2.0-flash"
        else:
            base_url = (self.ai_llm_base_url or "https://api.openai.com/v1").rstrip("/")
            model = self.ai_llm_model or "gpt-4o-mini"

        return resolved_kind, api_key, base_url, model

    @property
    def has_real_llm_config(self) -> bool:
        return self.resolve_llm_connection() is not None


@lru_cache
def get_ai_engine_settings() -> AIEngineSettings:
    return AIEngineSettings()
