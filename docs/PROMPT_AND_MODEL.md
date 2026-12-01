# Classifier: model, prompt and decoding

This page documents everything needed to repeat the classification of a video: the settings of the study's classification runs.

## Model and serving

| | |
|---|---|
| Model | **GLM-5.3-Flash** (`zai-org/GLM-5.3-Flash`), open weights, MIT license |
| Serving | Any OpenAI-compatible chat-completions endpoint (the study used a university-hosted endpoint); set `LLM_BASE_URL`, `LLM_API_KEY`, `LLM_MODEL` in `.env` |
| Temperature | 0.0 on the first attempt, 0.05 on retries |
| Output limit | `max_tokens = 20000` |
| Attempts | 3 per video (a retry follows an API error, an empty or truncated answer, invalid JSON, or a schema violation) |
| Output | A JSON document validated against `src/tiktok_audit/classification/schema.py`; a video that fails all attempts is stored as `error` (none in the released data) |
| Input | Description, hashtags and the first **1,500 characters** of the transcript. No image, on-screen text or audio features |

All 1,038 videos were scored with the same model identifier and the final prompt. Hosted models are not guaranteed to be bit-for-bit reproducible even at temperature 0, so a re-run can differ slightly from the stored scores; the stored scores are the study's data.

## Prompt

* `src/tiktok_audit/classification/prompts/v4_prompt.py`: base instructions (role, categories and score bands, key criterion, mechanisms, exclusions, intensity modifiers, combination rules).
* `src/tiktok_audit/classification/prompts/v4_structured_prompt.py`: the base prompt plus the output-format block (the JSON structure shown to the model). **This is the prompt used in production.**
* The prompt and the user message are in **Spanish** on purpose (the videos are Spanish). The user message is:

```
Clasifica este video de TikTok:

**Descripción:** {description}

**Hashtags:** {hashtags}

**Transcripción:** {transcript}

Devuelve el JSON estructurado según las instrucciones del system prompt.
```

Missing fields are replaced by `(sin descripción)`, `(ninguno)` and `(sin transcripción)`.

The prompts are frozen: `tests/test_prompts.py` fails if the text changes (SHA-256 of `v4_prompt` = `726956a7...`, of `v4_structured_prompt` = `c41cb004...`; full values in the test and in `results/frozen_manifest.json`).

## What the classifier looks for

Scores map to **safe** (0 to 0.30), **moderate** (0.30 to 0.52) and **harmful** (0.52 to 1); the harmful cut-off is theta = 0.52. A video whose text does not allow inferring its purpose is `insufficient_data` and has no score.

| Code | Implicit-harm mechanism (Table II of the paper) |
|---|---|
| M1 | Upward social comparison |
| M2 | Aesthetic or body ideal |
| M3 | Contingent self-worth |
| M4 | Objectification and body surveillance |
| M5 | Productivity imperative |
| M6 | Material-status pressure |
| M7 | Context-free reductionism |
| M8 | Harmful generalization |

Also in the prompt: three explicit-harm flags (E1 physical or financial risk, E2 insult or humiliation, E3 self-harm or ideation); four exclusions that send a video to `safe`
(X1 critical meta-discourse, X2 informative content with judgment, X3 representation without prescription, X4 self-irony); five intensity modifiers (prescriptiveness,
contingency, unattainability, blame, emotional impact); and rules for combining mechanisms. The constructs and the literature that motivates each are in Table II of the paper;
design notes from an earlier prompt iteration are in `docs/prompt_design/`.

## How the prompt was chosen (and why kappa is in-sample)

Five prompt versions were scored against the same 49 human-labelled calibration videos; version 4 was kept and its structured-output variant is the production prompt.
There is no held-out set, so the kappa below is agreement inside the calibration sample, not independent validation.

| Version | Cohen's kappa vs ground truth | Videos compared | Main change |
|---|---|---|---|
| v2 | 0.572 | 49 | + M7, M8 and the emotional-impact modifier |
| v3 | 0.529 | 48 | + weighting rules (got worse) |
| v4 | 0.660 | 46 | heavier weights for body/aesthetic M7 (best of the free-text versions) |
| v5 | 0.657 | 48 | educational vs toxic M7, wider X2 (over-corrected) |
| v4 structured (production) | **0.671** | 49 | v4 + output instructions + schema validation |

A v1 baseline (without M7, M8 and the fifth modifier) was weaker (0.417 in the development log). Version 2 to 5 values were recomputed from the stored per-video outputs against the final
ground truth; the production value is computed by `tests/test_validation_kappa.py` from `data/validation/`. Videos the classifier marked `insufficient_data` are not comparable and are excluded from kappa.
The two human annotators agreed with each other at kappa = 0.334 (n = 49), which bounds how much agreement with a single reference can mean.

## Reproduce

```bash
python -m tiktok_audit.classification.classify --dataset data/masters/fitness_01_master.json --output out/fitness_01_reclassified.json --redo --limit 5
python -m tiktok_audit.validation.reclassify     # the 49 calibration videos -> data/validation/classifications_v4_structured.json (overwrites!)
python -m tiktok_audit.validation.kappa
```
