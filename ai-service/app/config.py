"""AI service settings (US-18). Everything is read from environment variables, nothing is hard-coded."""

from functools import lru_cache
from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict

BASE_DIR = Path(__file__).resolve().parent.parent


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    # LLM provider: ollama (local), langflow (Langflow flow -> Ollama), anthropic,
    # openai (any OpenAI-compatible API) or mock (tests)
    llm_provider: str = "ollama"
    llm_model: str = "llama3.2:3b"
    llm_timeout_seconds: float = 180.0
    llm_temperature: float = 0.0
    ollama_url: str = "http://ollama:11434"
    # Context window in tokens. The verify prompt (document + up to 8 sources) is longer than
    # Ollama's small default window, which would silently cut off the start of the prompt.
    ollama_num_ctx: int = 8192
    ollama_pull_on_start: bool = True
    # Langflow (LLM_PROVIDER=langflow)
    langflow_url: str = "http://langflow:7860"
    langflow_superuser: str = "admin"
    langflow_superuser_password: str = ""
    langflow_api_key: str = ""  # optional; otherwise created on start-up and stored
    langflow_key_file: str = "/data/langflow_api_key"
    langflow_flow: str = "docverify-llm"  # endpoint name of the flow
    langflow_component: str = "OllamaModel-dvLlm"  # id of the Ollama node in the flow
    anthropic_api_key: str = ""
    openai_api_key: str = ""
    openai_base_url: str = "https://api.openai.com/v1"

    # Embeddings: fastembed (local ONNX model), ollama, or hash (offline, for tests and CI)
    embedding_provider: str = "fastembed"
    embedding_model: str = "BAAI/bge-small-en-v1.5"
    embedding_cache_dir: str = "/data/models"

    # Vector database
    qdrant_url: str = "http://qdrant:6333"
    qdrant_collection: str = "knowledge_base"

    # RAG and decision settings
    chunk_size: int = 800
    chunk_overlap: int = 120
    top_k: int = 4
    confidence_threshold: int = 70
    prompt_version: str = "v1"

    # Files
    knowledge_base_dir: str = str(BASE_DIR / "knowledge_base")  # built-in documents (seed)
    kb_storage_dir: str = "/data/kb"  # writable copy that admins can change (US-17)
    prompts_dir: str = str(BASE_DIR / "prompts")
    ocr_languages: str = "eng+deu"
    tesseract_cmd: str = ""  # path to tesseract(.exe) if it is not on the PATH (Windows)
    ingest_on_start: bool = True

    # Shared secret the backend sends in X-Service-Token (empty = no check, for local development)
    service_token: str = ""

    # Optional prices per 1,000 tokens, for the cost-per-document metric (0 for a local model)
    cost_per_1k_input_tokens: float = 0.0
    cost_per_1k_output_tokens: float = 0.0

    def public(self) -> dict:
        """Configuration without secrets, for the admin page and for every report."""
        data = self.model_dump()
        for key in (
            "anthropic_api_key",
            "openai_api_key",
            "service_token",
            "langflow_api_key",
            "langflow_superuser_password",
        ):
            data[key] = "set" if data[key] else ""
        return data


@lru_cache
def get_settings() -> Settings:
    return Settings()
