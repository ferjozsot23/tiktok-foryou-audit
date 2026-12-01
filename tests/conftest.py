"""Shared fixtures. Integration tests (need network, GPU or credentials) are skipped by default."""

import json
from pathlib import Path

import pytest

from tiktok_audit.paths import MASTERS_DIR


def pytest_addoption(parser):
    parser.addoption("--run-integration", action="store_true", help="also run tests marked 'integration'")


def pytest_configure(config):
    config.addinivalue_line(
        "markers", "integration: needs the LLM server, the Whisper server or network access"
    )


def pytest_collection_modifyitems(config, items):
    if config.getoption("--run-integration"):
        return
    skip = pytest.mark.skip(reason="integration test; use --run-integration")
    for item in items:
        if "integration" in item.keywords:
            item.add_marker(skip)


@pytest.fixture(scope="session")
def masters() -> dict[str, list[dict]]:
    """All twelve master files, keyed by account id (e.g. ``fitness_01``)."""
    files = sorted(Path(MASTERS_DIR).glob("*_master.json"))
    return {f.name.removesuffix("_master.json"): json.loads(f.read_text(encoding="utf-8")) for f in files}
