"""Remote Whisper client: transcribe a video on a GPU server over SSH.

The server runs a Docker container with ``faster-whisper`` installed (see
``infra/whisper_a100/``). The audio model is Whisper ``large-v3`` on CUDA (float16), with
voice-activity filtering (minimum silence 500 ms), beam size 5 and Spanish as the language.
It is 10-20 times faster than the local CPU path used as a fallback by the pipeline.

Usage::

    from tiktok_audit.config import Config
    from tiktok_audit.transcription.whisper_remote import RemoteWhisperClient

    client = RemoteWhisperClient.from_config(Config())
    if client.test_connection():
        text = client.transcribe(Path("video.mp4"))
"""

from __future__ import annotations

import subprocess
from pathlib import Path


class RemoteWhisperClient:
    """Transcribe videos with Whisper inside a Docker container on a remote GPU host."""

    def __init__(
        self,
        server: str | None = None,
        user: str | None = None,
        container: str | None = None,
    ):
        """
        Args:
            server: Host name or IP of the GPU server.
            user: SSH user.
            container: Name of the Docker container that has ``faster-whisper``.

        When any argument is missing the client is *not configured*: ``test_connection``
        returns ``False`` and ``transcribe`` returns ``None``, so callers fall back to local
        transcription.
        """
        self.server = server
        self.user = user
        self.container = container
        self.ssh_host = f"{user}@{server}" if server and user else None

    @classmethod
    def from_config(cls, config) -> RemoteWhisperClient:
        """Build a client from ``WHISPER_SERVER``, ``WHISPER_USER`` and ``WHISPER_CONTAINER``."""
        return cls(config.whisper_server, config.whisper_user, config.whisper_container)

    @property
    def configured(self) -> bool:
        return bool(self.ssh_host and self.container)

    def test_connection(self) -> bool:
        """Check that the container is reachable and has ``faster-whisper``."""
        if not self.configured:
            return False
        cmd = (
            f"docker exec {self.container} bash -c "
            f"'python3 -c \"import faster_whisper; print(faster_whisper.__version__)\"'"
        )
        try:
            result = subprocess.run(
                ["ssh", "-o", "ConnectTimeout=5", self.ssh_host, cmd],
                capture_output=True,
                text=True,
                timeout=30,
            )
        except subprocess.TimeoutExpired:
            return False
        return result.returncode == 0 and "." in result.stdout

    def _cleanup_remote(self, container_video: str) -> None:
        """Delete the temporary video in the container without ever blocking the pipeline.

        If the container lost its GPU or hangs, ``docker exec`` may never return (it happened
        three times in one account: 11 min, 1 h 45 min and 43 min). It is only temp-file
        cleanup, so timeouts and errors are ignored.
        """
        try:
            subprocess.run(
                [
                    "ssh",
                    "-o",
                    "ConnectTimeout=5",
                    self.ssh_host,
                    f"docker exec {self.container} rm -f {container_video}",
                ],
                capture_output=True,
                timeout=15,
            )
        except Exception:
            pass

    def transcribe(
        self,
        video_path: Path,
        language: str = "es",
        beam_size: int = 5,
        vad_filter: bool = True,
    ) -> str | None:
        """Transcribe a video on the remote server.

        Args:
            video_path: Local path to the MP4 file.
            language: Spoken language (default ``es``).
            beam_size: Whisper beam size (default 5).
            vad_filter: Use voice-activity detection to drop silence (default ``True``).

        Returns:
            The transcript, or ``None`` on any failure (not configured, copy error, timeout).
        """
        if not self.configured or not video_path.exists():
            return None

        # Paths inside the container (/tmp is writable).
        container_video = f"/tmp/whisper_video_{video_path.name}"
        host_video = f"/tmp/whisper_video_{video_path.name}"

        try:
            # 1. Copy the video to the remote host with scp, then host -> container with
            # docker cp. Do not pipe `tar | docker cp -` from macOS: macOS tags every new file
            # with the com.apple.provenance xattr, bsdtar packs it into the stream, and the
            # container's Linux filesystem rejects it ("lsetxattr: operation not supported").
            # scp transfers bytes only, so it avoids the problem.
            scp_result = subprocess.run(
                [
                    "scp",
                    "-o",
                    "ConnectTimeout=10",
                    str(video_path),
                    f"{self.ssh_host}:{host_video}",
                ],
                capture_output=True,
                text=True,
                timeout=30,
            )
            if scp_result.returncode != 0:
                return None

            copy_cmd = f"docker cp {host_video} {self.container}:{container_video} && rm -f {host_video}"
            ssh_copy = subprocess.run(
                ["ssh", self.ssh_host, copy_cmd],
                capture_output=True,
                text=True,
                timeout=30,
            )
            if ssh_copy.returncode != 0:
                return None

            # 2. Transcribe inside the container.
            vad_str = "True" if vad_filter else "False"
            transcribe_cmd = (
                f"docker exec {self.container} python3 -c '"
                f"from faster_whisper import WhisperModel; "
                f'model = WhisperModel("large-v3", device="cuda", compute_type="float16"); '
                f'segments, _ = model.transcribe("{container_video}", '
                f'language="{language}", beam_size={beam_size}, vad_filter={vad_str}, '
                f"vad_parameters=dict(min_silence_duration_ms=500)); "
                f'text = " ".join(s.text.strip() for s in segments); '
                f"print(text)"
                f"'"
            )
            ssh_result = subprocess.run(
                ["ssh", self.ssh_host, transcribe_cmd],
                capture_output=True,
                text=True,
                timeout=180,  # 3 minutes at most per video
            )

            # 3. Remove the remote file.
            self._cleanup_remote(container_video)

            if ssh_result.returncode != 0:
                return None
            return ssh_result.stdout.strip()

        except subprocess.TimeoutExpired:
            self._cleanup_remote(container_video)
            return None
        except Exception:
            return None

    def transcribe_batch(
        self,
        video_paths: list[Path],
        language: str = "es",
        beam_size: int = 5,
    ) -> dict[str, str]:
        """Transcribe several videos; returns ``{video_id: transcript}`` for the successful ones."""
        results = {}
        for path in video_paths:
            transcript = self.transcribe(path, language, beam_size)
            if transcript:
                results[path.stem] = transcript
        return results
