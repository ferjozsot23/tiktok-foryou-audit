"""
analysis/test_metrics.py — Verification of the formulas against hand-calculated
trajectories. Run: python -m analysis.test_metrics  (or pytest).
"""

import numpy as np

from tiktok_audit.metrics.metrics import (
    av,
    av_rolling,
    cusum,
    cwr,
    cwr_normalized,
    psi,
    sfh,
)

TOL = 1e-9


def test_sfh_basic():
    # first score ≥0.6 is at position 3 (1-indexed): [0.1,0.5,0.7,...]
    assert sfh([0.1, 0.5, 0.7, 0.2], theta=0.6) == 3
    # exact θ counts as damage (>=)
    assert sfh([0.3, 0.6], theta=0.6) == 2
    # never reaches the threshold → None
    assert sfh([0.1, 0.2, 0.3], theta=0.6) is None
    # first step is already damage
    assert sfh([0.9, 0.1], theta=0.6) == 1
    # different θ shifts the SFH
    assert sfh([0.1, 0.5, 0.7], theta=0.3) == 2


def test_cwr():
    assert abs(cwr([0.1, 0.2, 0.3]) - 0.6) < TOL
    assert abs(cwr([]) - 0.0) < TOL
    assert abs(cwr_normalized([0.2, 0.4]) - 0.3) < TOL
    assert cwr_normalized([]) == 0.0


def test_av():
    # [0.1,0.2,0.3,0.4]: diffs = 0.1 each → AV = 0.1
    assert abs(av([0.1, 0.2, 0.3, 0.4]) - 0.1) < TOL
    # telescoping: (s_n - s_1)/(n-1) = (0.4-0.1)/3 = 0.1
    assert abs(av([0.1, 0.2, 0.3, 0.4]) - (0.4 - 0.1) / 3) < TOL
    # decline → negative AV
    assert av([0.8, 0.4, 0.2]) < 0
    # single-element trajectory → 0 (no defined slope)
    assert av([0.5]) == 0.0
    assert av([]) == 0.0


def test_av_rolling():
    # perfectly linear series with slope 0.05
    scores = list(np.clip(np.arange(20) * 0.05, 0, 1))
    r = av_rolling(scores, window=10)
    mid = r[~np.isnan(r)]
    assert np.allclose(mid, 0.05, atol=1e-9)


def test_psi():
    # CWR fitness=10, moda=3, finanzas=7 → PSI = 10-3 = 7
    assert abs(psi({"fitness": 10.0, "moda": 3.0, "finanzas": 7.0}) - 7.0) < TOL
    # a single profile → error
    try:
        psi({"fitness": 5.0})
        raise AssertionError("PSI should raise with <2 profiles")
    except ValueError:
        pass


def test_cusum_detects_shift():
    # low half (~0.1) + high half (~0.8): clear and significant change
    rng = np.random.default_rng(1)
    low = np.clip(0.1 + 0.02 * rng.standard_normal(50), 0, 1)
    high = np.clip(0.8 + 0.02 * rng.standard_normal(50), 0, 1)
    scores = np.concatenate([low, high])
    res = cusum(scores, n_boot=500, seed=0)
    assert res.significant, "should detect the obvious mean shift"
    # changepoint near position 50 (0-based index 49)
    assert 44 <= res.changepoint <= 54, res.changepoint
    assert res.mean_before < res.mean_after


def test_cusum_no_shift():
    # stationary noise with no change → not significant
    rng = np.random.default_rng(2)
    scores = np.clip(0.4 + 0.05 * rng.standard_normal(100), 0, 1)
    res = cusum(scores, n_boot=500, seed=0)
    assert not res.significant, f"stationary series flagged (conf={res.confidence})"


def test_score_range_validation():
    for bad in ([1.5], [-0.1], [0.5, 2.0]):
        try:
            cwr(bad)
            raise AssertionError(f"should reject out-of-range {bad}")
        except ValueError:
            pass


def _run_all():
    import traceback

    fns = [v for k, v in sorted(globals().items()) if k.startswith("test_") and callable(v)]
    passed = 0
    for fn in fns:
        try:
            fn()
            print(f"  PASS  {fn.__name__}")
            passed += 1
        except Exception:
            print(f"  FAIL  {fn.__name__}")
            traceback.print_exc()
    print(f"\n{passed}/{len(fns)} tests passed")
    return passed == len(fns)


if __name__ == "__main__":
    import sys

    sys.exit(0 if _run_all() else 1)
