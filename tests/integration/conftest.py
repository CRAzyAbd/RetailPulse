"""Always use a fresh local container. Never read application DB credentials."""

import os
import secrets
import subprocess
import time

import pytest
from sqlalchemy import URL, create_engine, text
from sqlalchemy.exc import OperationalError


@pytest.fixture
def engine():
    password = secrets.token_hex(24)
    container = subprocess.check_output(
        [
            "docker",
            "run",
            "--rm",
            "-d",
            "-p",
            "127.0.0.1::5432",
            "-e",
            "POSTGRES_PASSWORD",
            "postgres:16-alpine",
        ],
        env={**os.environ, "POSTGRES_PASSWORD": password},
        text=True,
    ).strip()
    try:
        address = subprocess.check_output(
            ["docker", "port", container, "5432/tcp"], text=True
        ).strip()
        url = URL.create(
            "postgresql+psycopg",
            username="postgres",
            password=password,
            host="127.0.0.1",
            port=int(address.split(":")[-1]),
            database="postgres",
        )
        db = create_engine(url, hide_parameters=True, connect_args={"connect_timeout": 3})
        for _ in range(60):
            try:
                with db.connect() as conn:
                    conn.execute(text("SELECT 1"))
                break
            except OperationalError:
                time.sleep(0.5)
        else:
            pytest.fail("PostgreSQL test container did not become ready")
        try:
            yield db
        finally:
            db.dispose()
    finally:
        subprocess.run(["docker", "stop", container], check=True)
