from functools import lru_cache
from typing import Literal

from pydantic import Field, PostgresDsn
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Process configuration, read from environment variables only.

    Locally the Makefile loads the repo-root .env before starting the process,
    mirroring services/api. Validation runs on construction, so a missing or
    malformed variable fails at startup rather than on first use.
    """

    # validate_by_name: lets tests build Settings(database_url=...) explicitly.
    model_config = SettingsConfigDict(extra="ignore", frozen=True, validate_by_name=True)

    environment: Literal["development", "test", "production"] = Field(
        default="development", validation_alias="NODE_ENV"
    )
    # repr=False: the DSN embeds the password and settings objects end up in logs.
    database_url: PostgresDsn = Field(validation_alias="DATABASE_URL", repr=False)


@lru_cache
def get_settings() -> Settings:
    return Settings()  # type: ignore[call-arg]  # fields are populated from the environment
