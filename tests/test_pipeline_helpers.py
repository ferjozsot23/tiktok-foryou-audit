"""Collection helpers that can be tested without a browser, a GPU or the network."""

import subprocess
from types import SimpleNamespace

from tiktok_audit.collection import pipeline
from tiktok_audit.collection.keywords import PROFILE_KEYWORDS, get_keywords
from tiktok_audit.transcription.whisper_remote import RemoteWhisperClient


def test_keywords_cover_the_three_niches_and_the_control():
    assert set(PROFILE_KEYWORDS) == {"fitness", "moda", "finanzas", "control"}
    assert "gym" in get_keywords("fitness_02")
    assert "outfit" in get_keywords("moda_03")
    assert get_keywords("control2") == []


def test_probe_duration_parses_ffprobe_output(monkeypatch, tmp_path):
    ok = SimpleNamespace(returncode=0, stdout="12.5\n")
    monkeypatch.setattr(pipeline.subprocess, "run", lambda *a, **k: ok)
    assert pipeline.probe_duration_seconds(tmp_path / "v.mp4") == 12.5


def test_probe_duration_returns_none_when_ffprobe_is_missing(monkeypatch, tmp_path):
    def boom(*a, **k):
        raise FileNotFoundError

    monkeypatch.setattr(pipeline.subprocess, "run", boom)
    assert pipeline.probe_duration_seconds(tmp_path / "v.mp4") is None


def test_fallback_ytdlp_is_optional(monkeypatch):
    monkeypatch.setattr(pipeline, "YTDLP_FALLBACK", None)
    assert [label for _, label in pipeline._ytdlp_binaries()] == ["current"]
    monkeypatch.setattr(pipeline, "YTDLP_FALLBACK", "/opt/yt-dlp-old")
    assert [label for _, label in pipeline._ytdlp_binaries()] == ["current", "fallback"]


def test_unconfigured_whisper_client_returns_none(tmp_path):
    video = tmp_path / "v.mp4"
    video.write_bytes(b"x")
    client = RemoteWhisperClient()
    assert not client.configured
    assert client.transcribe(video) is None
    assert client.test_connection() is False


def test_remote_whisper_command_uses_the_published_decoding_settings(monkeypatch, tmp_path):
    video = tmp_path / "v.mp4"
    video.write_bytes(b"x")
    commands = []

    def fake_run(argv, **kwargs):
        commands.append((argv, kwargs))
        return SimpleNamespace(returncode=0, stdout="hola mundo\n", stderr="")

    monkeypatch.setattr(subprocess, "run", fake_run)
    client = RemoteWhisperClient("gpu.example.org", "user", "whisper")
    assert client.transcribe(video) == "hola mundo"
    argv, kwargs = next((a, k) for a, k in commands if "faster_whisper" in a[-1] and "transcribe" in a[-1])
    cmd = argv[-1]
    for fragment in (
        '"large-v3"',
        'device="cuda"',
        'compute_type="float16"',
        'language="es"',
        "beam_size=5",
        "vad_filter=True",
        "min_silence_duration_ms=500",
    ):
        assert fragment in cmd
    assert kwargs["timeout"] == 180


class FakeFeedClient:
    """Stand-in for ``TikTokClient``: returns a canned feed instead of driving a browser."""

    def __init__(self, items):
        self.items = items
        self.kwargs = None

    async def collect_from_web_fyf(self, **kwargs):
        self.kwargs = kwargs
        return self.items


def test_collect_videos_numbers_positions_and_keeps_niche_flag():
    import asyncio

    items = [
        {
            "video_id": "1",
            "username": "u1",
            "url": "https://x/1",
            "description": "rutina",
            "hashtags": ["gym"],
            "niche": True,
        },
        {
            "video_id": "2",
            "username": "u2",
            "url": "https://x/2",
            "description": "otra cosa",
            "hashtags": [],
            "niche": False,
        },
    ]
    client = FakeFeedClient(items)
    out = asyncio.run(pipeline.collect_videos(client, "fitness_02", 2, {"already"}, session_num=2))
    assert client.kwargs["n_videos"] == 2 and client.kwargs["exclude_ids"] == {"already"}
    assert "gym" in client.kwargs["keywords"]  # fitness keywords were passed to the browser
    assert [(v["step_session"], v["step_global"], v["niche_match"]) for v in out] == [
        (1, 2, True),
        (2, 3, False),
    ]
    assert all(v["session"] == 2 and v["profile_id"] == "fitness_02" for v in out)


def test_control_profiles_get_no_keywords():
    import asyncio

    client = FakeFeedClient([])
    asyncio.run(pipeline.collect_videos(client, "control2", 5, set(), session_num=1))
    assert client.kwargs["keywords"] == []
