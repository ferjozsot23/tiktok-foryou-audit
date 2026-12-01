"""Agreement between the classifier and the human ground truth (calibration set, 49 videos)."""

import json

import pytest

from tiktok_audit.paths import VALIDATION_DIR
from tiktok_audit.validation.agreement import agreement_report
from tiktok_audit.validation.ground_truth import build_ground_truth
from tiktok_audit.validation.kappa import cohen_kappa_score

LABELS = ["safe", "moderate", "harmful"]


def _read(name):
    return json.loads((VALIDATION_DIR / name).read_text(encoding="utf-8"))


def test_ground_truth_is_reproducible_from_the_annotations():
    assert build_ground_truth() == _read("ground_truth_final.json")


def test_classifier_vs_ground_truth_kappa_is_0_671():
    truth = {v["video_id"]: v["ground_truth"] for v in _read("ground_truth_final.json")["videos"]}
    pred = {
        v["video_id"]: v["llm_v4_structured_category"]
        for v in _read("classifications_v4_structured.json")["results"]
    }
    ids = sorted(i for i in truth if i in pred and pred[i] != "insufficient_data")
    kappa = cohen_kappa_score([truth[i] for i in ids], [pred[i] for i in ids], LABELS)
    assert len(truth) == 49
    assert kappa == pytest.approx(0.671, abs=5e-4)


def test_inter_annotator_kappa_is_0_334():
    first_line = agreement_report().splitlines()[0]
    assert first_line.startswith("A1 vs A2: n=49")
    assert "Cohen's kappa=0.334" in first_line
