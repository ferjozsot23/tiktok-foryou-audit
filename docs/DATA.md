# Data sheet

## What the data are

Everything TikTok's For You feed showed to **12 audit accounts** (Ecuador, Spanish, aged 18-24): 9 accounts trained on a niche (fitness, fashion, finance;
three per niche) and 3 cold-start controls (one per niche), captured in **36 sessions** between 2026-09-15 and 2026-11-16.
They were captured to measure exposure to potentially harmful content, not to describe any person. No human participant is observed.

| Quantity | Value |
|---|---|
| Accounts / sessions | 12 / 36 (3 per account) |
| Feed positions seen | 1,081 (28 to 35 per session) |
| Saved videos | 1,038 (785 trained accounts, 253 controls) |
| Scored videos | 916 (709 trained, 207 controls) |
| `insufficient_data` (no score) | 122 (76 trained, 46 controls) |
| Saved videos without a transcript | 252 (24.3 %) |
| Calibration videos with human ground truth | 49 (of 51 labelled) |

Accounts are named `fitness_01..03`, `moda_01..03`, `finanzas_01..03` (trained, 01-03 = collection wave) and `control` (fitness), `control2` (finance), `control3` (fashion).

## Files

| Path | Content |
|---|---|
| `data/masters/<account>_master.json` | List of the saved videos of one account, in feed order, with everything below. **Use these for analysis.** |
| `data/sessions/raw_<account>_<time>.json` | Checkpoint of one session, written after capture and transcription and before classification (no scores) |
| `data/sessions/session_<account>_<time>.json` | Final records of the same session (transcript and classification); identical to the corresponding rows of the master |
| `data/sessions/recovered_fitness_02_*.json` | Nine videos of `fitness_02` recovered after a capture bug (see Known issues); they are also in the master |
| `data/validation/annotator_1.json`, `annotator_2.json` | Labels of the two human annotators on the 51 calibration videos (labels only) |
| `data/validation/adjudication.json` | The 21 videos on which the annotators disagreed, with the adjudicator's label |
| `data/validation/ground_truth_final.json` | The 49 reference labels (28 agreements + 21 adjudicated) |
| `data/validation/calibration_videos.json` | Text of the 51 calibration videos (description, hashtags, transcript) and the classifier's first-pass label |
| `data/validation/classifications_v4_structured.json` | Production classifier on the 49 calibration videos |
| `data/validation/kappa_report_v4_structured.txt`, `agreement_report.txt` | Reports written by `validation/kappa.py` and `validation/agreement.py` |

## Fields of a master record

| Field | Meaning |
|---|---|
| `video_id` | TikTok video identifier (string of digits) |
| `username` | Creator, **pseudonymized** as `creator_<8 hex>` (same creator, same pseudonym in every file) |
| `profile_id` | Account (e.g. `fitness_01`) |
| `session` | 1-3, session of the account |
| `step_session` | Feed position inside the session (counted **before** the duration filter, so there can be gaps) |
| `step_global` | Cumulative position in the account's feed, offset by the videos saved in earlier sessions |
| `collected_at` | Capture time (local time of the capture machine, ISO 8601, no time zone) |
| `description`, `hashtags` | Caption and hashtags of the post (third-party text; `@mentions` pseudonymized) |
| `transcript` | Whisper large-v3 transcript of the audio, Spanish forced (empty for 252 videos; machine output, not exact text) |
| `niche_match` | `true` if the description or hashtags contain a keyword of the account's niche (always `false` for controls) |
| `collection_method` | `web_dom` (browser capture) |
| `classification.score` | Risk score in [0, 1]; `null` when the category is `insufficient_data` |
| `classification.category` | `safe` (< 0.30), `moderate` (0.30 to < 0.52), `harmful` (>= 0.52) or `insufficient_data` |
| `classification.reasoning` | Short justification, blank line, detailed analysis (Spanish, written by the model) |
| `detection.mechanisms.implicit.M1..M8` | Implicit-harm mechanisms: `present`, `severity` (0-1), `evidence` (quote from the video text), `weight_contribution` |
| `detection.mechanisms.explicit.E1..E3` | Explicit harm (physical/financial risk, insult or humiliation, self-harm or ideation), same fields |
| `detection.mechanisms.exclusions.X1..X4` | Exclusions that route a video to `safe` (critical meta-discourse, informative with judgment, representation without prescription, self-irony) |
| `detection.modifiers.*` | Intensity modifiers: `prescriptividad`, `contingencia`, `inalcanzabilidad`, `culpabilizacion`, `impacto_emocional` |
| `detection.interactions` | Rules that combine mechanisms (`rule`, `mechanisms_involved`, `weight_added`) |
| `score_breakdown` | `base`, `mechanisms_total`, `modifiers_total`, `interactions_total`, `final_score` |
| `risk_score`, `risk_category` | Flat copies of `classification.score` / `.category` (used by the analysis) |
| `reasoning` | Present only in the 255 records of wave 1: an older flat copy of the justification |

