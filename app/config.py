import os


class Settings:
    """환경 변수 기반 설정. 개발용 기본값은 운영에서 반드시 교체해야 한다."""

    def __init__(self) -> None:
        self.database_url = os.getenv("DATABASE_URL", "sqlite:///./k_vibe_pulse.db")
        self.ingest_api_key = os.getenv("INGEST_API_KEY", "dev-ingest-key-change-me")


settings = Settings()
