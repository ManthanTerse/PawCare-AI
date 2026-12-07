"""
Application settings.

All secrets and URLs are read from environment variables (the `.env` file in
`backend/`). Nothing secret is written in the source code.
"""

import os
from pathlib import Path

from dotenv import load_dotenv

BACKEND_DIR = Path(__file__).resolve().parent.parent
PROJECT_ROOT = BACKEND_DIR.parent
FRONTEND_DIR = PROJECT_ROOT / "frontend"

load_dotenv(BACKEND_DIR / ".env")


class Config:
    """Default configuration used by `create_app()`."""

    SECRET_KEY = os.environ["FLASK_SECRET_KEY"]
    # MongoDB (platform-provided MONGO_URL / DB_NAME)
    MONGO_URL = os.environ["MONGO_URL"]
    DB_NAME = os.environ.get("DB_NAME", "pawcare")

    # Uploads: max 5 MB, only common image types
    MAX_CONTENT_LENGTH = 5 * 1024 * 1024
    ALLOWED_IMAGE_EXTENSIONS = {"jpg", "jpeg", "png", "webp"}

    # Folders for models, uploaded images and generated PDF reports
    MODELS_DIR = PROJECT_ROOT / "models"
    UPLOAD_DIR = PROJECT_ROOT / "uploads"
    REPORTS_DIR = PROJECT_ROOT / "reports"

    # Chatbot providers (keys are optional until the chatbot is used)
    GROQ_API_KEY = os.environ.get("GROQ_API_KEY", "")
    GROQ_MODEL = os.environ.get("GROQ_MODEL", "openai/gpt-oss-120b")
    HUGGINGFACE_API_KEY = os.environ.get("HUGGINGFACE_API_KEY", "")
    HUGGINGFACE_MODEL = os.environ.get("HUGGINGFACE_MODEL", "meta-llama/Llama-3.3-70B-Instruct")

    # Contact form e-mail (SMTP)
    SMTP_HOST = os.environ.get("SMTP_HOST", "")
    SMTP_PORT = int(os.environ.get("SMTP_PORT", "587"))
    SMTP_USERNAME = os.environ.get("SMTP_USERNAME", "")
    SMTP_PASSWORD = os.environ.get("SMTP_PASSWORD", "")
    CONTACT_RECEIVER_EMAIL = os.environ.get("CONTACT_RECEIVER_EMAIL", "")
