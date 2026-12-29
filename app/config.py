"""Runtime settings, read from environment variables (12-factor)."""

from functools import lru_cache

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_prefix="AGENTOPS_", extra="ignore")

    database_url: str | None = None      # None: in-memory store (tests, local demo)
    model_provider: str = "offline"      # the readiness summary is a deterministic template
    aws_region: str = "us-east-1"
    stage_state_machine_arn: str = ""    # Step Functions stage flow (adapter only; not used in tests)


@lru_cache
def get_settings() -> Settings:
    return Settings()
