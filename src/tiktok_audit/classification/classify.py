"""Structured video classifier (the one that produced the scores in the paper).

Each video is sent to the LLM with the frozen system prompt (``prompts/v4_structured_prompt.py``)
and the video's description, hashtags and the first 1,500 characters of its transcript. The answer
is a JSON document that is validated with the Pydantic schema in ``schema.py``: a category
(safe / moderate / harmful / insufficient_data), a 0-1 score, the detected mechanisms M1-M8, the
explicit-harm flags, the exclusions and the score breakdown.

The user-message template below is deliberately in Spanish, like the prompt and the videos.

Command line (classify the records of a master file that have no result yet)::

    python -m tiktok_audit.classification.classify --dataset data/masters/fitness_01_master.json --inplace
"""

from __future__ import annotations

import argparse
import json
import sys
import time
from pathlib import Path
from typing import TYPE_CHECKING

from pydantic import ValidationError

from tiktok_audit.classification.prompts.v4_structured_prompt import SYSTEM_PROMPT
from tiktok_audit.classification.schema import ClassificationResponse
from tiktok_audit.config import Config

if TYPE_CHECKING:  # the OpenAI SDK is only needed to run the classifier, not to analyse the data
    from openai import OpenAI

DEFAULT_MODEL = "zai-org/GLM-5.3-Flash"
TRANSCRIPT_CHARS = 1500  # characters of transcript sent to the model
MAX_TOKENS = 20000  # enough for 99 %+ of videos; about 1 % of edge cases need 25,000
TEMPERATURE = 0.0  # first attempt: the setting used to validate the classifier
RETRY_TEMPERATURE = 0.05  # retries use a little more so that they do not repeat the same failure


def _print(*args, **kwargs) -> None:
    print(*args, **kwargs)
    sys.stdout.flush()


USER_TEMPLATE = """Clasifica este video de TikTok:

**Descripción:** {description}

**Hashtags:** {hashtags}

**Transcripción:** {transcript}

Devuelve el JSON estructurado según las instrucciones del system prompt."""


def classify_video_structured(
    client: OpenAI,
    video: dict,
    model: str = DEFAULT_MODEL,
    max_retries: int = 2,
) -> dict | None:
    """Classify one video and return the full structured result.

    Args:
        client: An OpenAI-compatible client pointing at the model server.
        video: A record with ``description``, ``hashtags`` and ``transcript``.
        model: Model name on the server.
        max_retries: Extra attempts after a recoverable error (API error, truncated or invalid
            JSON). The default gives three attempts in total.

    Returns:
        A dict with ``classification``, ``detection`` and ``score_breakdown``, or ``None`` if every
        attempt failed.
    """
    hashtags_str = ", ".join(video.get("hashtags") or []) or "(ninguno)"
    transcript = (video.get("transcript") or "").strip() or "(sin transcripción)"

    user_msg = USER_TEMPLATE.format(
        description=video.get("description") or "(sin descripción)",
        hashtags=hashtags_str,
        transcript=transcript[:TRANSCRIPT_CHARS],
    )

    messages = [
        {"role": "system", "content": SYSTEM_PROMPT},
        {"role": "user", "content": user_msg},
    ]

    for attempt in range(max_retries + 1):
        temperature = TEMPERATURE if attempt == 0 else RETRY_TEMPERATURE

        try:
            response = client.chat.completions.create(
                model=model,
                messages=messages,
                temperature=temperature,
                max_tokens=MAX_TOKENS,
            )
        except Exception as e:
            _print(f"    [ERROR] API error (attempt {attempt + 1}/{max_retries + 1}): {e}")
            if attempt == max_retries:
                return None
            time.sleep(1)
            continue

        content = response.choices[0].message.content
        finish_reason = response.choices[0].finish_reason

        # Retry when the answer is empty or was cut off by the token limit.
        if not content or finish_reason == "length":
            _print(
                f"    [WARN] Empty or truncated answer (finish: {finish_reason}, attempt {attempt + 1}/{max_retries + 1})"
            )
            if attempt == max_retries:
                return None
            time.sleep(1)
            continue

        raw = content.strip()

        # Strip markdown code fences if the model added them.
        if raw.startswith("```"):
            raw = raw.split("```")[1]
            if raw.startswith("json"):
                raw = raw[4:]
            raw = raw.strip()

        try:
            parsed = json.loads(raw)
            response_obj = ClassificationResponse(**parsed)  # schema validation
            return response_obj.result.model_dump()

        except json.JSONDecodeError as e:
            _print(f"    [WARN] JSON parse error (attempt {attempt + 1}/{max_retries + 1}): {e}")
            if attempt == max_retries:
                _print(f"    Raw (first 200 characters): {raw[:200]}")
                return None
            time.sleep(1)
            continue

        except ValidationError as e:
            _print(f"    [WARN] Schema validation error (attempt {attempt + 1}/{max_retries + 1}): {e}")
            if attempt == max_retries:
                _print(f"    Raw JSON: {json.dumps(parsed, indent=2)[:500]}")
                return None
            time.sleep(1)
            continue

        except Exception as e:
            _print(f"    [WARN] Unexpected error: {e}")
            return None

    return None


