# Collection protocol

This page describes how the data were collected so that the study can be audited or repeated. It is not a recommendation to scrape TikTok: read [`ETHICS.md`](ETHICS.md) first.

## 1. Accounts and training (manual)

* 12 new accounts, region Ecuador, language Spanish, birth years 2002-2007 (18-24 years old during the sessions). Three niches (fitness, fashion, finance); each niche has three trained accounts and one control.
* **Training was done by hand** in the mobile app, about five days on average, one hour per day: scrolling the feed, searching niche keywords, watching and liking videos, following creators, and watching niche videos for longer.
  **No script in this repository trains accounts**, and none creates accounts. The length of the training is an operational choice; whether five days suffice was not tested.
* Controls were never trained (cold start).

## 2. Capture of a session

`python -m tiktok_audit.collection.pipeline --profile <account> --videos N` runs one session:

1. A headless Chromium (Playwright; desktop Chrome 131 on macOS user agent, locale `en-US`) loads `https://www.tiktok.com/foryou` with the account's `sessionid` cookie.
   The browser state of each account is kept between sessions (`auth/<account>.json`, git-ignored).
2. The client records the responses that the page itself receives from TikTok's recommendation endpoint (video id, author, description, hashtags, duration). It never calls the private API itself.
3. It advances with the arrow-down key. After 12 consecutive advances without a new video it reloads the feed.
4. **Dwell rule.** For a trained account, a video whose description or hashtags contain a keyword of the account's niche is watched for 60-90 % of its duration, clamped to 15-45 s;
   any other video is watched for 2-5 s. Keyword lists (`collection/keywords.py`) have 124 (fitness), 234 (fashion) and 98 (finance) terms. Controls have no keywords and dwell 10-15 s on every video.
5. No likes, follows, comments or searches are made during capture; dwell time is the only signal sent back.

Each account was browsed in three sessions over one or two calendar days (28 to 35 feed positions per session). Sessions ran from a residential network in Ecuador.

## 3. Processing

* Videos longer than **180 s** are discarded (the duration reported by the feed before download, and the duration of the file after it). Feed positions are counted before this filter.
* Each video is downloaded with `yt-dlp` (an optional older build can be set in `YTDLP_FALLBACK_BIN`), transcribed, and deleted.
* **Transcription:** Whisper large-v3, Spanish forced, beam size 5, voice-activity filter with 500 ms minimum silence. Preferred path: a GPU server reached over SSH that runs a Docker container with `faster-whisper`
  (`transcription/whisper_remote.py`: `scp` to the host, `docker cp` into the container, `docker exec`, remove). Fallback when the server is unreachable: local CPU, int8.
  In one production comparison of 20 videos per mode, the GPU path took about 15 s per video and the CPU path about 36.5 s (network transfer dominates the GPU path). The logs do not record which videos used the fallback.
* **Classification:** see [`PROMPT_AND_MODEL.md`](PROMPT_AND_MODEL.md).
* Results are merged into `data/masters/<account>_master.json` (de-duplicated) and one file per session is written to `data/sessions/`.

## 4. Configuration

Copy `.env.example` to `.env`:

| Variable | Use |
|---|---|
| `SESSION_ID` | `sessionid` cookie of the account being browsed (or pass `--session-id`) |
| `LLM_BASE_URL`, `LLM_API_KEY`, `LLM_MODEL` | Classifier endpoint |
| `LLM_PUBLIC_IP` | Optional: force the endpoint host to resolve to this IP (split-DNS/VPN workaround) |
| `WHISPER_SERVER`, `WHISPER_USER`, `WHISPER_CONTAINER` | Optional remote Whisper (SSH key login and a container with `faster-whisper`); unset = local CPU |
| `TIKTOK_AUDIT_DATA`, `TIKTOK_AUDIT_AUTH_DIR` | Optional: where `masters/`, `sessions/`, `downloads/` and the browser states live |
| `YTDLP_BIN`, `YTDLP_FALLBACK_BIN` | Optional: `yt-dlp` executables |

System requirements for a collection: `ffmpeg`/`ffprobe` on the PATH, `playwright install chromium`, and a stable residential connection.

## 5. Known limits of the capture

* A headless browser on one machine and one IP: results describe what these accounts saw, not what TikTok shows everyone.
* Dwell time is a deliberate treatment; the niche signals belong to the intervention.
* Early runs had a unit error in the duration filter; see Known issues in [`DATA.md`](DATA.md).
