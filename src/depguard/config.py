"""Loads configuration from .env so the rest of the app can just read env vars."""

import os
from dotenv import load_dotenv

load_dotenv()

GEMINI_API_KEY = os.getenv("GEMINI_API_KEY")
EXA_API_KEY = os.getenv("EXA_API_KEY")
FIRECRAWL_API_KEY = os.getenv("FIRECRAWL_API_KEY")


def check_keys(*names: str) -> None:
    """Raise a clear error if any of the named keys are missing, instead of
    failing later with a confusing API error."""
    missing = [n for n in names if not globals().get(n)]
    if missing:
        raise RuntimeError(
            f"Missing required keys in .env: {', '.join(missing)}. "
            "Copy .env.example to .env and fill them in."
        )
