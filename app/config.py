"""Configuration and quality profiles."""

from enum import Enum
from pydantic_settings import BaseSettings


class Quality(str, Enum):
    MAXIMUM = "maximum"
    STANDARD = "standard"
    ECONOMY = "economy"


class Settings(BaseSettings):
    # AI keys
    anthropic_api_key: str = ""
    openai_api_key: str = ""

    # Defaults
    default_quality: Quality = Quality.STANDARD

    # Provider overrides (optional)
    ocr_provider: str = ""
    translate_provider: str = ""

    # Model overrides (optional)
    claude_vision_model: str = "claude-sonnet-4-20250514"
    openai_vision_model: str = "gpt-4o"

    # Server
    host: str = "0.0.0.0"
    port: int = 8080

    # Paths
    kraken_model_path: str = "models/Cyr02full_best.mlmodel"
    jobs_dir: str = "jobs"
    fonts_dir: str = "fonts"

    # Canonical reference library (pre-built from accepted deliverables)
    canonical_library_path: str = "canonical_library.json"

    # Allowed base directories for /api/process (path traversal prevention)
    allowed_paths: list[str] = ["/opt/old-books-pipeline", "/tmp"]

    # Concurrency
    max_concurrency: int = 5

    model_config = {"env_file": ".env", "env_file_encoding": "utf-8"}


QUALITY_INFO = {
    Quality.MAXIMUM: {
        "name": "Maximum",
        "description": "Vision AI (Claude/GPT-4o) — OCR + translation in one call",
        "ocr": "vision_ai",
        "translate": None,  # included in OCR
        "cost_per_500": "$2-5",
        "time_per_500": "~15-20 min",
    },
    Quality.STANDARD: {
        "name": "Standard",
        "description": "Kraken OCR (free) + Claude Sonnet translation",
        "ocr": "kraken",
        "translate": "claude_sonnet",
        "cost_per_500": "$0.50-1.00",
        "time_per_500": "~25-30 min",
    },
    Quality.ECONOMY: {
        "name": "Economy",
        "description": "Kraken OCR (free) + GPT-4o mini translation",
        "ocr": "kraken",
        "translate": "gpt4o_mini",
        "cost_per_500": "$0.05-0.30",
        "time_per_500": "~20-25 min",
    },
}


settings = Settings()
