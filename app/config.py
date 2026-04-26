"""Configuration and quality profiles."""

from enum import Enum
from pydantic_settings import BaseSettings


class Quality(str, Enum):
    MAXIMUM = "maximum"
    STANDARD = "standard"
    ECONOMY = "economy"


# Pricing per 1M tokens: (input, output)
# Update when Anthropic/OpenAI change pricing.
MODEL_PRICING: dict[str, tuple[float, float]] = {
    "claude-opus-4-20250514": (15.0, 75.0),
    "claude-sonnet-4-20250514": (3.0, 15.0),
    "claude-haiku-4-5-20251001": (0.80, 4.0),
    "gpt-4o": (2.5, 10.0),
    "gpt-4o-mini": (0.15, 0.60),
}

# Fallback pricing for unknown models (use Sonnet as safe default)
DEFAULT_PRICING: tuple[float, float] = (3.0, 15.0)


def get_pricing(model: str) -> tuple[float, float]:
    """Get (input_price, output_price) per 1M tokens for a model."""
    if model in MODEL_PRICING:
        return MODEL_PRICING[model]
    # Partial match (e.g. "claude-sonnet-4-20250514" matches "sonnet")
    for key, pricing in MODEL_PRICING.items():
        if key in model or model in key:
            return pricing
    return DEFAULT_PRICING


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
    claude_sonnet_model: str = "claude-sonnet-4-20250514"
    claude_haiku_model: str = "claude-haiku-4-5-20251001"
    openai_vision_model: str = "gpt-4o"
    openai_translate_model: str = "gpt-4o"
    openai_economy_model: str = "gpt-4o-mini"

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

    # API call settings
    api_timeout: float = 180.0
    api_connect_timeout: float = 30.0
    max_retries: int = 3
    retry_backoff: list[int] = [5, 15, 30]
    max_tokens: int = 4096

    # PDF extraction
    extract_dpi: int = 200

    # Canonical matching thresholds
    canonical_match_threshold: float = 0.55
    canonical_patch_threshold: float = 0.95
    verify_high_confidence: float = 0.85
    verify_needs_review: float = 0.50
    verify_auto_patch: float = 0.70

    model_config = {"env_file": ".env", "env_file_encoding": "utf-8"}


QUALITY_INFO = {
    Quality.MAXIMUM: {
        "name": "Maximum",
        "description": "Claude Sonnet Vision — OCR + translation in one call. Best quality.",
        "ocr": "vision_ai",
        "translate": None,  # included in OCR
        "cost_per_500": "$3-5",
        "time_per_500": "~20-30 min",
    },
    Quality.STANDARD: {
        "name": "Standard",
        "description": "Kraken OCR (free, offline) + Claude Sonnet translation",
        "ocr": "kraken",
        "translate": "claude_sonnet",
        "cost_per_500": "$0.50-1.00",
        "time_per_500": "~25-30 min",
    },
    Quality.ECONOMY: {
        "name": "Economy",
        "description": "Kraken OCR (free, offline) + Claude Haiku translation. Cheapest.",
        "ocr": "kraken",
        "translate": "claude_haiku",
        "cost_per_500": "$0.10-0.30",
        "time_per_500": "~20-25 min",
    },
}


settings = Settings()
