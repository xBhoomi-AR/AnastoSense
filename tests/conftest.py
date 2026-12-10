"""Shared pytest fixtures using an isolated temporary SQLite database per test session."""
from __future__ import annotations

import os
from pathlib import Path
import pytest
from fastapi.testclient import TestClient


@pytest.fixture()
def isolated_client(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    db_file = tmp_path / "test_anastosense.db"
    monkeypatch.setenv("ANASTOSENSE_DB_PATH", str(db_file))
    from backend import config, database, seed_demo
    config.settings.db_path = str(db_file)
    database.init_db(db_file)
    seed_demo.seed_demo_cases(force_reset=True)

    from backend.main import app
    with TestClient(app) as client:
        yield client
