"""Run commands from the repository root. Shell values override the local file."""

import os
from pathlib import Path

from dotenv import load_dotenv
from sqlalchemy import URL


def database_url() -> URL:
    load_dotenv(Path(".env"))
    password = os.getenv("POSTGRES_PASSWORD")
    if not password:
        raise ValueError("Set POSTGRES_PASSWORD in .env or the environment")
    return URL.create(
        "postgresql+psycopg",
        username=os.getenv("POSTGRES_USER", "retailpulse"),
        password=password,
        host=os.getenv("POSTGRES_HOST", "127.0.0.1"),
        port=int(os.getenv("POSTGRES_PORT", "55432")),
        database=os.getenv("POSTGRES_DB", "retailpulse"),
    )
