"""Integrity audit of the masters (read-only).

Checks, for the 12 accounts:
  - no record in ``error`` or without category;
  - category consistent with the score (safe < 0.30, moderate 0.30 to < 0.52, harmful >= 0.52) and
    ``insufficient_data`` without score;
  - ``risk_score`` / ``risk_category`` equal to ``classification.score`` / ``category``;
  - presence of ``detection`` and ``score_breakdown`` (schema v2);
  - repeated videos within an account and across accounts;
  - each ``sessions/raw_*.json`` file matches its master (same video_id).
Writes ``auditoria_sesiones.csv`` and ``auditoria_integridad.json`` to ``--out``.

Usage (from the repository root): ``python -m tiktok_audit.analysis.audit_masters --out <folder>``
"""

from __future__ import annotations

import argparse
import json
import re
from collections import Counter, defaultdict
from pathlib import Path

import pandas as pd

from tiktok_audit.paths import MASTERS_DIR, SESSIONS_DIR

MASTERS = MASTERS_DIR
SESSIONS = SESSIONS_DIR
THETA = 0.52


def expected_category(score):
    if score is None:
        return None
    return "harmful" if score >= THETA else "moderate" if score >= 0.30 else "safe"


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", required=True)
    a = ap.parse_args()
    out = Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    rows, checks = [], Counter()
    seen = defaultdict(set)
    session_files = defaultdict(list)
    for f in sorted(SESSIONS.glob("session_*.json")):
        m = re.match(r"session_(.+?)_(\d{8}_\d{6})\.json", f.name)
        if m:
            session_files[m.group(1)].append((m.group(2), f))
    for mf in sorted(MASTERS.glob("*_master.json")):
        acc = mf.name.replace("_master.json", "")
        recs = json.loads(mf.read_text(encoding="utf-8"))
        sess_sorted = sorted(session_files[acc])
        for sn in sorted({int(r["session"]) for r in recs}):
            rr = [r for r in recs if int(r["session"]) == sn]
            ids = [r["video_id"] for r in rr]
            cats = Counter((r.get("classification") or {}).get("category") for r in rr)
            sf = (
                json.loads(sess_sorted[sn - 1][1].read_text(encoding="utf-8"))
                if sn <= len(sess_sorted)
                else []
            )
            rows.append(
                {
                    "cuenta": acc,
                    "sesion": sn,
                    "inicio": min(r["collected_at"] for r in rr)[:16].replace("T", " "),
                    "guardados": len(rr),
                    "posiciones_feed": max(int(r["step_session"]) for r in rr),
                    "safe": cats["safe"],
                    "moderate": cats["moderate"],
                    "harmful": cats["harmful"],
                    "insufficient": cats["insufficient_data"],
                    "otras_categorias": sum(
                        v
                        for k, v in cats.items()
                        if k not in ("safe", "moderate", "harmful", "insufficient_data")
                    ),
                    "sin_transcripcion": sum(1 for r in rr if not (r.get("transcript") or "").strip()),
                    "repetidos_en_sesion": len(ids) - len(set(ids)),
                    "session_json_igual_a_master": sorted(x["video_id"] for x in sf) == sorted(ids)
                    if sf
                    else None,
                }
            )
        for r in recs:
            c = r.get("classification") or {}
            s, cat = c.get("score"), c.get("category")
            checks["registros"] += 1
            checks["categoria_error_o_vacia"] += cat not in (
                "safe",
                "moderate",
                "harmful",
                "insufficient_data",
            )
            if cat in ("safe", "moderate", "harmful"):
                checks["puntuados"] += 1
                checks["score_nulo_en_puntuado"] += s is None
                checks["categoria_distinta_de_la_esperada"] += s is not None and expected_category(s) != cat
            else:
                checks["insufficient_con_score"] += s is not None
            checks["risk_distinto_de_classification"] += (
                r.get("risk_score") != s or r.get("risk_category") != cat
            )
            checks["sin_detection"] += not r.get("detection")
            checks["sin_score_breakdown"] += not r.get("score_breakdown")
            seen[r["video_id"]].add(acc)
        ids = [r["video_id"] for r in recs]
        checks["repetidos_dentro_de_cuenta"] += len(ids) - len(set(ids))
    checks["videos_en_mas_de_una_cuenta"] = sum(1 for v in seen.values() if len(v) > 1)
    sc = [
        (r["classification"]["score"], r["classification"]["category"])
        for mf in MASTERS.glob("*_master.json")
        for r in json.loads(mf.read_text(encoding="utf-8"))
        if r["classification"].get("score") is not None
    ]
    checks["min_score_harmful"] = min(s for s, c in sc if c == "harmful")
    checks["max_score_moderate"] = max(s for s, c in sc if c == "moderate")
    pd.DataFrame(rows).to_csv(out / "auditoria_sesiones.csv", index=False, encoding="utf-8")
    (out / "auditoria_integridad.json").write_text(
        json.dumps(dict(checks), indent=2, ensure_ascii=False), encoding="utf-8"
    )
    print(json.dumps(dict(checks), ensure_ascii=False))


if __name__ == "__main__":
    main()
