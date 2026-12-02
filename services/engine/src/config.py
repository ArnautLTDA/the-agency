"""Validação inicial de configuração do Engine-Core."""

from pathlib import Path

from dotenv import load_dotenv
from pydantic import Field, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

ENV_FILE = Path(__file__).resolve().parents[1] / ".env"


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=ENV_FILE, extra="ignore")

    gemini_api_key: str
    agency_secret_key: str
    max_concurrent_agents: int = Field(default=3, gt=0)

    @field_validator("gemini_api_key", "agency_secret_key")
    @classmethod
    def must_not_be_blank(cls, value: str) -> str:
        if not value.strip():
            raise ValueError("valor obrigatorio")
        return value


def load_settings() -> Settings:
    # A autenticacao compartilhada tambem consulta as variaveis do processo.
    # Variaveis ja definidas tem prioridade sobre o arquivo .env.
    load_dotenv(ENV_FILE, override=False)
    return Settings()
