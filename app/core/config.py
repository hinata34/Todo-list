from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    app_name: str = "To-Do App"
    api_prefix: str = "/api/v1"

    # база
    postgres_user: str = "todo"
    postgres_password: str = "todo"
    postgres_db: str = "todo"
    postgres_host: str = "localhost"
    postgres_port: int = 5432

    # токены
    secret_key: str = "change-me-please-this-is-not-a-real-secret-key"
    algorithm: str = "HS256"
    access_token_expire_minutes: int = 30
    refresh_token_expire_days: int = 7

    # в тестах ставим меньше, чтобы быстрее
    bcrypt_rounds: int = 12

    @property
    def database_url(self) -> str:
        return (
            f"postgresql+asyncpg://{self.postgres_user}:"
            f"{self.postgres_password}@{self.postgres_host}:"
            f"{self.postgres_port}/{self.postgres_db}"
        )


settings = Settings()
