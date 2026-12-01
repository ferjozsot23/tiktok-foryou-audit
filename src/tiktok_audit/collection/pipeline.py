"""Collect one session of the For You feed of an audit account.

Each run is a SESSION of ``--videos`` videos (default 45): a browser scrolls the feed, the videos
are downloaded, transcribed (remote Whisper or local CPU) and classified, and the MP4 files are
deleted right after transcription. Videos accumulate in a per-profile *master* JSON
(``data/masters/<profile>_master.json``) with automatic de-duplication; one raw file per session is
written to ``data/sessions/``.

Usage::

    python -m tiktok_audit.collection.pipeline --profile fitness_01 --session-id <sid>
    python -m tiktok_audit.collection.pipeline --profile fitness_01 --session-id <sid> --videos 45 --target 200
    python -m tiktok_audit.collection.pipeline --profile control    --session-id <sid> --videos 45

or, once the package is installed, ``tiktok-audit-collect``. The account must have been trained
beforehand (the study did it by hand in the mobile app, see ``docs/COLLECTION.md``). The script
stops only if the ``--target`` total has already been reached.
"""

import argparse
import asyncio
import json
import logging
import os
import shutil
import subprocess
import sys
import time
from datetime import datetime
from pathlib import Path

from tiktok_audit import paths as _paths
from tiktok_audit.classification.classify import classify_video_structured, with_classification
from tiktok_audit.collection.client import TikTokClient
from tiktok_audit.collection.keywords import get_keywords
from tiktok_audit.config import Config
from tiktok_audit.infra.dns_override import apply_llm_dns_override, llm_reachable
from tiktok_audit.transcription.whisper_remote import RemoteWhisperClient

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(message)s",
    force=True,
)


def _print(*args, **kwargs) -> None:
    print(*args, **kwargs)
    sys.stdout.flush()


MASTERS_DIR = _paths.MASTERS_DIR
SESSIONS_DIR = _paths.SESSIONS_DIR
DOWNLOADS_DIR = _paths.DOWNLOADS_DIR
YTDLP = os.environ.get("YTDLP_BIN", "yt-dlp")
# Optional older yt-dlp used as a fallback if TikTok breaks compatibility with the newer one.
YTDLP_FALLBACK = os.environ.get("YTDLP_FALLBACK_BIN") or None
FFPROBE = shutil.which("ffprobe") or "ffprobe"
MAX_AUDIO_SECONDS = 180  # videos with audio longer than this are discarded (not real shorts)


def set_output_root(root: str) -> None:
    """Write masters, sessions and downloads under ``root`` instead of the default data directory."""
    global MASTERS_DIR, SESSIONS_DIR, DOWNLOADS_DIR
    base = Path(root)
    MASTERS_DIR = base / "masters"
    SESSIONS_DIR = base / "sessions"
    DOWNLOADS_DIR = base / "downloads"


def master_path(profile_id: str) -> Path:
    return MASTERS_DIR / f"{profile_id}_master.json"


def load_master(profile_id: str) -> tuple[list[dict], set[str]]:
    """Returns (records, existing_video_ids)."""
    p = master_path(profile_id)
    if p.exists():
        records = json.loads(p.read_text(encoding="utf-8"))
        return records, {r["video_id"] for r in records}
    return [], set()


def save_master(profile_id: str, records: list[dict]) -> None:
    MASTERS_DIR.mkdir(parents=True, exist_ok=True)
    master_path(profile_id).write_text(json.dumps(records, ensure_ascii=False, indent=2), encoding="utf-8")


def save_session(profile_id: str, records: list[dict], prefix: str, ts: str) -> Path:
    """Save a session file with a timestamp. prefix: 'raw' or 'session'."""
    SESSIONS_DIR.mkdir(parents=True, exist_ok=True)
    path = SESSIONS_DIR / f"{prefix}_{profile_id}_{ts}.json"
    path.write_text(json.dumps(records, ensure_ascii=False, indent=2), encoding="utf-8")
    return path


# ─────────────────────────────────────────────
# PHASE 2: DOM Collection
# ─────────────────────────────────────────────


