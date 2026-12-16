from urllib.parse import quote_plus

from pydantic_settings import BaseSettings, SettingsConfigDict

class Settings(BaseSettings):
    # Database
    db_user: str = "fitness_user"
    db_password: str = "fitness123"
    db_host: str = "localhost"
    db_port: int = 5432
    db_name: str = "fitness_app"
    db_pool_size: int = 10
    db_max_overflow: int = 20
    db_pool_recycle: int = 1800

    @property
    def database_url(self) -> str:
        # quote_plus: пароль может содержать @, :, / и другие спецсимволы.
        user = quote_plus(self.db_user)
        password = quote_plus(self.db_password)
        return f"postgresql://{user}:{password}@{self.db_host}:{self.db_port}/{self.db_name}"

    # Auth
    secret_key: str = "fallback-secret-key-change-me-in-production"
    algorithm: str = "HS256"
    access_token_expire_days: int = 7

    # LLM
    main_model: str = "qwen2.5:3b"
    fast_model: str = "qwen2.5:1.5b"
    plan_num_ctx: int = 4096
    plan_num_predict: int = 1500
    llm_provider: str = "ollama"

    # CORS: список origins через запятую в env, без хардкода в main.py.
    cors_origins: str = "http://localhost:5173,http://localhost:3000"

    @property
    def cors_origins_list(self) -> list[str]:
        return [origin.strip() for origin in self.cors_origins.split(",") if origin.strip()]

    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", case_sensitive=False)

settings = Settings()
