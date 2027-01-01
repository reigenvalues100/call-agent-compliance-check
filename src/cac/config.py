from __future__ import annotations

from functools import lru_cache
from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict

ROOT = Path(__file__).resolve().parents[2]


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=str(ROOT / ".env"), extra="ignore")

    rag_url: str = "http://127.0.0.1:8000"
    groq_api_key: str = ""
    llm_model_extract: str = "openai/gpt-oss-20b"
    llm_model_judge: str = "openai/gpt-oss-120b"
    cache_dir: Path = ROOT / ".cache" / "llm"
    rulebook_path: Path = ROOT / "data" / "rulebook" / "rules.json"
    documents_path: Path = ROOT / "data" / "rulebook" / "documents.json"
    rag_top_k: int = 8
    llm_tpm_budget: int = 6500  # Groq free tier: 8000 tokens/min shared across models; keep headroom


@lru_cache
def get_settings() -> Settings:
    return Settings()