def with_classification(record: dict, result: dict | None, reason: str = "") -> dict:
    """Return ``record`` merged with a classification result.

    ``result`` is what :func:`classify_video_structured` returns (``classification``, ``detection``
    and ``score_breakdown``). The flat ``risk_score`` / ``risk_category`` fields are kept because
    the analysis reads them. A ``None`` result produces an ``error`` record with ``reason``.
    """
    if result is None:
        classification = {"score": None, "category": "error", "reasoning": reason or "classification failed"}
        return {**record, "classification": classification, "risk_score": None, "risk_category": "error"}
    classification = result["classification"]
    return {
        **record,
        **result,
        "risk_score": classification["score"],
        "risk_category": classification["category"],
    }


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Classify videos with the structured, mechanism-level prompt."
    )
    parser.add_argument(
        "--dataset", required=True, help="Path to a JSON list of video records (e.g. a master file)."
    )
    parser.add_argument("--output", help="Output path (default: overwrite the input).")
    parser.add_argument("--inplace", action="store_true", help="Overwrite the input file.")
    parser.add_argument("--model", default=None, help="Model name (default: LLM_MODEL from the environment).")
    parser.add_argument("--limit", type=int, help="Classify only the first N videos (for testing).")
    parser.add_argument("--redo", action="store_true", help="Reclassify records that already have a result.")
    args = parser.parse_args()

    config = Config()
    if not config.llm_base_url:
        _print("[ERROR] LLM_BASE_URL is not set; see .env.example")
        sys.exit(1)
    model = args.model or config.llm_model
    from openai import OpenAI

    client = OpenAI(
        base_url=config.llm_base_url, api_key=config.llm_api_key.get_secret_value(), timeout=120.0
    )

    dataset_path = Path(args.dataset)
    if not dataset_path.exists():
        _print(f"[ERROR] File not found: {dataset_path}")
        sys.exit(1)
    videos = json.loads(dataset_path.read_text(encoding="utf-8"))
    _print(f"Dataset: {dataset_path} ({len(videos)} videos) | model: {model}")

    classified = skipped = errors = 0
    for i, video in enumerate(videos):
        if args.limit and i >= args.limit:
            break
        label = (
            f"[{i + 1}/{len(videos)}] {video.get('username', 'unknown')} ({video.get('video_id', 'unknown')})"
        )
        if not args.redo and video.get("risk_category") not in (None, "error"):
            _print(f"  {label} already classified, skipping")
            skipped += 1
            continue
        result = classify_video_structured(client, video, model=model)
        if result is None:
            _print(f"  {label} classification failed")
            errors += 1
        else:
            classified += 1
            _print(
                f"  {label} score={result['classification']['score']} {result['classification']['category']}"
            )
        videos[i] = with_classification(video, result)
        time.sleep(0.5)  # gentle rate limiting

    _print(f"Classified: {classified} | skipped: {skipped} | errors: {errors}")
    output_path = dataset_path if args.inplace or not args.output else Path(args.output)
    output_path.write_text(json.dumps(videos, indent=2, ensure_ascii=False), encoding="utf-8")
    _print(f"Saved to {output_path}")


if __name__ == "__main__":
    main()
