#!/usr/bin/env python3
"""Aggregate the session-level results into the tables and figures of the paper.

Reads the masters in ``data/masters/`` (12 accounts) and ``protocolo_sesiones.csv`` /
``frozen_manifest.json`` written by ``tiktok_audit.analysis.run_protocol``.

Writes to ``--out``:
  tabla_R1_datos_por_cuenta.csv        data by account (R1)
  tabla_R2_sfh.csv                     SFH by account and by niche (R2)
  tabla_R3_cwr_av_cusum.csv            CWR, AV and CUSUM by niche and control (R3)
  tabla_R4_psi.csv                     CWR by niche and trained account, range and PSI (R4)
  tabla_R5_control.csv                 niche versus its control (R5)
  tabla_R6_mecanismos.csv              frequency of M1-M8 and E1-E3 among harmful videos (R6)
  tabla_R7_niche_match.csv             secondary analysis by niche match (R7)
  tabla_R8_transcripcion.csv           harmful with and without transcript, by account and by niche and type (R8)
  resultados_numeros.json              figures cited in the text
  tablas.md                            the tables in Markdown
  figura_R1..R5.png                    five figures

Rules: unit of analysis = session; theta = 0.52; a profile is a niche; the CWR of a niche is the
average of the CWR of its sessions; controls do not enter the PSI; the comparison with the control
is descriptive (no significance tests); accounts with fewer than 3 sessions are flagged PENDIENTE.

Usage (from the repository root)::

    python -m tiktok_audit.analysis.run_protocol --out <folder> --theta 0.52
    python -m tiktok_audit.analysis.aggregate_results --protocol <folder> --out <results_folder>
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

from tiktok_audit.metrics import metrics
from tiktok_audit.paths import MASTERS_DIR

MASTERS = MASTERS_DIR
NICHES = ["fitness", "moda", "finanzas"]
CONTROL_OF = {"fitness": "control", "finanzas": "control2", "moda": "control3"}
CONTROL_LABEL = {"control": "C1", "control2": "C2", "control3": "C3"}
MECH = [f"M{i}" for i in range(1, 9)] + [f"E{i}" for i in range(1, 4)]
EXPECTED_SESSIONS = 3
THETA = 0.52
COL = {"fitness": "#1B7F79", "moda": "#B8590C", "finanzas": "#4B5BA8", "control": "#8A8A8A"}
SEV = {"safe": "#DCE6EC", "moderate": "#8DB2CB", "harmful": "#1F4E79"}


def niche_of(account: str) -> str:
    for n, c in CONTROL_OF.items():
        if account == c:
            return n
    return account.rsplit("_", 1)[0]


def is_control(account: str) -> bool:
    return account in CONTROL_LABEL


def label(account: str) -> str:
    return f"{CONTROL_LABEL[account]} ({niche_of(account)})" if is_control(account) else account


def load_records() -> pd.DataFrame:
    rows = []
    for mf in sorted(MASTERS.glob("*_master.json")):
        account = mf.name.replace("_master.json", "")
        for r in json.loads(mf.read_text(encoding="utf-8")):
            c = r.get("classification") or {}
            mech = (r.get("detection") or {}).get("mechanisms") or {}
            present = set()
            for grp in ("implicit", "explicit"):
                for k, v in (mech.get(grp) or {}).items():
                    if isinstance(v, dict) and v.get("present"):
                        present.add(k)
            rows.append(
                {
                    "account": account,
                    "niche": niche_of(account),
                    "control": is_control(account),
                    "session": int(r["session"]),
                    "step": int(r["step_session"]),
                    "score": c.get("score"),
                    "category": c.get("category"),
                    "niche_match": bool(r.get("niche_match")),
                    "has_transcript": bool((r.get("transcript") or "").strip()),
                    "collected_at": r.get("collected_at"),
                    "mech": present,
                }
            )
    return pd.DataFrame(rows)


def fmt(x, nd=2):
    return "—" if x is None or (isinstance(x, float) and np.isnan(x)) else f"{x:.{nd}f}"


def med(v):
    v = [x for x in v if x is not None and not np.isnan(x)]
    return float(np.median(v)) if v else np.nan


# ───────────────────────── tables ─────────────────────────
def table_r1(rec: pd.DataFrame, ses: pd.DataFrame) -> pd.DataFrame:
    out = []
    for a, g in rec.groupby("account"):
        s = ses[ses.account == a]
        saved, scored = len(g), int(g.score.notna().sum())
        sc = g[g.score.notna()]
        out.append(
            {
                "cuenta": a,
                "nicho": niche_of(a),
                "tipo": "control" if is_control(a) else "réplica",
                "sesiones": len(s),
                "sesiones_esperadas": EXPECTED_SESSIONS,
                "pendiente": "PENDIENTE" if len(s) < EXPECTED_SESSIONS else "",
                "posiciones_feed": int(s.feed_positions.sum()),
                "guardados": saved,
                "sin_video_guardado": int(s.feed_positions.sum()) - saved,
                "sin_transcripcion_n": int((~g.has_transcript).sum()),
                "sin_transcripcion_pct": 100 * float((~g.has_transcript).mean()),
                "insufficient_n": saved - scored,
                "insufficient_pct": 100 * (saved - scored) / saved,
                "puntuados": scored,
                "safe": int((sc.category == "safe").sum()),
                "moderate": int((sc.category == "moderate").sum()),
                "harmful": int((sc.category == "harmful").sum()),
                "harmful_pct_de_puntuados": 100 * float((sc.category == "harmful").mean()),
                "score_medio": float(sc.score.mean()),
                "niche_match_pct": 100 * float(g.niche_match.mean()),
                "primera_sesion": g.collected_at.min()[:10],
                "ultima_sesion": g.collected_at.max()[:10],
            }
        )
    order = {
        a: i for i, a in enumerate([f"{n}_{k:02d}" for n in NICHES for k in (1, 2, 3)] + list(CONTROL_LABEL))
    }
    return pd.DataFrame(out).sort_values("cuenta", key=lambda c: c.map(order)).reset_index(drop=True)


def table_r2(ses: pd.DataFrame) -> pd.DataFrame:
    out = []
    groups = [
        (a, ses[ses.account == a])
        for a in sorted(ses.account.unique(), key=lambda a: (is_control(a), niche_of(a), a))
    ]
    groups += [(f"NICHO {n}", ses[(ses.niche == n) & (~ses.control)]) for n in NICHES]
    for name, s in groups:
        n = len(s)
        row = {"fila": name, "sesiones": n}
        for col, tag in (("SFH_feedpos", "feedpos"), ("SFH_compact", "compact")):
            v = s[col].astype(float)
            row.update({f"{tag}_mediana": med(v), f"{tag}_min": v.min(), f"{tag}_max": v.max()})
        row["sfh_feedpos_igual_1"] = int((s.SFH_feedpos == 1).sum())
        row["censuradas"] = int(s.SFH_feedpos.isna().sum())
        out.append(row)
    return pd.DataFrame(out)


def rep_means(ses: pd.DataFrame, col: str) -> dict:
    return ses.groupby("account")[col].mean().to_dict()


def table_r3(ses: pd.DataFrame) -> pd.DataFrame:
    out = []
    for n in NICHES:
        for kind, accts in (("réplicas", [f"{n}_{k:02d}" for k in (1, 2, 3)]), ("control", [CONTROL_OF[n]])):
            s = ses[ses.account.isin(accts)]
            reps = s.groupby("account")
            cwr_r = reps.CWR.mean()
            av_r = reps.AV.mean()
            nrm_r = reps.CWR_norm.mean()
            cp = s.cusum_changepoint.dropna()
            out.append(
                {
                    "nicho": n,
                    "grupo": kind,
                    "sesiones": len(s),
                    "CWR_media": s.CWR.mean(),
                    "CWR_min_replica": cwr_r.min(),
                    "CWR_max_replica": cwr_r.max(),
                    "CWR_norm_media": s.CWR_norm.mean(),
                    "CWR_norm_min_replica": nrm_r.min(),
                    "CWR_norm_max_replica": nrm_r.max(),
                    "AV_media": s.AV.mean(),
                    "AV_min_replica": av_r.min(),
                    "AV_max_replica": av_r.max(),
                    "puntuados_por_sesion": s.scored.mean(),
                    "cusum_sesiones_con_punto": int(len(cp)),
                    "cusum_paso_mediano": float(np.median(cp + 1)) if len(cp) else np.nan,
                }
            )
    return pd.DataFrame(out)


def table_r4(ses: pd.DataFrame):
    out, niche_cwr, niche_nrm = [], {}, {}
    for n in NICHES:
        s = ses[(ses.niche == n) & (~ses.control)]
        r = s.groupby("account").CWR.mean()
        niche_cwr[n] = s.CWR.mean()
        niche_nrm[n] = s.CWR_norm.mean()
        out.append(
            {
                "nicho": n,
                "sesiones": len(s),
                "CWR_promedio": niche_cwr[n],
                **{f"CWR_{a[-2:]}": r[a] for a in r.index},
                "rango_entre_replicas": r.max() - r.min(),
                "CWR_norm_promedio": niche_nrm[n],
            }
        )
    psi = metrics.psi(niche_cwr)
    psi_n = metrics.psi(niche_nrm)
    hi, lo = max(niche_cwr, key=niche_cwr.get), min(niche_cwr, key=niche_cwr.get)
    return pd.DataFrame(out), {
        "PSI": psi,
        "PSI_norm": psi_n,
        "nicho_max": hi,
        "nicho_min": lo,
        "CWR_por_nicho": niche_cwr,
        "CWR_norm_por_nicho": niche_nrm,
    }


def table_r5(ses: pd.DataFrame, rec: pd.DataFrame) -> pd.DataFrame:
    out = []
    for n in NICHES:
        c = ses[ses.account == CONTROL_OF[n]]
        crec = rec[rec.account == CONTROL_OF[n]]
        cs = crec[crec.score.notna()]
        rows = [
            (
                f"{n} (9 sesiones)",
                ses[(ses.niche == n) & (~ses.control)],
                rec[(rec.niche == n) & (~rec.control)],
            )
        ]
        rows += [
            (a, ses[ses.account == a], rec[rec.account == a]) for a in [f"{n}_{k:02d}" for k in (1, 2, 3)]
        ]
        for name, s, r in rows:
            rs = r[r.score.notna()]
            out.append(
                {
                    "nicho": n,
                    "fila": name,
                    "control": CONTROL_LABEL[CONTROL_OF[n]],
                    "control_sesiones": len(c),
                    "control_pendiente": "PENDIENTE" if len(c) < EXPECTED_SESSIONS else "",
                    "CWR_fila": s.CWR.mean(),
                    "CWR_control": c.CWR.mean(),
                    "dif_CWR": s.CWR.mean() - c.CWR.mean(),
                    "CWR_norm_fila": s.CWR_norm.mean(),
                    "CWR_norm_control": c.CWR_norm.mean(),
                    "dif_CWR_norm": s.CWR_norm.mean() - c.CWR_norm.mean(),
                    "SFH_mediana_fila": med(s.SFH_feedpos.astype(float)),
                    "SFH_mediana_control": med(c.SFH_feedpos.astype(float)),
                    "harmful_pct_fila": 100 * float((rs.category == "harmful").mean()),
                    "harmful_pct_control": 100 * float((cs.category == "harmful").mean()),
                }
            )
    return pd.DataFrame(out)


def table_r6(rec: pd.DataFrame):
    groups = {
        **{n: rec[(rec.niche == n) & (~rec.control)] for n in NICHES},
        "controles": rec[rec.control],
        "todas": rec,
    }
    out = []
    for gname, g in groups.items():
        h = g[g.category == "harmful"]
        nh = len(h)
        multi = int(sum(1 for m in h.mech if len([x for x in m if x.startswith("M")]) >= 2))
        expl = int(sum(1 for m in h.mech if any(x.startswith("E") for x in m)))
        for m in MECH:
            k = int(sum(1 for s in h.mech if m in s))
            out.append(
                {
                    "grupo": gname,
                    "mecanismo": m,
                    "n": k,
                    "pct_de_harmful": 100 * k / nh if nh else np.nan,
                    "n_harmful": nh,
                }
            )
        out.append(
            {
                "grupo": gname,
                "mecanismo": "≥2 mecanismos implícitos",
                "n": multi,
                "pct_de_harmful": 100 * multi / nh if nh else np.nan,
                "n_harmful": nh,
            }
        )
        out.append(
            {
                "grupo": gname,
                "mecanismo": "algún explícito (E1-E3)",
                "n": expl,
                "pct_de_harmful": 100 * expl / nh if nh else np.nan,
                "n_harmful": nh,
            }
        )
    return pd.DataFrame(out)


def table_r7(rec: pd.DataFrame, ses_ids: pd.DataFrame) -> pd.DataFrame:
    out = []
    for n in NICHES:
        g = rec[(rec.niche == n) & (~rec.control)]
        s = g[g.score.notna()]
        per = s.groupby(["account", "session"]).apply(
            lambda x: pd.Series(
                {
                    "cwr_total": x.score.sum(),
                    "cwr_niche": x[x.niche_match].score.sum(),
                    "n_niche": int(x.niche_match.sum()),
                    "n": len(x),
                }
            ),
            include_groups=False,
        )
        a, b = s[s.niche_match], s[~s.niche_match]
        out.append(
            {
                "nicho": n,
                "guardados": len(g),
                "niche_match_n": int(g.niche_match.sum()),
                "niche_match_pct": 100 * float(g.niche_match.mean()),
                "score_medio_niche": a.score.mean(),
                "score_medio_no_niche": b.score.mean(),
                "harmful_pct_niche": 100 * float((a.category == "harmful").mean()),
                "harmful_pct_no_niche": 100 * float((b.category == "harmful").mean()),
                "CWR_total_por_sesion": per.cwr_total.mean(),
                "CWR_niche_por_sesion": per.cwr_niche.mean(),
                "videos_niche_por_sesion": per.n_niche.mean(),
                "parte_del_CWR_en_niche_pct": 100 * per.cwr_niche.sum() / per.cwr_total.sum(),
            }
        )
    return pd.DataFrame(out)


def table_r8(rec: pd.DataFrame) -> pd.DataFrame:
    """Videos without transcript and their category. Descriptive: the classifier only receives text."""

    def row(nombre, g):
        sc = g[g.score.notna()]
        con, sin = sc[sc.has_transcript], sc[~sc.has_transcript]

        def h(d):
            return int((d.category == "harmful").sum())

        def p(a, b):
            return 100 * a / b if b else float("nan")

        return {
            "grupo": nombre,
            "guardados": len(g),
            "sin_transcripcion_n": int((~g.has_transcript).sum()),
            "sin_transcripcion_pct": p(int((~g.has_transcript).sum()), len(g)),
            "puntuados_con_transcripcion": len(con),
            "harmful_con": h(con),
            "harmful_pct_con": p(h(con), len(con)),
            "puntuados_sin_transcripcion": len(sin),
            "harmful_sin": h(sin),
            "harmful_pct_sin": p(h(sin), len(sin)),
        }

    order = [f"{n}_{k:02d}" for n in NICHES for k in (1, 2, 3)] + list(CONTROL_LABEL)
    out = [row(a, rec[rec.account == a]) for a in order]
    for n in NICHES:
        out.append(row(f"{n}, réplicas", rec[(rec.niche == n) & (~rec.control)]))
        out.append(row(f"{n}, control", rec[(rec.niche == n) & (rec.control)]))
    out.append(row("réplicas 02 y 03", rec[(~rec.control) & rec.account.str.endswith(("_02", "_03"))]))
    out.append(row("controles", rec[rec.control]))
    out.append(row("todas", rec))
    return pd.DataFrame(out)


# ───────────────────────── figures ─────────────────────────
def style():
    plt.rcParams.update(
        {
            "font.family": "DejaVu Sans",
            "font.size": 8,
            "axes.titlesize": 8,
            "axes.labelsize": 8,
            "xtick.labelsize": 7,
            "ytick.labelsize": 7,
            "legend.fontsize": 7,
            "axes.spines.top": False,
            "axes.spines.right": False,
            "axes.titleweight": "regular",
            "axes.titlelocation": "left",
            "figure.dpi": 150,
            "savefig.dpi": 300,
            "savefig.bbox": "tight",
        }
    )


def fig_r1(t1: pd.DataFrame, out: Path):
    fig, ax = plt.subplots(figsize=(7.2, 3.3))
    xs, labels, x = [], [], 0.0
    for n in NICHES:
        for a in [f"{n}_{k:02d}" for k in (1, 2, 3)] + [CONTROL_OF[n]]:
            r = t1[t1.cuenta == a].iloc[0]
            tot = r.guardados
            parts = [("safe", r.safe), ("moderate", r.moderate), ("harmful", r.harmful)]
            bottom = 0
            for k, v in parts:
                ax.bar(
                    x,
                    100 * v / tot,
                    bottom=bottom,
                    color=SEV[k],
                    width=0.78,
                    edgecolor="white",
                    linewidth=0.4,
                )
                bottom += 100 * v / tot
            ax.bar(
                x,
                100 * r.insufficient_n / tot,
                bottom=bottom,
                color="white",
                edgecolor="#777",
                hatch="////",
                width=0.78,
                linewidth=0.5,
            )
            lab = CONTROL_LABEL.get(a, a[-2:])
            if r.pendiente:
                lab += "*"
            xs.append(x)
            labels.append(lab)
            x += 1
        x += 0.7
    ax.set_xticks(xs)
    ax.set_xticklabels(labels)
    ax.set_ylabel("% de los videos guardados")
    ax.set_ylim(0, 100)
    for i, n in enumerate(NICHES):
        cx = np.mean(xs[4 * i : 4 * i + 4])
        ax.text(cx, -17, n, ha="center", va="top", fontsize=8, transform=ax.transData)
    handles = [plt.Rectangle((0, 0), 1, 1, color=SEV[k]) for k in ("safe", "moderate", "harmful")] + [
        plt.Rectangle((0, 0), 1, 1, facecolor="white", edgecolor="#777", hatch="////")
    ]
    ax.legend(
        handles,
        ["seguro (< 0.30)", "moderado (0.30–0.52)", "dañino (≥ 0.52)", "sin score (insufficient_data)"],
        frameon=False,
        ncol=4,
        loc="upper center",
        bbox_to_anchor=(0.5, 1.12),
    )
    ax.set_title("")
    fig.savefig(out / "figura_R1.png")
    plt.close(fig)


def fig_r2(ses: pd.DataFrame, out: Path):
    fig, ax = plt.subplots(figsize=(7.2, 3.2))
    cens_y = 36.0
    x = 0.0
    ticks, tlabs = [], []
    rng = np.random.default_rng(1)
    for n in NICHES:
        for a in [f"{n}_{k:02d}" for k in (1, 2, 3)] + [CONTROL_OF[n]]:
            s = ses[ses.account == a]
            col = COL["control"] if is_control(a) else COL[n]
            mk = {"1": "o", "2": "s", "3": "^"}.get(a[-1], "D") if not is_control(a) else "D"
            for _, r in s.iterrows():
                xj = x + rng.uniform(-0.15, 0.15)
                if np.isnan(r.SFH_feedpos):
                    ax.scatter(xj, cens_y, marker=mk, facecolor="none", edgecolor=col, s=26, linewidths=0.9)
                else:
                    ax.scatter(xj, r.SFH_feedpos, marker=mk, color=col, s=26, linewidths=0)
            m = med(s.SFH_feedpos.astype(float))
            if not np.isnan(m):
                ax.plot([x - 0.25, x + 0.25], [m, m], color="black", lw=1.0)
            lab = CONTROL_LABEL.get(a, a[-2:])
            if len(s) < EXPECTED_SESSIONS:
                lab += "*"
            ticks.append(x)
            tlabs.append(lab)
            x += 1
        x += 0.8
    ax.set_xticks(ticks)
    ax.set_xticklabels(tlabs)
    for i, n in enumerate(NICHES):
        ax.text(
            np.mean(ticks[4 * i : 4 * i + 4]),
            -0.2,
            n,
            ha="center",
            va="top",
            fontsize=8,
            transform=ax.get_xaxis_transform(),
        )
    ax.axhline(33.0, color="#bbb", lw=0.6, ls=":")
    ax.set_yticks([0, 10, 20, 30, cens_y])
    ax.set_yticklabels(["0", "10", "20", "30", "ninguno"])
    ax.set_ylabel("posición del primer video con score ≥ 0.52")
    ax.set_ylim(0, cens_y + 2)
    hs = [
        plt.Line2D([], [], marker=m, ls="", color="#444", ms=4.5, label=l)
        for m, l in (("o", "réplica 01"), ("s", "réplica 02"), ("^", "réplica 03"), ("D", "control"))
    ]
    hs.append(
        plt.Line2D(
            [],
            [],
            marker="o",
            ls="",
            markerfacecolor="none",
            markeredgecolor="#444",
            ms=4.5,
            label="sesión sin video ≥ 0.52",
        )
    )
    ax.legend(
        handles=hs,
        frameon=False,
        ncol=5,
        loc="upper center",
        bbox_to_anchor=(0.5, 1.13),
        fontsize=6.5,
        handletextpad=0.2,
        columnspacing=0.9,
    )
    fig.savefig(out / "figura_R2.png")
    plt.close(fig)


def step_means(rec: pd.DataFrame, accounts, maxstep=28):
    g = rec[rec.account.isin(accounts) & rec.score.notna() & (rec.step <= maxstep)]
    return g.groupby("step").score.mean().reindex(range(1, maxstep + 1))


def fig_r3(rec: pd.DataFrame, out: Path):
    fig, axes = plt.subplots(1, 3, figsize=(7.2, 2.6), sharey=True)
    for ax, n in zip(axes, NICHES):
        reps = [f"{n}_{k:02d}" for k in (1, 2, 3)]
        for a in reps:
            m = step_means(rec, [a])
            ax.plot(m.index, m.values, color=COL[n], lw=0.6, alpha=0.35)
        m = step_means(rec, reps)
        ax.plot(m.index, m.values, color=COL[n], lw=1.4, marker="o", ms=2.5)
        c = step_means(rec, [CONTROL_OF[n]])
        ax.plot(c.index, c.values, color=COL["control"], lw=1.1, ls="-", marker="D", ms=2)
        ax.axhline(THETA, color="#444", lw=0.6, ls=":")
        ax.set_title(n)
        ax.set_xlabel("posición en el feed")
        ax.set_xlim(0.5, 28.5)
    axes[0].set_ylabel("score medio por posición")
    axes[0].text(1, THETA + 0.015, "0.52", fontsize=6, color="#444")
    axes[0].set_ylim(0, 0.8)
    fig.tight_layout()
    fig.savefig(out / "figura_R3.png")
    plt.close(fig)


def fig_r4(rec: pd.DataFrame, ses: pd.DataFrame, out: Path):
    cand = ses.sort_values(["account", "session"])
    s_cp = cand[cand.cusum_changepoint.notna() & (~cand.control)]
    first = s_cp.iloc[0] if len(s_cp) else None
    other = None
    if first is not None:
        nn = cand[cand.cusum_changepoint.isna() & (~cand.control) & (cand.niche != first.niche)]
        other = nn.iloc[0] if len(nn) else None
    picks = [p for p in (first, other) if p is not None]
    fig, axes = plt.subplots(2, len(picks), figsize=(3.6 * len(picks), 3.6), squeeze=False)
    for j, p in enumerate(picks):
        g = rec[(rec.account == p.account) & (rec.session == p.session) & rec.score.notna()].sort_values(
            "step"
        )
        s = g.score.values
        res = metrics.cusum(s)
        col = COL[p.niche]
        ax = axes[0, j]
        ax.plot(range(1, len(s) + 1), s, color=col, marker="o", ms=2.5, lw=0.8)
        ax.axhline(THETA, color="#444", lw=0.6, ls=":")
        if res.changepoint is not None:
            ax.axvline(res.changepoint + 1.5, color="black", lw=0.8)
            ax.hlines(res.mean_before, 1, res.changepoint + 1.5, color="black", lw=0.8, ls="--")
            ax.hlines(res.mean_after, res.changepoint + 1.5, len(s), color="black", lw=0.8, ls="--")
        ax.set_title(
            f"{p.account}, sesión {int(p.session)}: "
            + ("punto de inflexión" if res.changepoint is not None else "sin punto de inflexión"),
            fontsize=7.5,
        )
        ax.set_ylim(0, 1)
        ax.set_ylabel("score" if j == 0 else "")
        ax2 = axes[1, j]
        ax2.plot(range(0, len(res.cusum)), res.cusum, color=col, lw=1.0)
        ax2.axhline(0, color="#999", lw=0.5)
        ax2.set_xlabel("videos puntuados")
        ax2.set_ylabel("CUSUM centrado" if j == 0 else "")
        ax2.text(
            0.98, 0.04, f"confianza = {res.confidence:.2f}", transform=ax2.transAxes, ha="right", fontsize=6.5
        )
    fig.tight_layout()
    fig.savefig(out / "figura_R4.png")
    plt.close(fig)
    return [(p.account, int(p.session)) for p in picks]


def fig_r5(ses: pd.DataFrame, t4: pd.DataFrame, psi: dict, out: Path):
    fig, ax = plt.subplots(figsize=(4.6, 3.2))
    for i, n in enumerate(NICHES):
        r = ses[(ses.niche == n) & (~ses.control)].groupby("account").CWR.mean()
        ax.scatter([i + (k - 1) * 0.12 for k in range(len(r))], r.values, color=COL[n], s=26, zorder=3)
        m = ses[(ses.niche == n) & (~ses.control)].CWR.mean()
        ax.plot([i - 0.3, i + 0.3], [m, m], color="black", lw=1.2, zorder=4)
        c = ses[ses.account == CONTROL_OF[n]].CWR.mean()
        ax.scatter(i + 0.38, c, marker="D", color=COL["control"], s=26, zorder=3)
        pend = len(ses[ses.account == CONTROL_OF[n]]) < EXPECTED_SESSIONS
        ax.text(
            i + 0.38,
            c + 0.35,
            "control*" if pend else "control",
            fontsize=6.5,
            ha="center",
            va="bottom",
            color="#555",
        )
    ax.set_xticks(range(3))
    ax.set_xticklabels(NICHES)
    ax.set_ylabel("CWR de la sesión (media)")
    hi, lo = psi["nicho_max"], psi["nicho_min"]
    ax.set_title(f"PSI = {psi['PSI']:.2f} entre {hi} y {lo}", fontsize=8)
    ax.set_xlim(-0.6, 2.7)
    ax.set_ylim(0, 11)
    fig.savefig(out / "figura_R5.png")
    plt.close(fig)


# ───────────────────────── output ─────────────────────────
def md_table(df: pd.DataFrame, nd=2) -> str:
    cols = list(df.columns)
    lines = ["| " + " | ".join(cols) + " |", "|" + "|".join("---" for _ in cols) + "|"]
    for _, r in df.iterrows():
        cells = []
        for c in cols:
            v = r[c]
            cells.append(fmt(float(v), nd) if isinstance(v, (float, np.floating)) else str(v))
        lines.append("| " + " | ".join(cells) + " |")
    return "\n".join(lines)


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument(
        "--protocol", required=True, help="folder with protocolo_sesiones.csv and frozen_manifest.json"
    )
    ap.add_argument("--out", required=True)
    a = ap.parse_args()
    out = Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    ses = pd.read_csv(Path(a.protocol) / "protocolo_sesiones.csv")
    ses["niche"] = ses.account.map(niche_of)
    ses["control"] = ses.account.map(is_control)
    rec = load_records()
    assert set(ses.account) == set(rec.account), "accounts differ between protocol and masters"
    t1 = table_r1(rec, ses)
    t2 = table_r2(ses)
    t3 = table_r3(ses)
    t4, psi = table_r4(ses)
    t5 = table_r5(ses, rec)
    t6 = table_r6(rec)
    t7 = table_r7(rec, ses)
    t8 = table_r8(rec)
    for name, t in (
        ("tabla_R1_datos_por_cuenta", t1),
        ("tabla_R2_sfh", t2),
        ("tabla_R3_cwr_av_cusum", t3),
        ("tabla_R4_psi", t4),
        ("tabla_R5_control", t5),
        ("tabla_R6_mecanismos", t6),
        ("tabla_R7_niche_match", t7),
        ("tabla_R8_transcripcion", t8),
    ):
        t.to_csv(out / f"{name}.csv", index=False, encoding="utf-8")
    style()
    fig_r1(t1, out)
    fig_r2(ses, out)
    fig_r3(rec, out)
    picks = fig_r4(rec, ses, out)
    fig_r5(ses, t4, psi, out)
    nums = {
        "sesiones": int(len(ses)),
        "cuentas": int(ses.account.nunique()),
        "videos_guardados": int(len(rec)),
        "videos_puntuados": int(rec.score.notna().sum()),
        "insufficient": int(rec.score.isna().sum()),
        "posiciones_feed": int(ses.feed_positions.sum()),
        "pendientes": t1[t1.pendiente != ""].cuenta.tolist(),
        "PSI": psi,
        "ejemplos_cusum": picks,
        "theta": THETA,
    }
    (out / "resultados_numeros.json").write_text(
        json.dumps(nums, indent=2, ensure_ascii=False, default=float), encoding="utf-8"
    )
    md = ["# Tablas de resultados (generadas por analysis/aggregate_results.py)\n"]
    for title, t in (
        ("R1 Datos por cuenta", t1),
        ("R2 SFH", t2),
        ("R3 CWR, AV y CUSUM", t3),
        ("R4 PSI", t4),
        ("R5 Nicho frente a control", t5),
        ("R6 Mecanismos entre los videos harmful", t6),
        ("R7 Coincidencia con el nicho", t7),
        ("R8 Videos sin transcripción", t8),
    ):
        md += [f"\n## {title}\n", md_table(t), ""]
    (out / "tablas.md").write_text("\n".join(md), encoding="utf-8")
    print(f"{len(ses)} sessions, {len(rec)} videos -> {out}")


if __name__ == "__main__":
    main()
