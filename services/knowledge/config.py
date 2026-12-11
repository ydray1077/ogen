from functools import lru_cache

from pydantic_settings import BaseSettings, SettingsConfigDict

EMBED_MODEL = "cohere.embed-multilingual-v3"
TAG_MODEL = "us.anthropic.claude-haiku-5-5"
EMBED_DIM = 1024
VISION_MODEL = "us.anthropic.claude-sonnet-5-5"   # reads Hebrew from scanned regulations


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")
    database_url: str
    service_tokens: str  # "agent:<secret>"
    aws_region: str = "us-east-1"

    @property
    def tokens(self) -> dict[str, str]:
        out = {}
        for part in self.service_tokens.split(","):
            name, _, secret = part.strip().partition(":")
            if name and len(secret) >= 8:
                out[secret] = name
        if not out:
            raise ValueError("SERVICE_TOKENS must look like 'name:secret'")
        return out


@lru_cache
def settings() -> Settings:
    return Settings()