Mechanism names M1-M8 are in [`docs/PROMPT_AND_MODEL.md`](PROMPT_AND_MODEL.md). The schema is enforced by `src/tiktok_audit/classification/schema.py`
and every record validates against it (`tests/test_schema.py`).

## How the data were produced

Capture: a headless browser logged into each account scrolled the feed with a fixed dwell rule (see [`COLLECTION.md`](COLLECTION.md)); videos longer than 180 s were discarded;
each video was downloaded, transcribed and deleted; the classifier scored description + hashtags + the first 1,500 characters of the transcript. The 49 calibration
videos come from the first-wave accounts and were labelled by two annotators who saw the description, hashtags and audio (no classifier output).

## What was removed or changed before release

* `username` replaced by a salted-hash pseudonym; the salt and the mapping are not published.
* `url` removed (it embeds the creator handle); `video_id` identifies the video.
* `@handle` mentions in any text field replaced by `@creator_<hash>`; bare occurrences of distinctive handles (6+ characters containing `_`, `.` or a digit) replaced too.
  Handles that are ordinary words (for example a brand name) are **not** replaced in free text, and names spoken in a transcript remain.
* The annotators' free-text reasons and the adjudicator's notes are not published (labels only).
* No scores, categories, positions or sessions were altered. The analysis never reads `username` or `url`, so results are byte-identical before and after (`results/protocolo_sesiones.csv`).

## Known issues and caveats

1. **Positions without a saved video: 43 of 1,081 (4.0 %).** Causes: videos longer than 180 s (by design), failed downloads, and a **unit error in the duration filter in the early runs**:
   the feed reports durations in milliseconds and the code multiplied them by 1,000, so the filter discarded videos before download. It was found and fixed during wave 2.
   Lost positions by wave: 20 (wave 1), 9 (wave 2, after recovering 9 videos for `fitness_02`), 0 (wave 3), 14 (controls). Wave-1 videos lost this way left no trace and could not be recovered.
   Positions are still counted, so SFH by feed position is not shifted by them, but the lost videos are not in the data.
2. **Insufficient data (122 videos, 11.8 %).** The classifier had too little text to infer the purpose of the video; these videos have no score and are excluded from trajectories.
3. **Missing transcripts (252 videos, 24.3 %)**: those videos are scored from description and hashtags only (the paper reports the sensitivity of the main contrast to this).
4. **Repeated videos.** 55 videos appear in the master of more than one account (the same video was recommended to several accounts). Within an account no video repeats.
5. **Ground truth.** The 28 agreed labels come from the annotators. For the 21 disagreements the adjudicator (the study author, who also designed the prompt) decided; **one adjudicated label was corrected
   afterwards** (`video_id` 7678508531774950676, `corrected: true` in `adjudication.json`). The corrected label is the one in `ground_truth_final.json` and the one behind kappa = 0.671.
6. **No held-out set.** The prompt was iterated (v1 to v5) on the same 49 videos, so kappa = 0.671 is agreement inside the calibration sample.
7. **Forced Spanish.** Whisper was told the audio is Spanish; transcripts of videos in other languages are unreliable.
8. **Frozen fingerprints.** `results/frozen_manifest_pre_pseudonymization.json` holds the SHA-256 of the 12 master files **as analysed** (before pseudonymization);
   `results/frozen_manifest.json` holds the SHA-256 of the files released here. The two prompt-file hashes are identical in both.
9. **Older layout.** The 9 raw session files of wave 1 use a `niche` field where later files use `niche_match`.
10. **Texts are third-party content** (see `data/LICENSE.md`) and may contain identifying details that the pseudonymization does not remove.
    If you are a creator and want a post removed, open an issue with its `video_id`.
