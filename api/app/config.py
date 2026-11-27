from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=(".env", "../.env"), extra="ignore")

    database_url: str = "sqlite:///./data/app.db"
    jwt_secret: str = "change-me-to-a-long-random-string"
    jwt_algorithm: str = "HS256"
    jwt_expire_hours: int = 24
    cors_origins: str = "http://localhost:5173,http://127.0.0.1:5173"

    user_llm_api_key: str = ""
    user_llm_base_url: str = ""
    user_llm_model: str = ""
    user_llm_model_strong: str = ""
    daily_cost_cap_usd: float = 1.0
    rate_limit_per_hour: int = 20
    llm_input_cost_per_mtok: float = 0.15
    llm_output_cost_per_mtok: float = 0.60
    llm_strong_input_cost_per_mtok: float = 2.50
    llm_strong_output_cost_per_mtok: float = 10.0

    @property
    def cors_origin_list(self) -> list[str]:
        if not self.cors_origins.strip():
            return ["*"]
        return [o.strip() for o in self.cors_origins.split(",") if o.strip()]


settings = Settings()
