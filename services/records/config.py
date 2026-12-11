from functools import lru_cache

from pydantic import field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    database_url: str
    # "frontend:<secret>,agent:<secret>"
    service_tokens: str
    # Services that may call without a staff member, and what they may do: "agent:student.view|assessment.write"
    service_permissions: str = "agent:student.view|assessment.write"
    queue_url: str | None = None
    sns_topic_arn: str | None = None
    aws_region: str = "us-east-1"
    # The knowledge service holds the school regulations; records only checks who may see or change them.
    knowledge_url: str | None = None
    knowledge_token: str | None = None

    @field_validator("service_tokens")
    @classmethod
    def _parse_check(cls, v: str) -> str:
        if not parse_tokens(v):
            raise ValueError("SERVICE_TOKENS must look like 'name:secret,name:secret'")
        return v

    @property
    def service_perms(self) -> dict[str, frozenset[str]]:
        out = {}
        for part in self.service_permissions.split(","):
            name, _, perms = part.strip().partition(":")
            if name:
                out[name] = frozenset(p for p in perms.split("|") if p)
        return out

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
