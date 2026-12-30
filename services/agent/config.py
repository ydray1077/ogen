from functools import lru_cache

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")
    records_url: str
    knowledge_url: str
    records_token: str      # the agent's token at records
    knowledge_token: str    # the agent's token at knowledge
    service_tokens: str     # who may call the agent: "frontend:<secret>"
    # Assessments and plans. The course's AWS account blocks Sonnet and above (policy deny-bedrock-above-sonnet).
    plan_model: str = "us.anthropic.claude-haiku-5-5"
    suggest_model: str = "us.anthropic.claude-haiku-5-5"   # role suggestions in the incident form: fast and short
    names_url: str | None = None           # Ollama on our own machine; without it, only names in the records are replaced
    names_model: str = "gemma4:e2b"        # finds nicknames, parents and others in free text (eval/run_names.py)
    queue_url: str | None = None
    aws_region: str = "us-east-1"
    langfuse_public_key: str | None = None
    langfuse_secret_key: str | None = None
    langfuse_host: str | None = None

    @property
    def tokens(self) -> dict[str, str]:
        out = {}
        for part in self.service_tokens.split(","):
            name, _, secret = part.strip().partition(":")
            if name and len(secret) >= 8:
                out[secret] = name
        return out


@lru_cache
def settings() -> Settings:
    return Settings()
