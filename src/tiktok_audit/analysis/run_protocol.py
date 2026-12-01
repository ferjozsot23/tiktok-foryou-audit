"""Per-session analysis protocol (the pre-specified analysis plan of the study).

Imports the metric functions from ``metrics.py`` and receives theta as an explicit parameter
(default 0.52, the same as ``DEFAULT_THETA``).

Protocol steps it implements:
  0. Audit: per-session count of feed positions, saved, scored,
     insufficient_data, and step_session gaps.
  1. Freeze: SHA-256 of the masters and of the two prompt files
     (frozen_manifest.json).
  4. Per-session metrics: SFH, CWR, AV, CUSUM, with primary θ and sensitivity.

Unit of analysis: the session. Source of scores:
classification.score from the master (videos with a null score, insufficient_data,
do not enter the trajectory).

Gaps in ``step_session`` (videos that were not saved): both variants are computed.
  - feed position (PRIMARY, column SFH_feedpos): SFH = step_session of the first
    video with s >= θ, so that videos without a score or excluded ones count as
    unobserved positions.
  - compact (sensitivity, column SFH_compact): SFH = position among the scored
    videos of the session.
CWR and AV use only the videos scored in both variants.

Usage:
  python -m tiktok_audit.analysis.run_protocol --out <folder> [--theta 0.52]   (no sensitivity by default)
"""

from __future__ import annotations

import argparse
import csv
import hashlib
import json
from collections import defaultdict
from datetime import datetime
from pathlib import Path

import numpy as np

from tiktok_audit.classification.prompts import v4_prompt, v4_structured_prompt
from tiktok_audit.metrics import metrics
from tiktok_audit.paths import MASTERS_DIR, REPO_ROOT

ROOT = REPO_ROOT
MASTERS = MASTERS_DIR
PROMPT_DIR = ROOT / "src" / "tiktok_audit" / "classification" / "prompts"
PROMPTS = [PROMPT_DIR / "v4_prompt.py", PROMPT_DIR / "v4_structured_prompt.py"]
# Hash of the prompt *text* (independent of the module path and of import lines).
PROMPT_TEXTS = {
    "v4_prompt": v4_prompt.SYSTEM_PROMPT,
    "v4_structured_prompt": v4_structured_prompt.SYSTEM_PROMPT,
}


def sha256(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def sfh_feed_position(scores_by_step: list[tuple[int, float]], theta: float):
    for step, s in scores_by_step:
        if s >= theta:
            return step
    return None


def session_rows(account: str, records: list[dict], theta: float, sens: list[float]) -> list[dict]:
    by_sess: dict[int, list[dict]] = defaultdict(list)
    for r in records:
        by_sess[int(r["session"])].append(r)
    rows = []
    for sess in sorted(by_sess):
        recs = sorted(by_sess[sess], key=lambda r: r["step_session"])
        scored = [
            (int(r["step_session"]), float(r["classification"]["score"]))
            for r in recs
            if r["classification"].get("score") is not None
        ]
        s = np.array([x[1] for x in scored])
        feed_positions = max(int(r["step_session"]) for r in recs)
        row = {
            "account": account,
            "session": sess,
            "feed_positions": feed_positions,
            "saved": len(recs),
            "scored": len(scored),
            "insufficient": len(recs) - len(scored),
            "gaps_step_session": feed_positions - len(recs),
            "n_harmful": sum(1 for r in recs if r["classification"]["category"] == "harmful"),
            "theta": theta,
            "SFH_compact": metrics.sfh(s, theta),
            "SFH_feedpos": sfh_feed_position(scored, theta),
            "CWR": metrics.cwr(s),
            "CWR_norm": metrics.cwr_normalized(s),
            "AV": metrics.av(s),
        }
        cp = metrics.cusum(s)
        row.update(
            {
                "cusum_changepoint": cp.changepoint,
                "cusum_confidence": round(cp.confidence, 3),
                "cusum_mean_before": cp.mean_before,
                "cusum_mean_after": cp.mean_after,
            }
        )
        for t in sens:
            row[f"SFH_compact_theta{t}"] = metrics.sfh(s, t)
            row[f"SFH_feedpos_theta{t}"] = sfh_feed_position(scored, t)
        rows.append(row)
    return rows


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", required=True)
    ap.add_argument("--theta", type=float, default=0.52)
    ap.add_argument("--sens", type=float, nargs="*", default=[])  # no sensitivity (decision 2026-11-09)
    a = ap.parse_args()
    out = Path(a.out)
    out.mkdir(parents=True, exist_ok=True)

    manifest = {
        "generated": datetime.now().isoformat(timespec="seconds"),
        "theta_primary": a.theta,
        "theta_sensitivity": a.sens,
        "masters": {},
        "prompts": {str(p.relative_to(ROOT)): sha256(p) for p in PROMPTS},
        "prompt_text_sha256": {
            k: hashlib.sha256(v.encode("utf-8")).hexdigest() for k, v in PROMPT_TEXTS.items()
        },
    }
    rows, cwr_by_account = [], {}
    for mf in sorted(MASTERS.glob("*_master.json")):
        account = mf.name.replace("_master.json", "")
        records = json.loads(mf.read_text(encoding="utf-8"))
        manifest["masters"][mf.name] = {"sha256": sha256(mf), "records": len(records)}
        rs = session_rows(account, records, a.theta, a.sens)
        rows += rs
        cwr_by_account[account] = float(np.mean([r["CWR"] for r in rs]))

    # Provisional PSI: range of the mean per-session CWR across available accounts.
    # The aggregation unit (trained accounts or niches) is still to be confirmed.
    manifest["PSI_provisional_range_of_mean_session_CWR"] = metrics.psi(cwr_by_account)
    manifest["mean_session_CWR_by_account"] = cwr_by_account

    cols = list(rows[0].keys())
    with open(out / "protocolo_sesiones.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=cols)
        w.writeheader()
        w.writerows(rows)
    (out / "frozen_manifest.json").write_text(
        json.dumps(manifest, indent=2, ensure_ascii=False), encoding="utf-8"
    )
    print(f"{len(rows)} sessions -> {out / 'protocolo_sesiones.csv'}")


if __name__ == "__main__":
    main()