async def collect_videos(
    client: TikTokClient,
    profile_id: str,
    n_videos: int,
    exclude_ids: set[str],
    session_num: int,
) -> list[dict]:
    keywords = get_keywords(profile_id)
    _print(f"[PHASE 2] Session {session_num} — target: {n_videos} new videos")
    if keywords:
        _print(f"[PHASE 2] Keywords ({len(keywords)}): {', '.join(keywords[:8])}…")
    else:
        _print("[PHASE 2] No keywords: control mode (uniform 10-15 s dwell)")
    _print(f"[PHASE 2] Excluding {len(exclude_ids)} already collected videos")

    raw = await client.collect_from_web_fyf(
        n_videos=n_videos,
        keywords=keywords,
        exclude_ids=exclude_ids,
    )

    videos = []
    for i, item in enumerate(raw, 1):
        niche = item.get("niche", False)
        videos.append(
            {
                "session": session_num,
                "step_global": len(exclude_ids) + i,
                "step_session": i,
                "video_id": item["video_id"],
                "username": item["username"],
                "url": item["url"],
                "description": item["description"],
                "hashtags": item["hashtags"],
                "play_addr": item.get("play_addr", ""),
                "duration_ms": item.get("duration_ms", 0),
                "niche_match": niche,  # Indicates whether it matches the niche's keywords
                "profile_id": profile_id,
                "collected_at": datetime.now().isoformat(),
            }
        )
        tag = "NICHE" if niche else "skip "
        _print(f"  [{tag}] step_global={len(exclude_ids) + i}  @{item['username']}  {item['video_id']}")

    _print(f"[PHASE 2] {len(videos)} new videos collected")
    return videos


# ─────────────────────────────────────────────
# PHASE 3 + 4: Download → Transcription → Delete MP4
# ─────────────────────────────────────────────


def _ytdlp_binaries() -> list[tuple[str, str]]:
    """yt-dlp executables to try in order (the fallback, if configured, comes second)."""
    bins = [(YTDLP, "current")]
    if YTDLP_FALLBACK:
        bins.append((YTDLP_FALLBACK, "fallback"))
    return bins


def _load_local_whisper():
    """Load Whisper large-v3 on CPU (int8). Imported lazily: the dependency is optional."""
    from faster_whisper import WhisperModel

    return WhisperModel("large-v3", device="cpu", compute_type="int8")


def probe_duration_seconds(path: Path) -> float | None:
    """Audio/video duration in seconds via ffprobe, or None if it fails."""
    try:
        result = subprocess.run(
            [FFPROBE, "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", str(path)],
            capture_output=True,
            text=True,
            timeout=30,
        )
    except (OSError, subprocess.TimeoutExpired):
        return None  # no ffprobe or hung process: don't block the session
    if result.returncode != 0:
        return None
    try:
        return float(result.stdout.strip())
    except ValueError:
        return None


