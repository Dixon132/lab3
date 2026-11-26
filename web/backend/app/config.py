from pydantic_settings import BaseSettings


class Settings(BaseSettings):
    database_url: str = "sqlite:///./peaje_dev.db"
    supabase_url: str = ""
    supabase_service_role_key: str = ""
    supabase_storage_bucket: str = "evidencias"

    google_client_id_web: str = ""
    google_client_id_android: str = ""
    jwt_secret_key: str = "dev-secret-change-in-production"
    jwt_expire_minutes: int = 720

    inference_url: str = ""
    inference_api_token: str = ""

    allowed_origins: str = "*"

    # Agente: redacción con LLM (Ollama en el pod de inferencia). AGENTE_LLM=false vuelve a la respuesta determinista.
    agente_llm: bool = True
    agente_llm_timeout_s: float = 15.0

    class Config:
        env_file = ".env"
        extra = "ignore"

    @property
    def cors_origins(self) -> list[str]:
        if self.allowed_origins.strip() == "*":
            return ["*"]
        return [o.strip() for o in self.allowed_origins.split(",") if o.strip()]

    @property
    def google_client_ids(self) -> list[str]:
        return [c.strip() for c in (self.google_client_id_web, self.google_client_id_android) if c and c.strip()]


settings = Settings()
