from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    app_name: str = "Seva Info API"
    environment: str = "development"
    database_url: str
    freshness_hours: int = 3
    cookie_secure: bool = False


settings = Settings()
