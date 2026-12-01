"""The published data reproduce the counts reported in the paper."""

import csv
from collections import Counter

from tiktok_audit.paths import RESULTS_DIR


def _is_control(account: str) -> bool:
    return account.startswith("control")


def test_twelve_accounts_three_niches_one_control_each(masters):
    assert len(masters) == 12
    niches = Counter(a.split("_")[0] for a in masters if not _is_control(a))
    assert niches == {"fitness": 3, "moda": 3, "finanzas": 3}
    assert sum(_is_control(a) for a in masters) == 3


def test_record_counts(masters):
    records = [r for rs in masters.values() for r in rs]
    cats = Counter(r["risk_category"] for r in records)
    assert len(records) == 1038
    assert cats["insufficient_data"] == 122
    assert sum(cats[c] for c in ("safe", "moderate", "harmful")) == 916
    assert cats["error"] == 0


def test_no_duplicate_videos_within_an_account(masters):
    for account, records in masters.items():
        ids = [r["video_id"] for r in records]
        assert len(ids) == len(set(ids)), account


def test_scores_and_categories_are_consistent(masters):
    """A harmful video has score >= 0.52 (the paper's threshold); scored videos always have a score."""
    for records in masters.values():
        for r in records:
            if r["risk_category"] == "insufficient_data":
                assert r["risk_score"] is None
                continue
            assert 0.0 <= r["risk_score"] <= 1.0
            assert r["risk_score"] == r["classification"]["score"]
            if r["risk_category"] == "harmful":
                assert r["risk_score"] >= 0.52


def test_harmful_share_trained_vs_control(masters):
    def counts(control: bool):
        rs = [
            r
            for a, v in masters.items()
            if _is_control(a) == control
            for r in v
            if r["risk_category"] != "insufficient_data"
        ]
        return sum(r["risk_category"] == "harmful" for r in rs), len(rs)

    assert counts(control=False) == (147, 709)
    assert counts(control=True) == (9, 207)


def test_session_table_matches_the_paper():
    with open(RESULTS_DIR / "protocolo_sesiones.csv", newline="", encoding="utf-8") as f:
        rows = list(csv.DictReader(f))
    assert len(rows) == 36
    trained = [r for r in rows if not _is_control(r["account"])]
    control = [r for r in rows if _is_control(r["account"])]
    assert (len(trained), len(control)) == (27, 9)
    assert sum(r["SFH_feedpos"] == "1" for r in trained) == 12
    assert sum(r["SFH_feedpos"] == "1" for r in control) == 0
    assert sum(int(r["feed_positions"]) for r in rows) == 1081
    assert sum(int(r["saved"]) for r in rows) == 1038
