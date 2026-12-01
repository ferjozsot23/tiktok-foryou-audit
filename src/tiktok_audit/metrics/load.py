"""Load trajectories from the master JSON files, by profile.

A master JSON is a list of video records with, among other fields: ``session``, ``step_global``,
``step_session``, ``video_id``, ``niche_match``, ``risk_score``, ``risk_category``, ``transcript``.

The analysis trajectory excludes ``insufficient_data`` videos (``risk_score`` is ``None``) by design:
these videos do not allow inferring purpose or impact and are reported separately as a finding
about the opacity of the content.
"""

from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path


@dataclass
class ProfileTrajectory:
    profile_id: str
    scores: list[float]  # risk_scores in step_global order, without insufficient_data
    steps_global: list[int]  # original step_global of each score (to align axes)
    sessions: list[int]  # session of each retained score
    niche: list[bool]  # niche indicator of each retained score
    n_total: int  # total records in the master (incl. insufficient_data)
    n_insufficient: int  # excluded due to missing data

    @property
    def n(self) -> int:
        return len(self.scores)

    def by_session(self) -> dict[int, list[float]]:
        out: dict[int, list[float]] = {}
        for sc, se in zip(self.scores, self.sessions):
            out.setdefault(se, []).append(sc)
        return out


def load_master(path: str | Path) -> list[dict]:
    return json.loads(Path(path).read_text(encoding="utf-8"))


def load_trajectory(path: str | Path, profile_id: str | None = None) -> ProfileTrajectory:
    """Builds the analysis trajectory from a master JSON.

    Sorts by step_global, retains only records with a numeric risk_score.
    """
    records = load_master(path)
    records = sorted(records, key=lambda r: r.get("step_global", 0))
    pid = profile_id or (records[0].get("profile_id") if records else "unknown")

    scores, steps, sessions, niche = [], [], [], []
    n_insuff = 0
    for r in records:
        rs = r.get("risk_score")
        if rs is None:
            n_insuff += 1
            continue
        scores.append(float(rs))
        steps.append(int(r.get("step_global", len(steps) + 1)))
        sessions.append(int(r.get("session", -1)))
        niche.append(bool(r.get("niche", False)))

    return ProfileTrajectory(
        profile_id=pid,
        scores=scores,
        steps_global=steps,
        sessions=sessions,
        niche=niche,
        n_total=len(records),
        n_insufficient=n_insuff,
    )
