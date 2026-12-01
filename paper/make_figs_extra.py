#!/usr/bin/env python3
r"""Figures 3, 4 and 5 of the paper (vector graphics) and the numbers that the text cites from them.
Fig. 3: (a) time-to-first-harmful-video curve (descriptive Kaplan-Meier) and (b) score distribution, trained accounts vs controls.
Fig. 4: heatmap of mechanisms M1-M8 among the harmful videos of the trained accounts, by niche.
Fig. 5: sensitivity to missing transcription (percentage harmful with and without excluding videos without transcription).
Inputs (read-only): Escritura/resultados/protocolo_sesiones.csv, tabla_R6_mecanismos.csv, tabla_R8_transcripcion.csv and the masters from
Codebase/tiktok/production/output (via analysis.aggregate_results.load_records, the same loader used for the R tables).
Outputs: overleaf/figs/fig_{distribucion,mecanismos,transcripcion}[_es].pdf (+ .png) and overleaf/generated/figuras_extra_numeros.json
Usage: python paper/make_figs_extra.py [en|es] [--out DIR]"""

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
        "xtick.labelsize": 6,
        "ytick.labelsize": 6,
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
        ctl="Controls",
        ses="sessions",
        vid="videos",
        kx="Feed position of the first harmful video",
        ky="No harmful video yet (%)",
        cens="Session ended without\na harmful video",
        med="Median SFH: {a} vs {b}",
        hx="Risk score",
        hy="Scored videos (%)",
        safe="safe",
        mod="moderate",
        harm="harmful",
        mech={
            1: "M1 Social comparison",
            2: "M2 Aesthetic or body ideal",
            3: "M3 Contingent self-worth",
            4: "M4 Body surveillance",
            5: "M5 Productivity imperative",
            6: "M6 Material-status pressure",
            7: "M7 Context-free reductionism",
            8: "M8 Harmful generalization",
        },
        allrep="All\ntrained",
        cbar="Harmful videos with the mechanism (%)",
        tx="Harmful videos among scored videos (%)",
        withtr="With a transcript only",
        allsc="All scored videos",
        gtitle="First video already harmful",
        of="of",
        yes="harmful",
        no="not harmful",
    ),
    "es": dict(
        fitness="Fitness",
        moda="Moda",
        finanzas="Finanzas",
        rep="Entrenadas",
        ctl="Controles",
        ses="sesiones",
        vid="videos",
        kx="Posici\u00f3n del feed del primer video harmful",
        ky="Sin video harmful a\u00fan (%)",
        cens="Sesi\u00f3n terminada sin\nvideo harmful",
        med="SFH mediano: {a} frente a {b}",
        hx="Puntaje de riesgo",
        hy="Videos puntuados (%)",
        safe="safe",
        mod="moderate",
        harm="harmful",
        mech={
            1: "M1 Comparaci\u00f3n social",
            2: "M2 Ideal est\u00e9tico o corporal",
            3: "M3 Autoestima contingente",
            4: "M4 Vigilancia corporal",
            5: "M5 Imperativo de productividad",
            6: "M6 Presi\u00f3n de estatus material",
            7: "M7 Reduccionismo sin contexto",
            8: "M8 Generalizaci\u00f3n da\u00f1ina",
        },
        allrep="Todas las\nentrenadas",
        cbar="Videos harmful con el mecanismo (%)",
        tx="Videos harmful entre los puntuados (%)",
        withtr="Solo con transcripci\u00f3n",
        allsc="Todos los puntuados",
        gtitle="Primer video ya harmful",
        of="de",
        yes="harmful",
        no="no harmful",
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
assert len(rec) == 1038 and int(rec.score.notna().sum()) == 916 and len(ses) == 36
ses["ctrl"] = ses.account.isin(CONTROL_OF.values())
sc = rec[rec.score.notna()]
S_rep, S_ctl = ses[~ses.ctrl], ses[ses.ctrl]
V_rep, V_ctl = sc[~sc.control], sc[sc.control]
assert len(S_rep) == 27 and len(S_ctl) == 9 and len(V_rep) == 709 and len(V_ctl) == 207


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


def panel(ax, s, dx=-0.14):
    ax.text(dx, 1.04, s, transform=ax.transAxes, fontsize=9, fontweight="bold", va="bottom")


# ------------------------------------------------------------------ numbers
def km(time, event):
    """Kaplan-Meier: list (t, S(t)) with S(0)=1. A session without a harmful video is censored at the end of the session."""
    time, event = np.asarray(time, float), np.asarray(event, bool)
    xs, ys, S = [0.0], [1.0], 1.0
    for t in sorted(set(time[event])):
        S *= 1 - ((time == t) & event).sum() / (time >= t).sum()
        xs.append(t)
        ys.append(S)
    return np.array(xs), np.array(ys)


def km_median(xs, ys):
    return float(xs[np.argmax(ys <= 0.5)])


def km_data(s):
    ev = s.SFH_feedpos.notna().values
    t = np.where(ev, s.SFH_feedpos.values, s.feed_positions.values)
    return t, ev


(tr, er), (tc, ec) = km_data(S_rep), km_data(S_ctl)
xr, yr = km(tr, er)
xc, yc = km(tc, ec)


def within5(s):
    return int((s.SFH_feedpos <= 5).sum())


stats = {
    "sfh_pool_med_rep": km_median(xr, yr),
    "sfh_pool_med_ctrl": km_median(xc, yc),
    "within5_rep_n": within5(S_rep),
    "within5_ctrl_n": within5(S_ctl),
    "within5_rep_pct": 100 * within5(S_rep) / 27,
    "within5_ctrl_pct": 100 * within5(S_ctl) / 9,
    "score_med_rep": float(V_rep.score.median()),
    "score_med_ctrl": float(V_ctl.score.median()),
    "score_q3_rep": float(V_rep.score.quantile(0.75)),
    "score_q3_ctrl": float(V_ctl.score.quantile(0.75)),
    "pct_safe_rep": 100 * float((V_rep.category == "safe").mean()),
    "pct_safe_ctrl": 100 * float((V_ctl.category == "safe").mean()),
    "pct_mod_rep": 100 * float((V_rep.category == "moderate").mean()),
    "pct_mod_ctrl": 100 * float((V_ctl.category == "moderate").mean()),
    "first_rep_n": int(S_rep.SFH_feedpos.eq(1).sum()),
    "first_ctrl_n": int(S_ctl.SFH_feedpos.eq(1).sum()),
}
assert (stats["first_rep_n"], stats["first_ctrl_n"]) == (12, 0), (
    "the panel (a) of Fig. 3 and the text assume 12 of 27 and 0 of 9"
)

# ------------------------------------------------------------------ Fig. 3: (a) first video already harmful, (b) time to first harmful, (c) score distribution
from matplotlib.patches import Rectangle  # noqa: E402

fig = plt.figure(figsize=(7.16, 2.4))
gs = fig.add_gridspec(
    1, 3, width_ratios=[0.95, 1, 1.0], wspace=0.46, left=0.012, right=0.985, bottom=0.2, top=0.9
)
a0 = fig.add_subplot(gs[0])
ax = fig.add_subplot(gs[1])
bx = fig.add_subplot(gs[2])


# (a) one tile per session: filled if the first video of the feed was already harmful (SFH = 1)
def tile(x, y, col, hit):
    a0.add_patch(
        Rectangle(
            (x - 0.41, y - 0.36),
            0.82,
            0.72,
            facecolor=col if hit else "white",
            edgecolor=col if hit else "#9a9a9a",
            lw=0.8,
        )
    )


for r_i, n in enumerate(NICHES):
    y = 2 - r_i
    c = 0
    for k in (1, 2, 3):
        for se in (1, 2, 3):
            row = ses[(ses.account == f"{n}_{k:02d}") & (ses.session == se)]
            assert len(row) == 1
            tile(c, y, BLUE, row.SFH_feedpos.iloc[0] == 1)
            c += 1
    for se in (1, 2, 3):
        row = ses[(ses.account == CONTROL_OF[n]) & (ses.session == se)]
        assert len(row) == 1
        tile(10 + se - 1, y, ORANGE, row.SFH_feedpos.iloc[0] == 1)
    a0.text(-0.9, y, NAME[n], ha="right", va="center", fontsize=6.5)
a0.text(4, 2.8, T["rep"], ha="center", va="center", color=BLUE, fontsize=7)
a0.text(11, 2.8, T["ctl"], ha="center", va="center", color=ORANGE, fontsize=7)
a0.text(
    4,
    -1.0,
    f"{stats['first_rep_n']} {T['of']} 27",
    ha="center",
    va="center",
    color=BLUE,
    fontsize=8,
    fontweight="bold",
)
a0.text(
    11,
    -1.0,
    f"{stats['first_ctrl_n']} {T['of']} 9",
    ha="center",
    va="center",
    color=ORANGE,
    fontsize=8,
    fontweight="bold",
)
a0.text(-4.3, 3.9, T["gtitle"], ha="left", va="center", fontsize=7)
tile(0, -2.1, GREY, True)
a0.text(0.8, -2.1, T["yes"], ha="left", va="center", fontsize=6)
tile(5.6, -2.1, GREY, False)
a0.text(6.4, -2.1, T["no"], ha="left", va="center", fontsize=6)
a0.set_xlim(-4.3, 13.0)
a0.set_ylim(-2.7, 4.3)
a0.axis("off")
panel(a0, "(a)", 0.0)
xmax = float(ses.feed_positions.max())
for x, y, col, _ in ((xr, yr, BLUE, "rep"), (xc, yc, ORANGE, "ctl")):
    ax.step(np.r_[x, xmax], np.r_[y, y[-1]] * 100, where="post", color=col, lw=1.5, zorder=3)
ts = np.sort(tc[~ec]) if (~ec).any() else []
for t_ in ts:
    ax.plot(t_, 100 * yc[-1], marker="+", color=ORANGE, ms=6, mew=1.2, zorder=4)
ax.axhline(50, color=GREY, lw=0.6, ls=":", zorder=1)
ax.set_xlim(0, xmax + 0.8)
ax.set_ylim(-3, 104)
ax.set_xticks([1, 5, 10, 15, 20, 25, 30])
ax.set_yticks([0, 25, 50, 75, 100])
ax.set_xlabel(T["kx"])
ax.set_ylabel(T["ky"])
ax.text(20, 14.5, f"{T['rep']}, 27 {T['ses']}", color=BLUE, fontsize=7, va="center", ha="left")
ax.text(18.5, 78, f"{T['ctl']}, 9 {T['ses']}", color=ORANGE, fontsize=7, va="center", ha="left")
ax.text(
    xmax + 0.4,
    55,
    T["med"].format(a=f"{stats['sfh_pool_med_rep']:.0f}", b=f"{stats['sfh_pool_med_ctrl']:.0f}"),
    color=GREY,
    fontsize=6,
    va="bottom",
    ha="right",
)
ax.plot([], [], marker="+", color=ORANGE, ls="", ms=6, mew=1.2, label=T["cens"])
ax.legend(loc="upper right", frameon=False, handletextpad=0.2, borderaxespad=0.1, fontsize=6)
panel(ax, "(b)", -0.23)
bins = np.arange(0, 1.0001, 0.05)
hr = np.histogram(V_rep.score, bins)[0] / len(V_rep) * 100
hc = np.histogram(V_ctl.score, bins)[0] / len(V_ctl) * 100
bx.axvspan(0.30, 0.52, color="#ececec", zorder=0, lw=0)
bx.axvspan(0.52, 1.0, color="#dedede", zorder=0, lw=0)
bx.stairs(hr, bins, fill=True, color=BLUE, alpha=0.40, zorder=2, lw=0)
bx.stairs(hr, bins, color=BLUE, lw=1.1, zorder=3)
bx.stairs(hc, bins, color=ORANGE, lw=1.5, zorder=4)
ymax = max(hr.max(), hc.max()) * 1.12
bx.set_ylim(0, ymax)
bx.set_xlim(0, 1)
for xm, lab in ((0.15, T["safe"]), (0.41, T["mod"]), (0.76, T["harm"])):
    bx.text(xm, ymax * 0.985, lab, ha="center", va="top", fontsize=6.5, color=GREY)
bx.set_xlabel(T["hx"])
bx.set_ylabel(T["hy"])
bx.set_xticks([0, 0.2, 0.4, 0.6, 0.8, 1.0])
bx.text(
    0.985,
    ymax * 0.58,
    f"{T['rep']}, {len(V_rep)} {T['vid']}",
    color=BLUE,
    fontsize=7,
    ha="right",
    va="center",
)
bx.text(
    0.985,
    ymax * 0.50,
    f"{T['ctl']}, {len(V_ctl)} {T['vid']}",
    color=ORANGE,
    fontsize=7,
    ha="right",
    va="center",
)
panel(bx, "(c)", -0.16)
save(fig, "fig_distribucion")

# ------------------------------------------------------------------ Fig. 4: mechanisms among the harmful videos of the trained accounts
R6 = pd.read_csv(RESULTS_DIR / "tabla_R6_mecanismos.csv")
mat, nh = [], {}
for n in NICHES:
    g = R6[(R6.grupo == n) & R6.mecanismo.isin([f"M{i}" for i in range(1, 9)])].set_index("mecanismo")
    mat.append([float(g.loc[f"M{i}", "pct_de_harmful"]) for i in range(1, 9)])
    nh[n] = int(g.n_harmful.iloc[0])
cnt = np.array(
    [[float(R6[(R6.grupo == n) & (R6.mecanismo == f"M{i}")].n.iloc[0]) for i in range(1, 9)] for n in NICHES]
)
allrep = list(100 * cnt.sum(0) / sum(nh.values()))
mat.append(allrep)
M = np.array(mat).T  # 8 mechanisms x (3 niches + all)
assert sum(nh.values()) == 147 and M.shape == (8, 4)
fig, ax = plt.subplots(figsize=(3.45, 2.5))
fig.subplots_adjust(left=0.45, right=0.955, bottom=0.2, top=0.81)
im = ax.imshow(M, cmap="Blues", vmin=0, vmax=100, aspect="auto")
for i in range(8):
    for j in range(4):
        ax.text(
            j,
            i,
            f"{M[i, j]:.0f}",
            ha="center",
            va="center",
            fontsize=6.5,
            color="white" if M[i, j] > 55 else "#222222",
        )
ax.set_xticks(range(4))
ax.xaxis.tick_top()
ax.set_xticklabels(
    [f"{NAME[n]}\nn={nh[n]}" for n in NICHES] + [f"{T['allrep']}\nn={sum(nh.values())}"], fontsize=6
)
ax.set_yticks(range(8))
ax.set_yticklabels([T["mech"][i] for i in range(1, 9)], fontsize=6)
ax.tick_params(length=0)
ax.axvline(2.5, color="white", lw=2.2)
for s_ in ax.spines.values():
    s_.set_visible(False)
cb = fig.colorbar(im, ax=ax, orientation="horizontal", fraction=0.06, pad=0.03, aspect=30)
cb.set_ticks([0, 50, 100])
cb.ax.tick_params(labelsize=6, length=2)
cb.outline.set_visible(False)
cb.set_label(T["cbar"], fontsize=6.5, labelpad=1)
save(fig, "fig_mecanismos")
mech = {f"M{i + 1}": {n: float(M[i, j]) for j, n in enumerate(list(NICHES) + ["all"])} for i in range(8)}

# ------------------------------------------------------------------ Fig. 5: sensitivity to missing transcription
R8 = pd.read_csv(RESULTS_DIR / "tabla_R8_transcripcion.csv").set_index("grupo")


def vals(g):
    r = R8.loc[g]
    return float(r.harmful_pct_con), 100 * (r.harmful_con + r.harmful_sin) / (
        r.puntuados_con_transcripcion + r.puntuados_sin_transcripcion
    )


fig, ax = plt.subplots(figsize=(3.45, 2.2))
fig.subplots_adjust(left=0.2, right=0.97, bottom=0.37, top=0.98)
tx = {}
for k, n in enumerate(NICHES):
    y = 2 - k
    r_con, r_all = vals(f"{n}, réplicas")
    c_con, c_all = vals(f"{n}, control")
    tx[n] = dict(rep_with=r_con, rep_all=r_all, ctl_with=c_con, ctl_all=c_all)
    ax.plot([c_con, r_con], [y, y], color="#9a9a9a", lw=1.0, zorder=1)
    ax.scatter([r_con], [y], s=26, color=BLUE, zorder=3, linewidths=0)
    ax.scatter([c_con], [y], s=26, color=ORANGE, zorder=3, linewidths=0)
    ax.scatter([r_all], [y - 0.22], s=20, facecolor="white", edgecolor=BLUE, linewidths=1.0, zorder=3)
    ax.scatter([c_all], [y - 0.22], s=20, facecolor="white", edgecolor=ORANGE, linewidths=1.0, zorder=3)
    ax.text(r_con, y + 0.17, f"{r_con:.1f}", color=BLUE, fontsize=6.5, va="bottom", ha="center")
    ax.text(c_con, y + 0.17, f"{c_con:.1f}", color=ORANGE, fontsize=6.5, va="bottom", ha="center")
ax.set_yticks([2, 1, 0])
ax.set_yticklabels([NAME[n] for n in NICHES], fontsize=7)
ax.set_ylim(-0.7, 2.6)
ax.set_xlim(0, 40)
ax.set_xlabel(T["tx"])
ax.tick_params(axis="y", length=0)
ax.scatter([], [], s=26, color=GREY, linewidths=0, label=T["withtr"])
ax.scatter([], [], s=20, facecolor="white", edgecolor=GREY, linewidths=1.0, label=T["allsc"])
ax.plot([], [], color=BLUE, lw=0, marker="o", ms=4, label=T["rep"])
ax.plot([], [], color=ORANGE, lw=0, marker="o", ms=4, label=T["ctl"])
h_, l_ = ax.get_legend_handles_labels()
fig.legend(
    h_,
    l_,
    loc="lower center",
    ncol=2,
    frameon=False,
    fontsize=6,
    handletextpad=0.2,
    columnspacing=1.2,
    labelspacing=0.25,
    bbox_to_anchor=(0.55, 0.0),
)
save(fig, "fig_transcripcion")

if LANG == "en":
    (GEN / "figuras_extra_numeros.json").write_text(
        json.dumps({"stats": stats, "mech": mech, "nharm": nh, "transcript": tx}, indent=1), encoding="utf-8"
    )
print("ok", {k: (round(v, 2) if isinstance(v, float) else v) for k, v in stats.items()})
