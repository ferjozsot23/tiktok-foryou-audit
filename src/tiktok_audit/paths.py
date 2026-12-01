"""Filesystem locations used across the package.

All locations can be overridden with environment variables so that the code
runs from a checkout, from an installed package, or against data kept elsewhere:

- ``TIKTOK_AUDIT_ROOT``: repository root (default: two levels above ``src/``).
- ``TIKTOK_AUDIT_DATA``: data directory (default: ``<root>/data``).
- ``TIKTOK_AUDIT_AUTH_DIR``: browser storage states, one per profile (default: ``<root>/auth``).
"""

from __future__ import annotations

import os
from pathlib import Path

REPO_ROOT = Path(os.environ.get("TIKTOK_AUDIT_ROOT", Path(__file__).resolve().parents[2]))
DATA_DIR = Path(os.environ.get("TIKTOK_AUDIT_DATA", REPO_ROOT / "data"))

MASTERS_DIR = DATA_DIR / "masters"  # one <profile>_master.json per account
SESSIONS_DIR = DATA_DIR / "sessions"  # raw_*.json and session_*.json per session
VALIDATION_DIR = DATA_DIR / "validation"  # calibration sample, annotations, classifications
DOWNLOADS_DIR = DATA_DIR / "downloads"  # downloaded videos (never versioned)
RESULTS_DIR = REPO_ROOT / "results"  # official tables produced by the analysis
AUTH_DIR = Path(
    os.environ.get("TIKTOK_AUDIT_AUTH_DIR", REPO_ROOT / "auth")
)  # browser storage state per profile (never versioned)
