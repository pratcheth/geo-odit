from pydantic_settings import BaseSettings


class Settings(BaseSettings):
    database_url: str = "postgresql+asyncpg://geoseo:geoseo_dev@localhost:5432/geoseo"
    redis_url: str = "redis://localhost:6379/0"
    clerk_secret_key: str = ""
    clerk_jwks_url: str = ""
    clerk_webhook_secret: str = ""
    stripe_secret_key: str = ""
    stripe_webhook_secret: str = ""
    stripe_price_starter: str = ""
    stripe_price_pro: str = ""
    stripe_price_agency: str = ""
    app_url: str = "http://localhost:3000"
    cors_origins: str = "http://localhost:3000"
    data_dir: str = "/data"
    sentry_dsn: str = ""  # empty = disabled, populate to enable error tracking
    sentry_environment: str = "development"
    sentry_traces_sample_rate: float = 0.1

    # Brand tracking platform API keys. Leave empty to disable that platform.
    anthropic_api_key: str = ""
    perplexity_api_key: str = ""
    openai_api_key: str = ""
    google_api_key: str = ""
    brand_tracking_enabled: bool = True
    brand_tracking_max_concurrent: int = 5

    @property
    def cors_origin_list(self) -> list[str]:
        return [o.strip() for o in self.cors_origins.split(",")]

    class Config:
        env_file = ".env"


settings = Settings()
