#!/usr/bin/env python3
r"""Figures for the three research questions (each answers a single question, by niche, trained accounts vs. control).
P1  fig_p1_sfh:     histogram of the position of the first harmful video (SFH): trained accounts (27 sessions) vs. control (9).
P2  fig_p2_dinamica: mean risk score by feed position bins (1-7, 8-14, 15-21, 22-28), by niche.
P3  fig_p3_perfil:  PSI (difference between niches) vs. CWR range among the three trained accounts of each niche.
Inputs (read-only): Escritura/resultados/protocolo_sesiones.csv and the masters (via analysis.aggregate_results.load_records).
Outputs: overleaf/figs/fig_p{1,2,3}_*[_es].pdf/.png and overleaf/generated/figuras_preguntas_numeros.json
Usage: python paper/make_fig_preguntas.py [en|es] [--out DIR]"""

import argparse
import json
from pathlib import Path

import matplotlib as mpl
import numpy as np
import pandas as pd

mpl.use("Agg")
import matplotlib.pyplot as plt

from tiktok_audit.analysis.aggregate_results import CONTROL_OF, NICHES, load_records
from tiktok_audit.paths import REPO_ROOT, RESULTS_DIR

_parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
_parser.add_argument(
    "lang", nargs="?", default="en", choices=["en", "es"], help="figure language (default: en)"
)
_parser.add_argument(
    "--out", default=str(REPO_ROOT / "paper" / "build"), help="build folder (default: paper/build)"
)
_args = _parser.parse_args()

mpl.rcParams.update(
    {
        "pdf.fonttype": 42,
        "font.family": "DejaVu Sans",
        "font.size": 8,
        "axes.labelsize": 8,
        "xtick.labelsize": 6.5,
        "ytick.labelsize": 6.5,
        "legend.fontsize": 7,
        "axes.spines.top": False,
        "axes.spines.right": False,
        "xtick.direction": "out",
        "ytick.direction": "out",
        "axes.linewidth": 0.7,
        "xtick.major.width": 0.7,
        "ytick.major.width": 0.7,
    }
)
BLUE, ORANGE, GREY = "#1f4e79", "#c8641a", "#555555"
LANG = _args.lang
T = {
    "en": dict(
        fitness="Fitness",
        moda="Fashion",
        finanzas="Finance",
        rep="Trained",
        ctl="Control",
        x1="Position of the first harmful video",
        y1="% of sessions",
        none="none",
        rep_n="Trained ({n} sessions)",
        ctl_n="Control ({n} sessions)",
        y2="Mean risk score",
        x2="Feed position within the session",
        x3="Difference in CWR per session",
        between="Between niches\n(PSI)",
        within="Within\n{n}",
    ),
    "es": dict(
        fitness="Fitness",
        moda="Moda",
        finanzas="Finanzas",
        rep="Entrenadas",
        ctl="Control",
        x1="Posici\u00f3n del primer video harmful",
        y1="% de sesiones",
        none="ninguno",
        rep_n="Entrenadas ({n} sesiones)",
        ctl_n="Control ({n} sesiones)",
        y2="Puntaje de riesgo medio",
        x2="Posici\u00f3n del feed dentro de la sesi\u00f3n",
        x3="Diferencia en CWR por sesi\u00f3n",
        between="Entre nichos\n(PSI)",
        within="Dentro de\n{n}",
    ),
}[LANG]
NAME = {k: T[k] for k in NICHES}
sfx = "" if LANG == "en" else "_" + LANG
OUT = Path(_args.out)
FIGS = OUT / "figs"
GEN = OUT / "generated"
FIGS.mkdir(parents=True, exist_ok=True)
GEN.mkdir(parents=True, exist_ok=True)

ses = pd.read_csv(RESULTS_DIR / "protocolo_sesiones.csv")
rec = load_records()
assert len(rec) == 1038 and len(ses) == 36
ses["ctrl"] = ses.account.isin(CONTROL_OF.values())
ses["niche"] = ses.account.map(
    lambda a: (
        next((n for n in NICHES if a.startswith(n)), None) or next(n for n, c in CONTROL_OF.items() if c == a)
    )
)


def check_text(fig, name):
    fig.canvas.draw()
    r = fig.canvas.get_renderer()
    fb = fig.bbox
    hidden = set()
    for a_ in fig.axes:
        for axis, lim in ((a_.xaxis, a_.get_xlim()), (a_.yaxis, a_.get_ylim())):
            lo_, hi_ = min(lim), max(lim)
            for tk in axis.get_major_ticks():
                if not (lo_ - 1e-9 <= tk.get_loc() <= hi_ + 1e-9):
                    hidden.add(tk.label1)
    texts = [
        (t, t.get_window_extent(r))
        for t in fig.findobj(mpl.text.Text)
        if t.get_text().strip() and t.get_visible() and t not in hidden
    ]
    outside = [
        t.get_text()[:20]
        for t, b in texts
        if b.x0 < fb.x0 - 1 or b.x1 > fb.x1 + 1 or b.y0 < fb.y0 - 1 or b.y1 > fb.y1 + 1
    ]
    overl = [
        (a.get_text()[:15], b.get_text()[:15])
        for i, (a, ba) in enumerate(texts)
        for b, bb in texts[i + 1 :]
        if ba.overlaps(bb)
    ]
    assert not outside, f"{name}: text outside the figure: {outside}"
    assert not overl, f"{name}: overlapping texts: {overl}"


def save(fig, name):
    check_text(fig, name)
    fig.savefig(FIGS / f"{name}{sfx}.pdf")
    fig.savefig(FIGS / f"{name}{sfx}.png", dpi=200)
    plt.close(fig)


