"""Configuration chargée depuis l'environnement (préfixe AION_)."""

from functools import lru_cache

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_prefix="AION_", env_file=".env", extra="ignore")

    env: str = "development"
    database_url: str = "postgresql+asyncpg://aion_app:aion_app@localhost:5432/aion"
    migration_database_url: str = "postgresql+asyncpg://aion_owner:aion_owner@localhost:5432/aion"
    redis_url: str = "redis://localhost:6379/0"

    jwt_secret: str = Field(default="dev-only-secret-change-me-0123456789", min_length=32)
    jwt_algorithm: str = "HS256"
    access_token_ttl_seconds: int = 900
    refresh_token_ttl_days: int = 30
    mfa_challenge_ttl_seconds: int = 300

    master_key: str = ""  # obligatoire : voir .env.example
    master_key_version: int = 1

    cors_origins: str = "http://localhost:3000,http://localhost:8081"

    # Adresse publique de l'application Web (liens envoyés par e-mail)
    web_app_url: str = "http://localhost:3000"
    password_reset_ttl_minutes: int = 30

    mail_backend: str = "console"  # memory | console | smtp
    mail_from: str = "AION <no-reply@localhost>"
    smtp_host: str = "localhost"
    smtp_port: int = 1025
    smtp_user: str = ""
    smtp_password: str = ""
    smtp_starttls: bool = False

    # Identifiants OAuth acceptés comme audience des jetons d'identité (séparés par des virgules)
    google_client_ids: str = ""
    apple_client_ids: str = ""

    # Client OAuth Google (type « Application Web ») pour lire l'agenda et les e-mails.
    # Vides : la page Connexions indique que Google n'est pas configuré.
    google_oauth_client_id: str = ""
    google_oauth_client_secret: str = ""

    # Clés des fournisseurs d'IA de la plateforme (serveur uniquement, jamais exposées).
    # Une organisation peut aussi enregistrer sa propre clé ; elle est alors prioritaire.
    anthropic_api_key: str = ""
    openai_api_key: str = ""
    mistral_api_key: str = ""
    # Budget IA mensuel par défaut d'une organisation, en dollars US
    ai_default_monthly_budget_usd: float = 5.0

    # Adresses autorisées à créer un compte, séparées par des virgules (vide = tout le monde).
    # Sert à réserver une instance de test en ligne à quelques personnes.
    signup_allowed_emails: str = ""

    @staticmethod
    def _split(value: str) -> list[str]:
        return [v.strip() for v in value.split(",") if v.strip()]

    @property
    def cors_origin_list(self) -> list[str]:
        return self._split(self.cors_origins)

    @property
    def signup_allowed_email_set(self) -> set[str]:
        return {e.lower() for e in self._split(self.signup_allowed_emails)}

    @property
    def is_production(self) -> bool:
        return self.env == "production"


@lru_cache
def get_settings() -> Settings:
    settings = Settings()
    if settings.is_production and settings.jwt_secret.startswith("dev-only"):
        raise RuntimeError("AION_JWT_SECRET doit être défini en production")
    return settings
