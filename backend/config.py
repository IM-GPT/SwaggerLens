"""Configuration management for SwaggerLens."""
import os
from pathlib import Path
from dotenv import load_dotenv

# Load .env from project root
_env_path = Path(__file__).resolve().parent.parent / ".env"
if _env_path.exists():
    load_dotenv(_env_path)
else:
    load_dotenv()  # fallback to default search

# --- Gemini LLM ---
GEMINI_API_KEY: str = os.getenv("GEMINI_API_KEY", "")
GEMINI_MODEL: str = os.getenv("GEMINI_MODEL", "gemini-2.5-flash-preview-04-17")

# --- Elasticsearch ---
ELASTICSEARCH_HOST: str = os.getenv("ELASTICSEARCH_HOST", "http://localhost:9200")
ELASTICSEARCH_INDEX: str = os.getenv("ELASTICSEARCH_INDEX", "api-logs-*")

# --- OpenMetadata ---
OPENMETADATA_HOST: str = os.getenv("OPENMETADATA_HOST", "http://localhost:8585")
OPENMETADATA_JWT_TOKEN: str = os.getenv("OPENMETADATA_JWT_TOKEN", "")

# --- App ---
APP_HOST: str = os.getenv("APP_HOST", "0.0.0.0")
APP_PORT: int = int(os.getenv("APP_PORT", "8010"))
GENERATED_SPECS_DIR: Path = Path(__file__).resolve().parent.parent / "generated_specs"
GENERATED_SPECS_DIR.mkdir(exist_ok=True)
