"""Configuration management for GenFlow POC"""
import os
from pathlib import Path
from dotenv import load_dotenv

# Load environment variables
load_dotenv()


class Config:
    """Configuration class for GenFlow POC"""

    # API Keys - Never hardcode, always from environment
    OPENAI_API_KEY = os.getenv("OPENAI_API_KEY")
    HUGGINGFACE_API_KEY = os.getenv("HUGGINGFACE_API_KEY")
    # Legacy support
    STABLE_DIFFUSION_API_KEY = os.getenv("STABLE_DIFFUSION_API_KEY")

    # Paths
    BASE_DIR = Path(__file__).parent.parent
    OUTPUT_DIR = Path(os.getenv("OUTPUT_DIR", "./outputs"))
    CACHE_DIR = Path(os.getenv("CACHE_DIR", "./cache"))
    LOG_DIR = Path(os.getenv("LOG_DIR", "./logs"))
    DATA_DIR = Path(os.getenv("DATA_DIR", "./data"))

    # API Settings
    MAX_RETRIES = int(os.getenv("MAX_RETRIES", "3"))
    TIMEOUT = int(os.getenv("TIMEOUT", "30"))
    RATE_LIMIT_DELAY = float(os.getenv("RATE_LIMIT_DELAY", "1.0"))

    # Image Settings
    DEFAULT_FONT = os.getenv("DEFAULT_FONT", "Arial")
    TEXT_OVERLAY_POSITION = os.getenv("TEXT_OVERLAY_POSITION", "bottom")
    TEXT_PADDING = int(os.getenv("TEXT_PADDING", "20"))
    IMAGE_QUALITY = int(os.getenv("IMAGE_QUALITY", "95"))

    # Cache Settings
    CACHE_TTL_HOURS = int(os.getenv("CACHE_TTL_HOURS", "24"))
    ENABLE_CACHE = os.getenv("ENABLE_CACHE", "true").lower() == "true"

    # Logging
    LOG_LEVEL = os.getenv("LOG_LEVEL", "INFO")
    LOG_FORMAT = os.getenv("LOG_FORMAT", "%(asctime)s - %(name)s - %(levelname)s - [%(request_id)s] - %(message)s")

    # Aspect Ratios
    SUPPORTED_ASPECT_RATIOS = {
        "1:1": {"width": 1024, "height": 1024},
        "9:16": {"width": 1024, "height": 1792},
        "16:9": {"width": 1792, "height": 1024}
    }

    # Compliance Settings
    MAX_TEXT_LENGTH = int(os.getenv("MAX_TEXT_LENGTH", "100"))
    PROFANITY_CHECK = os.getenv("PROFANITY_CHECK", "true").lower() == "true"

    @classmethod
    def ensure_directories(cls):
        """Create necessary directories if they don't exist"""
        directories = [
            cls.OUTPUT_DIR,
            cls.CACHE_DIR,
            cls.LOG_DIR,
            cls.DATA_DIR,
            cls.DATA_DIR / "existing_assets",
            cls.DATA_DIR / "brand_guidelines",
            cls.DATA_DIR / "campaign_briefs"
        ]

        for directory in directories:
            directory.mkdir(parents=True, exist_ok=True)

    @classmethod
    def validate_config(cls):
        """Validate configuration and warn about missing values"""
        issues = []

        if not cls.OPENAI_API_KEY:
            issues.append("OPENAI_API_KEY not set - OpenAI generation will fail")

        if not cls.HUGGINGFACE_API_KEY and not cls.STABLE_DIFFUSION_API_KEY:
            issues.append("HUGGINGFACE_API_KEY not set - Hugging Face model access unavailable")

        return issues

    @classmethod
    def get_temp_dir(cls) -> Path:
        """Get temporary directory for image processing"""
        temp_dir = cls.OUTPUT_DIR / "temp"
        temp_dir.mkdir(parents=True, exist_ok=True)
        return temp_dir