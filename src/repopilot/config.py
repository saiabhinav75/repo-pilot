"""Environment-driven settings (API keys, model id, size limits)."""

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Environment-driven settings. The model id is config, never hard-coded in logic."""

    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    anthropic_api_key: str = ""
    github_token: str = ""
    github_repository: str = ""  # "owner/repo"
    repopilot_model: str = "claude-sonnet-5-5"
    repopilot_max_tokens: int = 4096
    repopilot_max_diff_chars: int = 60_000


def get_settings() -> Settings:
    return Settings()
