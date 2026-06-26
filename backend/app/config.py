"""
config.py
환경변수 → 설정 객체
"""

from pydantic_settings import BaseSettings


class Settings(BaseSettings):
    # DB
    DATABASE_URL: str = "postgresql://rpg_user:rpg_pass@localhost:5432/textrpg"

    # LLM
    ANTHROPIC_API_KEY: str = ""
    GROQ_API_KEY:      str = ""

    # 임베딩
    EMBEDDING_MODEL: str = "paraphrase-multilingual-MiniLM-L12-v2"
    EMBEDDING_DIM:   int = 384

    # 서버
    APP_HOST: str = "0.0.0.0"
    APP_PORT: int = 8000
    DEBUG:    bool = True

    class Config:
        env_file = ".env"
        extra    = "ignore"


settings = Settings()
