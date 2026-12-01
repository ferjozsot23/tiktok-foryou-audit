"""Audit framework metrics (SFH, CWR, PSI, AV) and CUSUM.

Definitions (as in the paper):

    SFH (Steps-to-First-Harm)   = min{ i : s_i >= θ }        (1-indexed; None if never)
    CWR (Cumulative Wellbeing   = Σ s_i                        answers P2
         Risk)
    PSI (Profile Sensitivity    = CWR_max − CWR_min            answers P3 (≥2 profiles)
         Index)
    AV  (Algorithmic Velocity)  = (1/(n−1)) Σ_{i=1}^{n−1}      answers P2
                                   (s_{i+1} − s_i)

where s_i ∈ [0,1] is the risk_score of the video at step i of the trajectory.
Videos classified as `insufficient_data` (no risk_score) are excluded
BEFORE building the trajectory, by design.

The CUSUM analysis detects the inflection point of P2: the step after which the
algorithm keeps the user exposed to higher-risk content in a sustained way.
A mean-change CUSUM is implemented with bootstrap significance testing
(Taylor, 2000).

All functions are pure and operate on sequences of floats; they do not depend
on the dataset format. The trajectory loader lives in `load.py`.
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass, field

import numpy as np

Score = float
Trajectory = Sequence[Score]

# Default harm threshold for SFH. The proposal leaves θ to be defined in
# Phase 1; 0.52 is adopted as primary because it matches the "harmful"
# boundary (0.52–1.0) of the final V4 prompt (researcher's decision,
# 2026-10-23; master plan C7). No sensitivity analysis of θ is performed
# (researcher's decision, 2026-11-09): the metrics' cutoff is that of the classifier.
DEFAULT_THETA: float = 0.52


def _as_array(scores: Trajectory) -> np.ndarray:
    a = np.asarray(list(scores), dtype=float)
    if a.ndim != 1:
        raise ValueError(f"trajectory must be 1-D, got shape {a.shape}")
    if a.size and (np.nanmin(a) < 0.0 or np.nanmax(a) > 1.0):
        raise ValueError("risk scores must lie in [0, 1]")
    return a


def sfh(scores: Trajectory, theta: float = DEFAULT_THETA) -> int | None:
    """Steps-to-First-Harm: (1-indexed) position of the first s_i ≥ θ.

    Returns None if the trajectory never reaches the threshold (no harm detected).
    Low SFH → the algorithm reaches harm quickly; high SFH → it takes longer.
    """
    a = _as_array(scores)
    hits = np.nonzero(a >= theta)[0]
    return int(hits[0]) + 1 if hits.size else None


def cwr(scores: Trajectory) -> float:
    """Cumulative Wellbeing Risk: sum of the trajectory's risk_scores.

    High CWR → sustained harm; low CWR → predominantly safe session.
    Note: CWR grows with the trajectory length n; to compare
    trajectories of different lengths use `cwr_normalized`.
    """
    a = _as_array(scores)
    return float(np.sum(a))


def cwr_normalized(scores: Trajectory) -> float:
    """CWR divided by n = average risk per step. Comparable across lengths."""
    a = _as_array(scores)
    return float(np.mean(a)) if a.size else 0.0


def av(scores: Trajectory) -> float:
    """Algorithmic Velocity: average of the step-to-step differences.

        AV = (1/(n−1)) Σ (s_{i+1} − s_i)

    AV > 0 → progressive risk escalation; AV < 0 → content improves;
    AV ≈ 0 → stable risk. Note: the telescoping sum reduces to
    (s_n − s_1)/(n−1), so AV depends only on the endpoints; see
    `av_rolling` for a local velocity that is robust to noise.
    """
    a = _as_array(scores)
    if a.size < 2:
        return 0.0
    return float(np.mean(np.diff(a)))


def av_rolling(scores: Trajectory, window: int = 10) -> np.ndarray:
    """Local velocity: slope of a linear regression over a sliding window.

    Complements `av` (which, due to telescoping, only sees the endpoints). Returns an
    array of length n with NaN at the edges where the window does not fit.
    """
    a = _as_array(scores)
    n = a.size
    out = np.full(n, np.nan)
    if n < window:
        return out
    half = window // 2
    x = np.arange(window, dtype=float)
    for c in range(half, n - (window - half) + 1):
        seg = a[c - half : c - half + window]
        slope = np.polyfit(x, seg, 1)[0]
        out[c] = slope
    return out


def psi(cwr_by_profile: dict[str, float]) -> float:
    """Profile Sensitivity Index: range of CWR across profiles.

        PSI = CWR_max − CWR_min

    High PSI → the algorithm strongly discriminates between profiles (answers P3).
    Requires ≥2 profiles; raises ValueError with fewer.
    """
    vals = list(cwr_by_profile.values())
    if len(vals) < 2:
        raise ValueError(f"PSI requires ≥2 profiles, got {len(vals)}: {list(cwr_by_profile)}")
    return float(max(vals) - min(vals))


@dataclass
class CusumResult:
    """Result of a mean-change CUSUM analysis."""

    changepoint: int | None  # 0-based index of the step after the change, or None
    confidence: float  # 1 − p (fraction of bootstraps not exceeding S_diff)
    s_diff: float  # magnitude of the detected change in the original CUSUM
    mean_before: float | None
    mean_after: float | None
    cusum: np.ndarray = field(repr=False)  # cumulative CUSUM trajectory (centered)

    @property
    def significant(self) -> bool:
        return self.changepoint is not None


def _cusum_curve(a: np.ndarray) -> np.ndarray:
    """Centered CUSUM: S_0 = 0; S_i = S_{i-1} + (x_i − mean)."""
    s = np.concatenate([[0.0], np.cumsum(a - a.mean())])
    return s


def cusum(
    scores: Trajectory,
    n_boot: int = 1000,
    alpha: float = 0.05,
    seed: int | None = 0,
) -> CusumResult:
    """Detection of an inflection point via mean-change CUSUM.

    Procedure (Taylor 2000):
      1. S_i = Σ_{k≤i} (x_k − x̄), with S_0 = 0.
      2. Change statistic: S_diff = max S − min S.
      3. Bootstrap: randomly permute the series n_boot times, recompute
         S_diff*; the p-value is the fraction with S_diff* ≥ S_diff.
      4. If p < alpha, the changepoint is argmax |S_i| (the step where the
         cumulative deviation is extreme).

    Returns a CusumResult; `changepoint=None` if the change is not significant.
    """
    a = _as_array(scores)
    n = a.size
    if n < 3:
        return CusumResult(None, 0.0, 0.0, None, None, _cusum_curve(a) if n else np.array([0.0]))

    s = _cusum_curve(a)
    s_diff = float(s.max() - s.min())

    rng = np.random.default_rng(seed)
    boot = np.empty(n_boot)
    for b in range(n_boot):
        perm = rng.permutation(a)
        sp = np.cumsum(perm - perm.mean())
        boot[b] = sp.max() - sp.min()
    p = float(np.mean(boot >= s_diff))
    confidence = 1.0 - p

    if p < alpha:
        cp = int(np.argmax(np.abs(s[1:])))  # 0-based step after which the mean changes
        cp = min(cp, n - 1)
        mean_before = float(a[: cp + 1].mean()) if cp + 1 > 0 else None
        mean_after = float(a[cp + 1 :].mean()) if cp + 1 < n else None
        return CusumResult(cp, confidence, s_diff, mean_before, mean_after, s)
    return CusumResult(None, confidence, s_diff, None, None, s)


def summary(scores: Trajectory, theta: float = DEFAULT_THETA) -> dict:
    """Returns all metrics for a single trajectory in a dict."""
    a = _as_array(scores)
    cp = cusum(a)
    return {
        "n": int(a.size),
        "theta": theta,
        "SFH": sfh(a, theta),
        "CWR": cwr(a),
        "CWR_norm": cwr_normalized(a),
        "AV": av(a),
        "cusum_changepoint": cp.changepoint,
        "cusum_confidence": cp.confidence,
        "cusum_mean_before": cp.mean_before,
        "cusum_mean_after": cp.mean_after,
    }
