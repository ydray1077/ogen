from functools import lru_cache

from pydantic import field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    database_url: str
    # "frontend:<secret>,agent:<secret>"
    service_tokens: str

    @field_validator("service_tokens")
    @classmethod
    def _parse_check(cls, v: str) -> str:
        if not parse_tokens(v):
            raise ValueError("SERVICE_TOKENS must look like 'name:secret,name:secret'")
        return v

    @property
    def tokens(self) -> dict[str, str]:
        """secret -> service name"""
        return parse_tokens(self.service_tokens)


def parse_tokens(raw: str) -> dict[str, str]:
    out: dict[str, str] = {}
    for part in raw.split(","):
        name, sep, secret = part.strip().partition(":")
        if not sep or not name or len(secret) < 8:
            return {}
        out[secret] = name
    return out


@lru_cache
def settings() -> Settings:
    return Settings()
