#!/usr/bin/env python3
"""Re-classify the 49 calibration videos with the production classifier.

Uses ``classify_video_structured`` (the same code path that scored the 1,038 videos), not the
free-text V4 prompt that was used for the first kappa estimate (kappa = 0.660). The structured
path adds output instructions and Pydantic validation; decoding is temperature 0.0 on the first
attempt (0.05 on retries) and ``max_tokens=20000``. Writes ``classifications_v4_structured.json``
in ``data/validation/``; ``kappa.py`` compares it with the human ground truth (kappa = 0.671).
Needs ``LLM_BASE_URL`` (see ``.env.example``).
"""

import json

from tiktok_audit.classification.classify import classify_video_structured
from tiktok_audit.config import Config
from tiktok_audit.paths import VALIDATION_DIR


def main() -> None:
    from openai import OpenAI

    config = Config()
    client = OpenAI(base_url=config.llm_base_url, api_key=config.llm_api_key.get_secret_value())
    script_dir = VALIDATION_DIR

    gt_data = json.loads((script_dir / "ground_truth_final.json").read_text())
    videos_gt = gt_data["videos"]

    llm_old = json.loads((script_dir / "calibration_videos.json").read_text())
    llm_map = {v["video_id"]: v for v in llm_old}

    print("=" * 80)
    print("CLASSIFYING WITH classify_video_structured (real production pathway)")
    print("=" * 80)
    print(f"Total videos: {len(videos_gt)}")
    print()

    results = []
    errors = []

    for i, video in enumerate(videos_gt, 1):
        vid = video["video_id"]
        video_data = llm_map.get(vid)
        if not video_data:
            print(f"Warning: video {vid} not found in dataset")
            continue

        print(f"[{i}/{len(videos_gt)}] {vid}...", end=" ", flush=True)

        result = classify_video_structured(client, video_data, model="zai-org/GLM-5.3-Flash")

        if result is None:
            print("x failed")
            errors.append({"video_id": vid, "error": "classify_video_structured returned None"})
            continue

        category = result["classification"]["category"]
        score = result["classification"]["score"]
        print(f"ok {category} ({score})")

        results.append(
            {
                "video_id": vid,
                "ground_truth": video["ground_truth"],
                "llm_v4_structured_category": category,
                "llm_v4_structured_score": score,
            }
        )

    print()
    output = {
        "metadata": {
            "model": "zai-org/GLM-5.3-Flash",
            "prompt_version": "v4_structured (classify_video_structured, real production pathway)",
            "total_videos": len(results),
            "errors": len(errors),
        },
        "results": results,
    }
    (script_dir / "classifications_v4_structured.json").write_text(
        json.dumps(output, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    print("Saved to: classifications_v4_structured.json")
    print(f"  Classified: {len(results)}/{len(videos_gt)} | Errors: {len(errors)}")
    if errors:
        for e in errors:
            print(f"  - {e['video_id']}: {e['error']}")


if __name__ == "__main__":
    main()