def download_and_transcribe(videos: list[dict], max_retries: int = 2) -> tuple[dict[str, str], set[str]]:
    """Download, transcribe, and delete each MP4 immediately.

    Videos whose audio lasts longer than MAX_AUDIO_SECONDS are discarded entirely
    (probably re-uploaded livestreams, not real shorts) — they are not
    transcribed and their video_id is returned in skipped_ids to exclude them from
    the session's final record.

    Args:
        videos: List of videos to process
        max_retries: Number of retries for failed downloads (default: 2)
    """
    DOWNLOADS_DIR.mkdir(parents=True, exist_ok=True)

    # Try to use remote A100, fallback to local CPU
    _print("[PHASE 4] Initializing Whisper large-v3…")
    whisper_remote = RemoteWhisperClient.from_config(Config())
    use_remote = whisper_remote.test_connection()

    if use_remote:
        _print("[PHASE 4] Using remote A100 (CUDA float16) — 10-15x speedup")
        whisper_local = None
    else:
        _print("[PHASE 4] A100 not available, using local CPU (int8)")
        whisper_local = _load_local_whisper()

    transcripts: dict[str, str] = {}
    skipped_ids: set[str] = set()

    for i, v in enumerate(videos, 1):
        vid = v["video_id"]
        mp4 = DOWNLOADS_DIR / f"{vid}.mp4"

        # — Duration known in advance (comes from the feed scrape) —
        # discard without downloading anything if we already know it's too long.
        duration_ms = v.get("duration_ms") or 0
        if duration_ms and duration_ms / 1000 > MAX_AUDIO_SECONDS:
            _print(
                f"  [{i}/{len(videos)}] skipped {vid} without downloading: duration {duration_ms / 1000 / 60:.1f}min > {MAX_AUDIO_SECONDS / 60:.0f}min"
            )
            skipped_ids.add(vid)
            continue

        # — Download with automatic retry, falling back to an older yt-dlp version —
        if not mp4.exists():
            download_ok = False
            for ytdlp_bin, label in _ytdlp_binaries():
                for attempt in range(1, max_retries + 1):
                    _print(
                        f"  [{i}/{len(videos)}] Downloading {vid}… ({label}, attempt {attempt}/{max_retries})"
                    )
                    result = subprocess.run(
                        [ytdlp_bin, "--no-playlist", "--quiet", "-o", str(mp4), v["url"]],
                        capture_output=True,
                        text=True,
                    )
                    if result.returncode == 0:
                        download_ok = True
                        break
                    else:
                        _print(
                            f"  [{i}/{len(videos)}] attempt {attempt} ({label}) failed: {result.stderr[:80]}"
                        )
                        if attempt < max_retries:
                            time.sleep(2)  # pause between retries
                if download_ok:
                    break

            if not download_ok:
                _print(f"  [{i}/{len(videos)}] download {vid} failed with both yt-dlp versions")
                transcripts[vid] = ""
                continue

        # — Verification with the REAL duration of the downloaded file, always —
        # The feed duration can be missing or wrong (e.g. in seconds instead of ms:
        # a 22-minute movie was read as 1.3 s and slipped through). ffprobe is cheap and is the
        # reliable source; if it fails (None) it is not discarded, same as before.
        duration = probe_duration_seconds(mp4)
        if duration is not None and duration > MAX_AUDIO_SECONDS:
            motivo = "no prior metadata" if not duration_ms else "feed metadata didn't match"
            _print(
                f"  [{i}/{len(videos)}] skipped {vid}: duration {duration / 60:.1f}min > {MAX_AUDIO_SECONDS / 60:.0f}min ({motivo})"
            )
            skipped_ids.add(vid)
            mp4.unlink()
            continue

        # — Transcription —
        try:
            if use_remote:
                # Use remote A100
                text = whisper_remote.transcribe(
                    mp4,
                    language="es",
                    beam_size=5,
                    vad_filter=True,
                )
                if not text:
                    # Fallback to local if A100 fails
                    _print(f"  [{i}/{len(videos)}] A100 failed, using local CPU")
                    if not whisper_local:
                        whisper_local = _load_local_whisper()
                    segments, _ = whisper_local.transcribe(
                        str(mp4),
                        language="es",
                        beam_size=5,
                        vad_filter=True,
                        vad_parameters=dict(min_silence_duration_ms=500),
                    )
                    text = " ".join(s.text.strip() for s in segments)
            else:
                # Use local CPU
                segments, _ = whisper_local.transcribe(
                    str(mp4),
                    language="es",
                    beam_size=5,
                    vad_filter=True,
                    vad_parameters=dict(min_silence_duration_ms=500),
                )
                text = " ".join(s.text.strip() for s in segments)
        except Exception as e:
            _print(f"  [{i}/{len(videos)}] transcription {vid} failed ({e.__class__.__name__})")
            text = ""

        transcripts[vid] = text
        if text:
            _print(f'  [{i}/{len(videos)}] {vid} → "{text[:60]}…"')

        # — Delete MP4 immediately —
        if mp4.exists():
            mp4.unlink()
            _print(f"  [{i}/{len(videos)}] MP4 deleted ({vid})")

    _print(
        f"[PHASE 3+4] Complete — {len(transcripts)} videos processed, {len(skipped_ids)} skipped due to duration"
    )
    return transcripts, skipped_ids