numbers = {}
# ------------------------------------------------------------------ P1: distribution of the position of the first harmful video
fig, ax = plt.subplots(figsize=(3.45, 2.4))
fig.subplots_adjust(left=0.15, right=0.985, bottom=0.2, top=0.97)
edges = [("1", 1, 1), ("2", 2, 2), ("3", 3, 3), ("4\u20135", 4, 5), ("6\u201310", 6, 10), ("11+", 11, 10**6)]
w = 0.38
counts = {}
for is_c, col, dx, key in ((False, BLUE, -w / 2 - 0.02, "rep_n"), (True, ORANGE, w / 2 + 0.02, "ctl_n")):
    v = ses[ses.ctrl == is_c].SFH_feedpos
    N_ = len(v)
    cnt = [int(((v >= lo) & (v <= hi)).sum()) for _, lo, hi in edges] + [int(v.isna().sum())]
    assert sum(cnt) == N_
    counts["ctrl" if is_c else "rep"] = cnt
    ax.bar(
        np.arange(len(cnt)) + dx,
        [100 * c / N_ for c in cnt],
        width=w,
        color=col,
        label=T[key].format(n=N_),
        zorder=3,
        linewidth=0,
    )
    for i, c in enumerate(cnt):
        if c:
            ax.text(
                i + dx,
                100 * c / N_ + 1,
                str(c),
                ha="center",
                va="bottom",
                fontsize=6.5,
                color=col,
                fontweight="bold",
            )
numbers["p1_hist"] = dict(bins=[e[0] for e in edges] + [T["none"]], **counts)
assert (
    counts["rep"][0] == 12
    and sum(counts["rep"]) == 27
    and counts["ctrl"][0] == 0
    and sum(counts["ctrl"]) == 9
)
ax.set_xticks(range(len(edges) + 1))
ax.set_xticklabels([e[0] for e in edges] + [T["none"]], fontsize=6.5)
ax.set_xlabel(T["x1"])
ax.set_ylabel(T["y1"])
ax.set_ylim(0, 58)
ax.legend(frameon=False, loc="upper right", fontsize=7, handlelength=1)
save(fig, "fig_p1_sfh")

# ------------------------------------------------------------------ P2: mean score by session segment
sc = rec[rec.score.notna() & (rec.step <= 28)].copy()
sc["bin"] = (sc.step - 1) // 7
fig, axs = plt.subplots(1, 3, figsize=(7.16, 2.0), sharey=True)
fig.subplots_adjust(left=0.07, right=0.985, bottom=0.25, top=0.88, wspace=0.08)
labs = ["1\u20137", "8\u201314", "15\u201321", "22\u201328"]
for ax, n in zip(axs, NICHES):
    for is_ctrl, col, mk in ((False, BLUE, "o"), (True, ORANGE, "s")):
        g = sc[(sc.niche == n) & (sc.control == is_ctrl)].groupby("bin").score.agg(["mean", "count"])
        assert len(g) == 4
        ax.plot(range(4), g["mean"].values, color=col, lw=1.4, marker=mk, ms=3.5, zorder=3)
        numbers[f"p2_{n}_{'ctrl' if is_ctrl else 'rep'}"] = [round(float(x), 3) for x in g["mean"].values]
    ax.set_xticks(range(4))
    ax.set_xticklabels(labs)
    ax.set_xlim(-0.3, 3.3)
    ax.set_ylim(0, 0.5)
    ax.set_title(NAME[n], loc="left", fontsize=8, fontweight="bold", pad=3)
axs[0].set_ylabel(T["y2"])
axs[1].set_xlabel(T["x2"])
axs[0].text(0.05, 0.40, T["rep"], color=BLUE, fontsize=7, transform=axs[0].transData)
axs[0].text(0.05, 0.05, T["ctl"], color=ORANGE, fontsize=7, transform=axs[0].transData)
save(fig, "fig_p2_dinamica")

# ------------------------------------------------------------------ P3: PSI vs. range within each niche
acc = ses[~ses.ctrl].groupby(["niche", "account"]).CWR.mean()
nmean = ses[~ses.ctrl].groupby("niche").CWR.mean()
psi = float(nmean.max() - nmean.min())
rngs = {n: float(acc[n].max() - acc[n].min()) for n in NICHES}
rng_fit = rngs["fitness"]
numbers["p3"] = dict(
    psi=psi,
    rng_fitness=rng_fit,
    ranges=rngs,
    niche_means={k: float(v) for k, v in nmean.items()},
    accounts={k: round(float(v), 3) for k, v in acc.droplevel(0).items()},
)
labs = [T["between"]] + [T["within"].format(n=NAME[n].lower()) for n in NICHES]
vals = [psi] + [rngs[n] for n in NICHES]
fig, ax = plt.subplots(figsize=(3.45, 2.3))
fig.subplots_adjust(left=0.27, right=0.985, bottom=0.2, top=0.97)
ys = list(range(4))[::-1]
ax.barh(ys, vals, color=[GREY] + [BLUE] * 3, height=0.62, zorder=3)
for y, v in zip(ys, vals):
    ax.text(v + 0.08, y, f"{v:.2f}", va="center", fontsize=7.5, fontweight="bold")
ax.set_yticks(ys)
ax.set_yticklabels(labs)
ax.tick_params(axis="y", length=0)
ax.set_xlim(0, 5.3)
ax.set_xlabel(T["x3"])
ax.spines["left"].set_visible(False)
save(fig, "fig_p3_perfil")
if LANG == "en":
    (GEN / "figuras_preguntas_numeros.json").write_text(json.dumps(numbers, indent=1), encoding="utf-8")
print("ok", round(psi, 3), round(rng_fit, 3))
