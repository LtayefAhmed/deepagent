"""
Sandy Lab Agent System – Configuration
=======================================
Centralized configuration for the multi-agent system.
Loads settings from .env file with sensible defaults.
"""

import os
from dotenv import load_dotenv

load_dotenv()

# ── OpenRouter ──────────────────────────────────────────────────────────────
OPENROUTER_API_KEY = os.getenv("OPENROUTER_API_KEY", "")
MODEL_NAME = os.getenv("MODEL_NAME", "google/gemma-4-31b-it:free")
# Full model spec for deepagents: "openrouter:<model>"
MODEL_SPEC = f"openrouter:{MODEL_NAME}"

# ── Tavily (Web Search) ────────────────────────────────────────────────────
TAVILY_API_KEY = os.getenv("TAVILY_API_KEY", "")

# ── Database ───────────────────────────────────────────────────────────────
DB_CONFIG = {
    "dbname": os.getenv("DB_NAME", "sandy_lab"),
    "user": os.getenv("DB_USER", "sandy"),
    "password": os.getenv("DB_PASSWORD", "sandy123"),
    "host": os.getenv("DB_HOST", "localhost"),
    "port": os.getenv("DB_PORT", "5433"),
}

# ── Mock Mode ──────────────────────────────────────────────────────────────
USE_MOCK_DB = os.getenv("USE_MOCK_DB", "true").lower() == "true"

# ── Set API key in env for langchain-openrouter ────────────────────────────
if OPENROUTER_API_KEY:
    os.environ["OPENROUTER_API_KEY"] = OPENROUTER_API_KEY
if TAVILY_API_KEY:
    os.environ["TAVILY_API_KEY"] = TAVILY_API_KEY