# ─────────────────────────────────────────────
# PHASE 6: LLM Classification
# ─────────────────────────────────────────────


def classify_records(records: list[dict]) -> list[dict]:
    """Classify records with the structured prompt; failures become ``error`` records.

    ``classify_video_structured`` already retries (3 attempts, temperature 0.0 then 0.05), so the
    OpenAI SDK's own retries are disabled to avoid multiplying the waiting time.
    """
    config = Config()
    apply_llm_dns_override(config)  # idempotent; also covers scripts that import this function
    ok, reason = llm_reachable(config)
    if not ok:
        # Without the LLM there is no point in waiting 120 s x 3 attempts per video: mark every
        # record as an error right away; they can be reclassified later with classify.py.
        _print(
            f"[WARN] LLM not reachable ({reason}); skipping classification, {len(records)} videos marked 'error'"
        )
        return [with_classification(rec, None, "LLM unavailable at classification time") for rec in records]
    _print(f"[PHASE 6] Classifying {len(records)} videos with {config.llm_model} (full structure)...")
    from openai import OpenAI

    client = OpenAI(
        base_url=config.llm_base_url,
        api_key=config.llm_api_key.get_secret_value(),
        timeout=600.0,  # a hung socket must not block forever; generous because a saturated server
        # can take 130-450 s for a 4-5k-token answer
        max_retries=0,
    )
    classified = []
    for i, rec in enumerate(records, 1):
        try:
            result = classify_video_structured(client, rec, model=config.llm_model)
            if result is None:
                _print(
                    f"  [{i}/{len(records)}] classification of @{rec.get('username')} failed after retries"
                )
            merged = with_classification(rec, result, "failed after multiple attempts")
        except Exception as e:
            _print(
                f"  [{i}/{len(records)}] classification of @{rec.get('username')} failed ({e.__class__.__name__}: {e})"
            )
            merged = with_classification(rec, None, str(e))
        classified.append(merged)

        category = merged["risk_category"]
        score = merged["risk_score"]
        score_str = (
            f"{score:.3f}" if score is not None else "null" if category == "insufficient_data" else "N/A "
        )
        _print(f"  [{i}/{len(records)}] score={score_str} {category.upper():<18} @{rec.get('username')}")
        if i < len(records):
            time.sleep(0.5)

    insuf = sum(1 for r in classified if r["risk_category"] == "insufficient_data")
    valid = [r["risk_score"] for r in classified if r["risk_score"] is not None]
    _print(f"[PHASE 6] Done: scored {len(valid)} | insufficient_data {insuf}")
    return classified


# ─────────────────────────────────────────────
# MAIN
# ─────────────────────────────────────────────


