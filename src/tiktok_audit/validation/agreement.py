"""Inter-annotator agreement and agreement of each annotator with the classifier.

Reads ``data/validation/{annotator_1,annotator_2,calibration_videos}.json`` and writes
``agreement_report.txt`` next to them. Videos that either annotator marked as not applicable or
invalid are excluded. Cohen's kappa uses the three labels safe / moderate / harmful.
"""

from __future__ import annotations

import json

from tiktok_audit.paths import VALIDATION_DIR
from tiktok_audit.validation.kappa import cohen_kappa_score, confusion_matrix

LABELS = ["safe", "moderate", "harmful"]


def _labels(name: str) -> dict[str, str]:
    data = json.loads((VALIDATION_DIR / name).read_text(encoding="utf-8"))
    return {v["video_id"]: v["clasificacion_humana"] for v in data["videos"]}


def agreement_report() -> str:
    a1, a2 = _labels("annotator_1.json"), _labels("annotator_2.json")
    calib = json.loads((VALIDATION_DIR / "calibration_videos.json").read_text(encoding="utf-8"))
    clf = {v["video_id"]: v["risk_category"].lower() for v in calib if v.get("risk_category")}

    valid1 = {k: v for k, v in a1.items() if v in LABELS}
    valid2 = {k: v for k, v in a2.items() if v in LABELS}
    lines: list[str] = []
    pairs = {
        "A1 vs A2": (valid1, valid2),
        "A1 vs classifier": (valid1, clf),
        "A2 vs classifier": (valid2, clf),
    }
    for title, (left, right) in pairs.items():
        ids = sorted(set(left) & set(right))
        x, y = [left[i] for i in ids], [right[i] for i in ids]
        po = sum(a == b for a, b in zip(x, y)) / len(ids)
        kappa = cohen_kappa_score(x, y, LABELS)
        lines.append(f"{title}: n={len(ids)}  observed agreement={po:.3f}  Cohen's kappa={kappa:.3f}")
        cm = confusion_matrix(x, y, LABELS)
        lines.append(
            "  rows = first, columns = second:  "
            + " | ".join(f"{lab}: {row}" for lab, row in zip(LABELS, cm))
        )
    return "\n".join(lines) + "\n"


def main() -> None:
    report = agreement_report()
    print(report)
    (VALIDATION_DIR / "agreement_report.txt").write_text(report, encoding="utf-8")


if __name__ == "__main__":
    main()
