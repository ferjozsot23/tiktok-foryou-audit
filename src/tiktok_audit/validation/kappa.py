#!/usr/bin/env python3
"""Cohen's kappa between the human ground truth and the production classifier.

Compares ``ground_truth_final.json`` with ``classifications_v4_structured.json`` (49 videos; the
videos the classifier marked ``insufficient_data`` are not comparable and are excluded). The
original free-text V4 prompt gave kappa = 0.660; the structured production path gives 0.671.
Writes ``kappa_report_v4_structured.txt`` next to the inputs.
"""

import io
import json
import sys
from collections import Counter
from datetime import datetime

from tiktok_audit.paths import VALIDATION_DIR


def cohen_kappa_score(y_true, y_pred, labels):
    n = len(y_true)
    po = sum(1 for t, p in zip(y_true, y_pred) if t == p) / n
    true_counts = Counter(y_true)
    pred_counts = Counter(y_pred)
    pe = sum((true_counts.get(l, 0) / n) * (pred_counts.get(l, 0) / n) for l in labels)
    return (po - pe) / (1 - pe) if pe != 1 else 1.0


def confusion_matrix(y_true, y_pred, labels):
    idx = {l: i for i, l in enumerate(labels)}
    cm = [[0] * len(labels) for _ in labels]
    for t, p in zip(y_true, y_pred):
        cm[idx[t]][idx[p]] += 1
    return cm


def main() -> None:
    script_dir = VALIDATION_DIR
    _lines = []

    def emit(*args, **kwargs):
        buf = io.StringIO()
        print(*args, **kwargs, file=buf)
        text = buf.getvalue()
        sys.stdout.write(text)
        _lines.append(text)

    gt_data = json.loads((script_dir / "ground_truth_final.json").read_text())
    v4s_data = json.loads((script_dir / "classifications_v4_structured.json").read_text())

    gt_map = {v["video_id"]: v["ground_truth"] for v in gt_data["videos"]}
    v4s_map = {v["video_id"]: v["llm_v4_structured_category"] for v in v4s_data["results"]}

    common_ids = set(gt_map.keys()) & set(v4s_map.keys())
    emit(f"Videos in common: {len(common_ids)}/{len(gt_map)}")
    emit()

    y_true, y_pred = [], []
    for vid in sorted(common_ids):
        gt_cat = gt_map[vid]
        pred_cat = v4s_map[vid]
        if pred_cat == "insufficient_data":
            continue  # not comparable, same as in calculate_kappa_v4.py
        y_true.append(gt_cat)
        y_pred.append(pred_cat)

    emit(f"Comparable (excluding insufficient_data): {len(y_true)}")
    labels = ["safe", "moderate", "harmful"]
    kappa = cohen_kappa_score(y_true, y_pred, labels)

    emit("=" * 80)
    emit(f"COHEN'S KAPPA — classify_video_structured vs GROUND TRUTH: {kappa:.3f}")
    emit("(reference: original free-text V4 = 0.660)")
    emit("=" * 80)
    emit()

    cm = confusion_matrix(y_true, y_pred, labels)
    emit("CONFUSION MATRIX (rows=ground truth, columns=prediction):")
    emit("-" * 80)
    emit(f"{'':>12} | {'Pred SAFE':>12} | {'Pred MOD':>12} | {'Pred HARM':>12}")
    emit("-" * 80)
    for i, label in enumerate(labels):
        emit(f"{'True ' + label.upper():>12} | {cm[i][0]:>12} | {cm[i][1]:>12} | {cm[i][2]:>12}")

    report_path = script_dir / "kappa_report_v4_structured.txt"
    header = (
        f"Generated: {datetime.now().isoformat(timespec='seconds')}\n"
        f"Script: tiktok_audit/validation/kappa.py\n"
        f"Input: classifications_v4_structured.json "
        f"(metadata: {v4s_data.get('metadata')})\n"
        f"{'=' * 80}\n\n"
    )
    report_path.write_text(header + "".join(_lines), encoding="utf-8")
    sys.stdout.write(f"\n[Saved to {report_path.name}]\n")


if __name__ == "__main__":
    main()
