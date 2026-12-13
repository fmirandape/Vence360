"""Configuración central de Vence360, leída desde variables de entorno."""

from functools import lru_cache

from pydantic import Field, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

INSECURE_DEFAULT_SECRET = "cambia-esta-clave-en-produccion"


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    app_name: str = "Vence360"
    environment: str = Field(default="development", description="development|test|production")
    api_prefix: str = "/api/v1"
    log_level: str = "INFO"

    secret_key: str = INSECURE_DEFAULT_SECRET
    jwt_algorithm: str = "HS256"
    access_token_minutes: int = 15
    refresh_token_days: int = 30
    email_verify_hours: int = 24
    password_reset_minutes: int = 60
    invite_days: int = 7

    # Rol de ejecución (sin privilegios de dueño, sujeto a RLS)
    database_url: str = "postgresql+psycopg://vence360_app:vence360_app@localhost:5432/vence360"
    # Rol dueño, solo para migraciones
    database_migration_url: str = "postgresql+psycopg://vence360:vence360@localhost:5432/vence360"
    redis_url: str = "redis://localhost:6379/0"

    cors_origins: list[str] = ["http://localhost:3000", "http://localhost"]
    frontend_url: str = "http://localhost"

    login_max_attempts: int = 5
    login_lock_minutes: int = 15
    rate_limit_backend: str = "redis"  # redis|memory
    auth_rate_limit_per_minute: int = 20
    # El refresh exige un token opaco de 256 bits (no es adivinable); cada recarga de página lo usa,
    # así que su límite es mayor para no cerrar sesiones de oficinas que comparten IP.
    refresh_rate_limit_per_minute: int = 120

    email_backend: str = "smtp"  # smtp|memory|console
    smtp_host: str = "mailpit"
    smtp_port: int = 1025
    smtp_user: str = ""
    smtp_password: str = ""
    smtp_use_tls: bool = False
    email_from: str = "Vence360 <no-reply@vence360.local>"
    # Buzón comercial que recibe aviso de cada solicitud de demo/contacto (vacío = no se avisa)
    sales_email: str = ""
    contact_rate_limit_per_hour: int = 5

    metrics_token: str = ""
    default_trial_days: int = 14
    default_timezone: str = "America/Bogota"
    default_country: str = "CO"
    default_currency: str = "COP"

    @model_validator(mode="after")
    def _check_production_secrets(self) -> "Settings":
        if self.environment == "production":
            if self.secret_key == INSECURE_DEFAULT_SECRET or len(self.secret_key) < 32:
                raise ValueError("SECRET_KEY debe definirse con al menos 32 caracteres en producción")
            if not self.metrics_token:
                raise ValueError("METRICS_TOKEN es obligatorio en producción")
        return self


@lru_cache
def get_settings() -> Settings:
    return Settings()
