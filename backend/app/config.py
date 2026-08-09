"""应用配置：从环境变量 / .env 读取。"""
from functools import lru_cache

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    # LLM
    llm_provider: str = "mock"  # qwen / openai / mock
    dashscope_api_key: str = ""
    dashscope_model: str = "qwen-plus"
    openai_api_key: str = ""
    openai_model: str = "gpt-4o-mini"
    openai_base_url: str = "https://api.openai.com/v1"

    # Database
    database_url: str = "sqlite:///./career.db"

    # Server
    server_host: str = "0.0.0.0"
    server_port: int = 8000

    # Upload
    max_upload_mb: int = 10

    # RAG 知识库
    kb_docs_dir: str = "knowledge_base"
    kb_index_path: str = "data/kb_index.faiss"

    # 话术
    greeting_max_chars: int = 50  # Boss 直聘打招呼字数上限（可调）

    @property
    def max_upload_bytes(self) -> int:
        return self.max_upload_mb * 1024 * 1024


@lru_cache
def get_settings() -> Settings:
    return Settings()