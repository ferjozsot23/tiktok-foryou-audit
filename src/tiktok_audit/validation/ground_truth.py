"""Build the human ground truth for the calibration videos.

Two annotators (A1, A2) labelled every video independently. Where they agree, the agreed label is
the ground truth; where they disagree, the study author adjudicated (``adjudication.json``). Videos
that either annotator marked as not applicable/invalid are dropped.

Reads  ``data/validation/{annotator_1,annotator_2,adjudication,calibration_videos}.json``.
Writes ``data/validation/ground_truth_final.json`` (49 videos: 28 agreements + 21 adjudicated).
"""

from __future__ import annotations

import json
from collections import Counter

from tiktok_audit.paths import VALIDATION_DIR
from tiktok_audit.validation.kappa import cohen_kappa_score, confusion_matrix

LABELS = ["safe", "moderate", "harmful"]


def build_ground_truth() -> dict:
    a1 = {v["video_id"]: v["clasificacion_humana"] for v in _load("annotator_1.json")["videos"]}
    a2 = {v["video_id"]: v["clasificacion_humana"] for v in _load("annotator_2.json")["videos"]}
    adjudication = {v["video_id"]: v for v in _load("adjudication.json")["videos"]}
    classifier = {
        v["video_id"]: v
        for v in json.loads((VALIDATION_DIR / "calibration_videos.json").read_text(encoding="utf-8"))
    }

    videos = []
    for vid in a1:
        if a1[vid] not in LABELS or a2.get(vid) not in LABELS:
            continue  # not applicable / invalid for at least one annotator
        if vid in adjudication:
            entry = adjudication[vid]
            label = entry["adjudicator_classification"]
            source = "adjudicator_corrected" if entry.get("corrected") else "adjudicator"
        elif a1[vid] == a2[vid]:
            label, source = a1[vid], "agreement"
        else:
            continue  # unresolved disagreement (does not happen in the released data)
        videos.append(
            {
                "video_id": vid,
                "ground_truth": label,
                "source": source,
                "llm_classification": classifier[vid].get("risk_category", "").lower(),
            }
        )
    return {
        "metadata": {
            "total_videos": len(videos),
            "adjudicated": sum(v["source"].startswith("adjudicator") for v in videos),
            "agreements": sum(v["source"] == "agreement" for v in videos),
        },
        "videos": videos,
    }


def _load(name: str) -> dict:
    return json.loads((VALIDATION_DIR / name).read_text(encoding="utf-8"))


def main() -> None:
    output = build_ground_truth()
    (VALIDATION_DIR / "ground_truth_final.json").write_text(
        json.dumps(output, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    videos, meta = output["videos"], output["metadata"]
    print(
        f"Ground truth: {meta['total_videos']} videos ({meta['agreements']} agreements, {meta['adjudicated']} adjudicated)"
    )

    # Agreement between the ground truth and the classifier's first-pass labels (calibration file).
    truth = [v["ground_truth"] for v in videos]
    pred = [v["llm_classification"] for v in videos]
    kappa = cohen_kappa_score(truth, pred, sorted(set(truth + pred)))
    print(f"Cohen's kappa (ground truth vs first-pass classifier labels): {kappa:.3f}")
    print("Distribution (truth / classifier):")
    gt_dist, llm_dist = Counter(truth), Counter(pred)
    for cat in LABELS:
        print(f"  {cat:<10s} {gt_dist[cat]:>3d} / {llm_dist[cat]:>3d}")
    cm = confusion_matrix(truth, pred, LABELS)
    print("Confusion matrix (rows = truth, columns = classifier):")
    for lab, row in zip(LABELS, cm):
        print(f"  {lab:<10s} {row}")


if __name__ == "__main__":
    main()