async def main() -> None:
    parser = argparse.ArgumentParser(
        description="Collect one session of the For You feed of an audit account."
    )
    parser.add_argument("--profile", required=True, help="Profile id, e.g. fitness_01 or control")
    parser.add_argument("--session-id", help="TikTok sessionid cookie (default: SESSION_ID from .env)")
    parser.add_argument(
        "--videos", type=int, default=45, help="Videos to collect in this session (default: 45)"
    )
    parser.add_argument(
        "--target",
        type=int,
        default=200,
        help="Target total per profile; the script stops if it was already reached (default: 200)",
    )
    parser.add_argument(
        "--output-root",
        default=None,
        help="Directory holding masters/, sessions/ and downloads/ (default: <repo>/data, or $TIKTOK_AUDIT_DATA).",
    )
    args = parser.parse_args()

    if args.output_root:
        set_output_root(args.output_root)

    config = Config()
    if apply_llm_dns_override(config):
        _print(f"[INIT] GLM: DNS forced to {config.llm_public_ip} (VPN connected)")
    session_id = args.session_id or config.session_id
    if not session_id:
        _print("[ERROR] Missing session_id — use --session-id or set SESSION_ID in .env")
        sys.exit(1)

    # Load accumulated state
    existing_records, existing_ids = load_master(args.profile)
    total_so_far = len(existing_records)
    session_num = (
        (max((r.get("session", 0) for r in existing_records), default=0) + 1) if existing_records else 1
    )

    _print(f"\n{'=' * 60}")
    _print(f"  Profile   : {args.profile}")
    _print(f"  Session   : {session_num}")
    _print(f"  Accumulated : {total_so_far} / {args.target} videos")
    _print(f"  This session : {args.videos} new videos")
    _print(f"{'=' * 60}\n")

    if total_so_far >= args.target:
        _print(f"[OK] Target {args.target} already reached ({total_so_far} videos). Nothing to do.")
        return

    remaining = args.target - total_so_far
    n_this_session = min(args.videos, remaining)

    storage_path = _paths.AUTH_DIR / f"{args.profile}.json"
    _print(f"[INIT] Starting browser — storage: {storage_path}")
    client = await TikTokClient.from_session(session_id, storage_state_path=storage_path)
    _print("[INIT] Browser session ready")

    videos = await collect_videos(client, args.profile, n_this_session, existing_ids, session_num)
    await client.close()

    if not videos:
        _print("[ERROR] No videos were collected. Check the cookies.")
        return

    # Every video is processed, not only the niche matches: this removes selection bias and lets
    # the analysis report both the total exposure and the niche-only exposure.
    n_match = sum(1 for v in videos if v.get("niche_match"))
    _print(
        f"[PHASE 3] Processing all {len(videos)} videos (niche_match=true: {n_match}, false: {len(videos) - n_match})"
    )

    transcripts, skipped_ids = download_and_transcribe(videos)
    if skipped_ids:
        videos = [v for v in videos if v["video_id"] not in skipped_ids]

    # Assemble final records (not yet classified)
    new_records = [
        {
            **{
                k: v[k]
                for k in (
                    "session",
                    "step_global",
                    "step_session",
                    "video_id",
                    "username",
                    "url",
                    "description",
                    "hashtags",
                    "niche_match",
                    "profile_id",
                    "collected_at",
                )
            },
            "transcript": transcripts.get(v["video_id"], ""),
            "collection_method": "web_dom",
        }
        for v in videos
    ]

    # Shared timestamp for raw + session of this run
    ts = datetime.now().strftime("%Y%m%d_%H%M%S")

    # ── CHECKPOINT raw: collection complete, no transcripts or scores yet ──
    raw_path = save_session(args.profile, new_records, "raw", ts)
    save_master(args.profile, existing_records + new_records)
    _print(f"[CHECKPOINT] raw saved → {raw_path.name}")

    # ── Phase 6: LLM classification ─────────────────────────────
    try:
        new_records = classify_records(new_records)
    except Exception as e:
        _print(f"[ERROR] Classification failed: {e.__class__.__name__}: {e}")
        _print(
            "[WARN] Videos were saved unclassified; classify them later with "
            "`python -m tiktok_audit.classification.classify --dataset <master> --inplace`"
        )

    # ── Save final session + updated master ─────────────
    session_path = save_session(args.profile, new_records, "session", ts)
    updated = existing_records + new_records
    save_master(args.profile, updated)

    new_total = len(updated)
    classified = sum(1 for r in new_records if r.get("risk_category") not in (None, "error"))
    insuf = sum(1 for r in new_records if r.get("risk_category") == "insufficient_data")
    _print(f"\n{'=' * 60}")
    _print(f"  Session {session_num} completed: +{len(new_records)} videos")
    _print(f"  Classified: {classified} | insufficient_data: {insuf}")
    _print(f"  Raw:     {raw_path.name}")
    _print(f"  Session: {session_path.name}")
    _print(f"  Master:  {master_path(args.profile).name}  ({new_total} / {args.target} total)")
    if new_total >= args.target:
        _print(f"  TARGET {args.target} REACHED — collection complete")
    else:
        _print(
            f"  {args.target - new_total} videos remaining (~{-(-(args.target - new_total) // args.videos)} more sessions)"
        )
    _print(f"{'=' * 60}")


def cli() -> None:
    """Console entry point (``tiktok-audit-collect``)."""
    asyncio.run(main())


if __name__ == "__main__":
    cli()
