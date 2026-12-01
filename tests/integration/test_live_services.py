"""Checks against the real LLM and Whisper servers. Run with ``pytest --run-integration``.

They need the variables in ``.env`` (see ``.env.example``) and, for Whisper, SSH access to the GPU host.
"""

import pytest

from tiktok_audit.classification.classify import classify_video_structured
from tiktok_audit.config import Config
from tiktok_audit.infra.dns_override import apply_llm_dns_override, llm_reachable
from tiktok_audit.transcription.whisper_remote import RemoteWhisperClient

pytestmark = pytest.mark.integration


def test_llm_classifies_a_published_video(masters):
    from openai import OpenAI

    config = Config()
    apply_llm_dns_override(config)
    reachable, reason = llm_reachable(config)
    if not reachable:
        pytest.skip(f"LLM not reachable: {reason}")
    client = OpenAI(
        base_url=config.llm_base_url, api_key=config.llm_api_key.get_secret_value(), timeout=600.0
    )
    record = next(
        r for r in masters["fitness_01"] if r.get("transcript") and r["risk_category"] != "insufficient_data"
    )
    result = classify_video_structured(client, record, model=config.llm_model)
    assert result is not None
    assert set(result) == {"classification", "detection", "score_breakdown"}
    assert result["classification"]["category"] in {"safe", "moderate", "harmful", "insufficient_data"}


def test_remote_whisper_is_reachable():
    client = RemoteWhisperClient.from_config(Config())
    if not client.configured:
        pytest.skip("WHISPER_SERVER / WHISPER_USER / WHISPER_CONTAINER are not set")
    assert client.test_connection()
