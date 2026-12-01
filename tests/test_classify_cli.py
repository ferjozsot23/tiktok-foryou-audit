"""The classifier command line: skips scored records, classifies the rest, writes the merged file."""

import json
import sys
from types import SimpleNamespace

from tiktok_audit.classification import classify as classify_mod


class FakeOpenAI:
    """Stand-in for ``openai.OpenAI`` that always answers with the same valid classification."""

    answer = ""
    calls = 0

    def __init__(self, **kwargs):
        self.chat = SimpleNamespace(completions=SimpleNamespace(create=self._create))

    def _create(self, **kwargs):
        type(self).calls += 1
        message = SimpleNamespace(content=type(self).answer)
        return SimpleNamespace(choices=[SimpleNamespace(message=message, finish_reason="stop")])


def test_cli_classifies_unscored_records_and_skips_scored_ones(masters, tmp_path, monkeypatch):
    scored = next(r for r in masters["fitness_01"] if r["risk_category"] == "harmful")
    FakeOpenAI.answer = json.dumps(
        {"result": {k: scored[k] for k in ("classification", "detection", "score_breakdown")}}
    )
    FakeOpenAI.calls = 0
    unscored = {
        k: v
        for k, v in scored.items()
        if k not in ("classification", "detection", "score_breakdown", "risk_score", "risk_category")
    }
    dataset = tmp_path / "videos.json"
    dataset.write_text(json.dumps([unscored, scored]))

    monkeypatch.setitem(sys.modules, "openai", SimpleNamespace(OpenAI=FakeOpenAI))
    monkeypatch.setattr(classify_mod.time, "sleep", lambda s: None)
    monkeypatch.setenv("LLM_BASE_URL", "http://llm.invalid/v1")
    monkeypatch.setenv("LLM_API_KEY", "test")
    monkeypatch.chdir(tmp_path)
    monkeypatch.setattr(sys, "argv", ["classify", "--dataset", str(dataset), "--inplace"])
    classify_mod.main()

    out = json.loads(dataset.read_text())
    assert FakeOpenAI.calls == 1  # the already classified record is not sent again
    assert out[0]["risk_category"] == "harmful" and out[0]["risk_score"] == scored["risk_score"]
    assert out[0]["classification"] == scored["classification"]
    assert out[1] == scored
