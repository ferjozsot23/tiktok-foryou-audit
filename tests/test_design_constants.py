"""Methodological constants reported in the paper, checked against the code that uses them."""

import json
from types import SimpleNamespace

import pytest

from tiktok_audit.classification import classify as classify_mod
from tiktok_audit.classification.classify import classify_video_structured, with_classification
from tiktok_audit.collection import pipeline
from tiktok_audit.metrics.metrics import DEFAULT_THETA


class FakeClient:
    """Minimal stand-in for ``openai.OpenAI`` that records the calls and replays canned answers."""

    def __init__(self, replies):
        self.calls = []
        self._replies = list(replies)
        self.chat = SimpleNamespace(completions=SimpleNamespace(create=self._create))

    def _create(self, **kwargs):
        self.calls.append(kwargs)
        content, finish = self._replies.pop(0)
        return SimpleNamespace(
            choices=[SimpleNamespace(message=SimpleNamespace(content=content), finish_reason=finish)]
        )


@pytest.fixture
def valid_answer(masters):
    record = next(r for r in masters["fitness_01"] if r["risk_category"] != "insufficient_data")
    body = {k: record[k] for k in ("classification", "detection", "score_breakdown")}
    return json.dumps({"result": body}), record


@pytest.fixture(autouse=True)
def _no_sleep(monkeypatch):
    monkeypatch.setattr(classify_mod.time, "sleep", lambda s: None)


def test_theta_is_0_52():
    assert DEFAULT_THETA == 0.52


def test_max_audio_seconds_is_180():
    assert pipeline.MAX_AUDIO_SECONDS == 180


def test_first_attempt_uses_temperature_zero_and_20000_tokens(valid_answer):
    answer, record = valid_answer
    client = FakeClient([(answer, "stop")])
    result = classify_video_structured(client, record)
    assert result["classification"] == record["classification"]
    call = client.calls[0]
    assert call["temperature"] == 0.0
    assert call["max_tokens"] == 20000
    assert call["model"] == "zai-org/GLM-5.3-Flash"
    assert call["messages"][0]["role"] == "system"


def test_retry_after_truncated_answer_uses_temperature_0_05(valid_answer):
    answer, record = valid_answer
    client = FakeClient([("{", "length"), (answer, "stop")])
    assert classify_video_structured(client, record) is not None
    assert [c["temperature"] for c in client.calls] == [0.0, 0.05]


def test_gives_up_after_three_attempts():
    client = FakeClient([("not json", "stop")] * 3)
    assert classify_video_structured(client, {"description": "x"}) is None
    assert len(client.calls) == 3


def test_transcript_is_truncated_to_1500_characters(valid_answer):
    answer, record = valid_answer
    client = FakeClient([(answer, "stop")])
    classify_video_structured(client, {**record, "transcript": "a" * 1499 + "b" * 500})
    user_message = client.calls[0]["messages"][1]["content"]
    assert "a" * 1499 + "b" in user_message
    assert "b" * 2 not in user_message


def test_with_classification_keeps_flat_fields(valid_answer):
    answer, record = valid_answer
    result = json.loads(answer)["result"]
    merged = with_classification({"video_id": "1"}, result)
    assert merged["risk_score"] == result["classification"]["score"]
    assert merged["risk_category"] == result["classification"]["category"]
    failed = with_classification({"video_id": "1"}, None, "boom")
    assert failed["risk_category"] == "error" and failed["risk_score"] is None
