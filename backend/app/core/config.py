from pydantic_settings import BaseSettings, SettingsConfigDict

class Settings(BaseSettings):
    # ==========================================
    # DATABASE
    # ==========================================
    db_user: str = "fitness_user"
    db_password: str = "fitness123"
    db_host: str = "localhost"
    db_port: int = 5432
    db_name: str = "fitness_app"

    @property
    def database_url(self) -> str:
        return f"postgresql://{self.db_user}:{self.db_password}@{self.db_host}:{self.db_port}/{self.db_name}"

    # ==========================================
    # AUTHENTICATION
    # ==========================================
    secret_key: str = "fallback-secret-key-change-me-in-production"
    algorithm: str = "HS256"
    access_token_expire_days: int = 7

    # ==========================================
    # LLM SETTINGS
    # ==========================================
    main_model: str = "qwen2.5:3b"
    fast_model: str = "qwen2.5:1.5b"
    plan_num_ctx: int = 4096
    plan_num_predict: int = 1500
    llm_provider: str = "ollama"

    # Настройка чтения из .env файла
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", case_sensitive=False)

# Глобальный экземпляр настроек
settings = Settings()