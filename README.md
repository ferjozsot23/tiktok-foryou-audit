# TikTok For You audit: code and data

Code and data behind **"Algorithmic Audit of TikTok's For You Feed: Exposure to Digital Well-Being Risk for Spanish-Speaking Youth"**
(Fernando Soto, Master's in Artificial Intelligence, Universidad San Francisco de Quito USFQ, 2026).

Twelve new TikTok accounts (Ecuador, Spanish, registered with birth years 2002-2007, so aged 18-24) browsed the For You feed:
three niches (fitness, fashion, finance) x (three trained accounts + one cold-start control). A language-model classifier
scored every captured video for risk to well-being, and trajectory metrics (SFH, CWR, AV, PSI, CUSUM) compare trained accounts with controls.

| | Trained accounts | Controls |
|---|---|---|
| Scored videos | 709 | 207 |
| Harmful videos (score >= 0.52) | 147 (20.7 %) | 9 (4.3 %) |
| Sessions whose first video was already harmful (SFH = 1) | 12 of 27 | 0 of 9 |

36 sessions, 1,081 feed positions, 1,038 saved videos (916 scored, 122 with insufficient data). Profile sensitivity index PSI = 1.49.
These numbers are checked by the test suite against the shipped data. The study measures **exposure, not effect**: no people were observed and the scores are
a classifier's measure (validated on 49 videos, kappa = 0.671, inside the calibration sample). See the paper for scope and limits.

> **Paper:** F. Soto, "Algorithmic Audit of TikTok's For You Feed: Exposure to Digital Well-Being Risk for Spanish-Speaking Youth", Universidad San Francisco de Quito USFQ, 2026.

## Quick start (reproduce the paper's numbers, no accounts or servers needed)

```bash
python -m venv .venv && source .venv/bin/activate
pip install -e ".[dev]"          # Python >= 3.11 (tested with 3.12)
pytest                           # ~20 s: schema, data counts, prompts, constants, kappa, paper numbers

# Per-session metrics and tables (R1-R8) from data/masters -> a folder of your choice
python -m tiktok_audit.analysis.audit_masters   --out out/
python -m tiktok_audit.analysis.run_protocol    --out out/ --theta 0.52
python -m tiktok_audit.analysis.aggregate_results --protocol out/ --out out/

# The numbers and tables the paper prints, and its figures
python paper/make_fig_preguntas.py --out paper/build
python paper/make_figs_extra.py    --out paper/build
python paper/generar_numeros_tablas.py --out paper/build
```

The files written to `out/` match the ones in [`results/`](results/): CSV tables are identical (R3, R4, R5 and `resultados_numeros.json` agree to within 1e-9 of floating-point noise); figures can differ in pixels across matplotlib versions.
`paper/build/generated/numeros.tex` holds one LaTeX macro per figure cited in the paper.
The whole chain runs in a few seconds on a laptop CPU. `requirements-lock.txt` lists the exact versions it was verified with.

## What is where

| Path | Content |
|---|---|
| `src/tiktok_audit/collection/` | Feed capture (Playwright), niche keyword lists, session pipeline (download, transcribe, classify) |
| `src/tiktok_audit/transcription/` | Remote (SSH + Docker + GPU) Whisper client; local CPU fallback lives in the pipeline |
| `src/tiktok_audit/classification/` | Frozen prompts (`prompts/`), output schema, classifier |
| `src/tiktok_audit/metrics/` | SFH, CWR, AV, PSI, CUSUM (pure functions) and trajectory loader |
| `src/tiktok_audit/analysis/` | Integrity audit, per-session protocol, aggregate tables R1-R8 |
| `src/tiktok_audit/validation/` | Ground truth, inter-annotator agreement, classifier-vs-human kappa |
| `data/masters/` | **One JSON per account** (12): every saved video with its transcript, score and mechanisms |
| `data/sessions/` | One file per capture session (raw capture and final) |
| `data/validation/` | Labels of the two annotators, adjudication, ground truth, classifier output on the 49 calibration videos |
| `results/` | Official tables, per-session metrics, integrity audit, hash manifest |
| `paper/` | Scripts that regenerate the paper's numbers, tables and figures from `results/` and `data/` |
| `tests/` | Unit and data-integrity tests; `tests/integration/` needs live servers (`pytest --run-integration`) |
| `docs/` | [Data sheet](docs/DATA.md), [prompt and model](docs/PROMPT_AND_MODEL.md), [collection protocol](docs/COLLECTION.md), [ethics and terms of service](docs/ETHICS.md), annotation guidelines, prompt design notes |

## Running a new collection or classification

You need your own TikTok test account(s), the `sessionid` cookie of a logged-in browser, an OpenAI-compatible endpoint serving the
classifier model, and (optionally) a GPU server for Whisper. Copy `.env.example` to `.env` and fill it in, then:

```bash
pip install -e ".[collect]"       # playwright, faster-whisper, yt-dlp, openai; also: playwright install chromium; ffmpeg/ffprobe on the PATH
python -m tiktok_audit.collection.pipeline --profile fitness_01 --videos 30
python -m tiktok_audit.classification.classify --dataset data/masters/fitness_01_master.json --inplace
```

Read [`docs/COLLECTION.md`](docs/COLLECTION.md) first. Important points:

* **Account training was manual** (about five days, one hour per day, in the mobile app). No script in this repository trains accounts; the pipeline only
  *collects* a session with a fixed dwell-time rule.
* **Platform changes.** TikTok changes its web app and download behavior without notice. The capture client was extracted unchanged from the code that
  produced the data; expect to adapt it if the platform has changed.
* **Terms of service.** Automated collection may breach TikTok's terms of service. The study limited it to 12 accounts and 36 sessions. Use it only on accounts you own,
  at small scale, and read [`docs/ETHICS.md`](docs/ETHICS.md).
* **Cost and hardware.** Reproducing the numbers needs no GPU and no paid service. Re-classifying the 1,038 videos needs an LLM endpoint
  (the study used GLM-5.3-Flash, open weights, on a university server). Transcription used Whisper large-v3 on an NVIDIA A100 server; the local CPU fallback (int8) is slower (see `docs/COLLECTION.md`).

## Data and privacy

Creator usernames are **pseudonymized** (`creator_<hash>`), profile URLs are removed, and `@mentions` inside texts are pseudonymized. Texts (descriptions, hashtags, transcripts)
are excerpts of public posts written by third parties; they are shared for verification only. Details, field dictionary, counts and known issues are in [`docs/DATA.md`](docs/DATA.md).

## License

Code: [MIT](LICENSE). Data created by this study (scores, labels, metadata, tables): [CC BY 4.0](data/LICENSE.md). Third-party text excerpts remain under their authors' rights.
