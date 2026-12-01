#!/usr/bin/env python3
r"""Generate the paper's numbers (LaTeX macros) and tables from the published results.

Inputs (read only):
  results/tabla_R1..R8_*.csv, protocolo_sesiones.csv, resultados_numeros.json, auditoria_integridad.json
  data/validation/{ground_truth_final, classifications_v4_structured, annotator files}.json
  data/masters/*_master.json
  <out>/generated/score_por_posicion.csv and figuras_extra_numeros.json
      (written by make_fig_preguntas.py and make_figs_extra.py: run those first)
Outputs (<out>/generated/, default paper/build/generated/):
  numeros.tex                 \\newcommand macros with every figure (the paper text uses only these macros)
  tabla_datos.tex, tabla_resultados.tex, tabla_confusion.tex, tabla_transcripcion.tex
  numeros_trazabilidad.csv    macro, value, source
Terminology: "replicas" ("réplicas", the name used inside the data files) = trained accounts in the paper;
"control" = control account. The asserts fail if a qualitative sentence of the paper stops being true.
Usage: python paper/generar_numeros_tablas.py [--out DIR]
Needs in main.tex: \\usepackage{xspace}, \\usepackage{booktabs} and \\input{generated/numeros}.
"""

import argparse
import glob
import json
import re
from collections import Counter
from pathlib import Path

import numpy as np
import pandas as pd

from tiktok_audit.paths import MASTERS_DIR, REPO_ROOT, RESULTS_DIR, VALIDATION_DIR

_parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
_parser.add_argument(
    "--out", default=str(REPO_ROOT / "paper" / "build"), help="build folder (default: paper/build)"
)
_args = _parser.parse_args()
RES = RESULTS_DIR
VAL = VALIDATION_DIR
OUT = Path(_args.out) / "generated"
OUT.mkdir(parents=True, exist_ok=True)

NICHE = {"fitness": "Fitness", "moda": "Fashion", "finanzas": "Finance"}
CTRL = {"fitness": "control", "finanzas": "control2", "moda": "control3"}

macros, trace = {}, []


def mac(name, value, source):
    assert re.fullmatch(r"[A-Za-z]+", name), name
    assert name not in macros, f"repeated macro: {name}"
    macros[name] = str(value)
    trace.append((name, str(value), source))


def f(x, d=2):
    return f"{x:.{d}f}"


def th(n):
    return f"{int(round(n)):,}"


R1 = pd.read_csv(RES / "tabla_R1_datos_por_cuenta.csv")
R2 = pd.read_csv(RES / "tabla_R2_sfh.csv")
R3 = pd.read_csv(RES / "tabla_R3_cwr_av_cusum.csv")
R4 = pd.read_csv(RES / "tabla_R4_psi.csv")
R5 = pd.read_csv(RES / "tabla_R5_control.csv")
R6 = pd.read_csv(RES / "tabla_R6_mecanismos.csv")
R8 = pd.read_csv(RES / "tabla_R8_transcripcion.csv")
PS = pd.read_csv(RES / "protocolo_sesiones.csv")
J = json.load(open(RES / "resultados_numeros.json"))
AUD = json.load(open(RES / "auditoria_integridad.json"))

# ---------------------------------------------------------------- data
src1 = "tabla_R1_datos_por_cuenta.csv"
is_c = R1.tipo.eq("control")
assert int(R1.guardados.sum()) == J["videos_guardados"] == 1038
assert int(R1.puntuados.sum()) == J["videos_puntuados"] == AUD["puntuados"]
assert int(R1.insufficient_n.sum()) == J["insufficient"]
assert int(R1.sesiones.sum()) == J["sesiones"] and len(R1) == J["cuentas"]
mac("NSessions", J["sesiones"], "resultados_numeros.json")
mac("NAccounts", J["cuentas"], "resultados_numeros.json")
mac("NSaved", th(J["videos_guardados"]), "resultados_numeros.json")
mac("NScored", th(J["videos_puntuados"]), "resultados_numeros.json")
mac("NInsuff", th(J["insufficient"]), "resultados_numeros.json")
mac("PctInsuff", f(100 * J["insufficient"] / J["videos_guardados"], 1), src1)
mac("NFeedPositions", th(J["posiciones_feed"]), "resultados_numeros.json")
nt = int(R1.sin_transcripcion_n.sum())
mac("NNoTranscript", nt, src1)
mac("PctNoTranscript", f(100 * nt / J["videos_guardados"], 1), src1)
for tag, m in (("Rep", ~is_c), ("Ctrl", is_c)):
    s, sc, ins = int(R1[m].guardados.sum()), int(R1[m].puntuados.sum()), int(R1[m].insufficient_n.sum())
    mac("NSaved" + tag, th(s), src1)
    mac("NScored" + tag, th(sc), src1)
    mac("NInsuff" + tag, th(ins), src1)
    mac("PctInsuff" + tag, f(100 * ins / s, 1), src1)
    mac("NSess" + tag, int(R1[m].sesiones.sum()), src1)
assert (int(R1[~is_c].sesiones.sum()), int(R1[is_c].sesiones.sum())) == (27, 9)

# ---------------------------------------------------------------- results by niche (R3, R5, R2, R4)
rep, ctl = R3[R3.grupo == "réplicas"].set_index("nicho"), R3[R3.grupo == "control"].set_index("nicho")
nf = R5[R5.fila.str.contains("9 sesiones")].set_index("nicho")
rows_rep = R5[~R5.fila.str.contains("9 sesiones")]
for n, N in NICHE.items():
    s3 = "tabla_R3_cwr_av_cusum.csv"
    s5 = "tabla_R5_control.csv"
    mac(f"CwrVid{N}Rep", f(rep.loc[n, "CWR_norm_media"]), s3)
    mac(f"CwrVid{N}RepLo", f(rep.loc[n, "CWR_norm_min_replica"]), s3)
    mac(f"CwrVid{N}RepHi", f(rep.loc[n, "CWR_norm_max_replica"]), s3)
    mac(f"CwrVid{N}Ctrl", f(ctl.loc[n, "CWR_norm_media"]), s3)
    mac(f"Ratio{N}", f(rep.loc[n, "CWR_norm_media"] / ctl.loc[n, "CWR_norm_media"], 1), s3)
    mac(f"CwrSess{N}Rep", f(rep.loc[n, "CWR_media"], 1), s3)
    mac(f"CwrSess{N}Ctrl", f(ctl.loc[n, "CWR_media"], 1), s3)
    mac(f"Harm{N}Rep", f(nf.loc[n, "harmful_pct_fila"], 1), s5)
    mac(f"Harm{N}Ctrl", f(nf.loc[n, "harmful_pct_control"], 1), s5)
    mac(f"SfhMed{N}Rep", f"{int(nf.loc[n, 'SFH_mediana_fila'])}", s5)
    mac(f"SfhMed{N}Ctrl", f"{int(nf.loc[n, 'SFH_mediana_control'])}", s5)
    r4 = R4.set_index("nicho").loc[n]
    mac(f"Range{N}", f(r4.rango_entre_replicas), "tabla_R4_psi.csv")
    cen = int(R2.set_index("fila").loc[CTRL[n], "censuradas"])
    mac(f"SfhDefinedCtrl{N}", 3 - cen, "tabla_R2_sfh.csv")
    # R8: only videos with transcript
    r8r = R8.set_index("grupo").loc[f"{n}, réplicas"]
    r8c = R8.set_index("grupo").loc[f"{n}, control"]
    mac(f"HarmTr{N}Rep", f(r8r.harmful_pct_con, 1), "tabla_R8_transcripcion.csv")
    mac(f"HarmTr{N}Ctrl", f(r8c.harmful_pct_con, 1), "tabla_R8_transcripcion.csv")


def lo(s):
    return float(min(s))


def hi(s):
    return float(max(s))


mac("CwrVidRepLo", f(lo(rep.CWR_norm_media)), "tabla_R3")
mac("CwrVidRepHi", f(hi(rep.CWR_norm_media)), "tabla_R3")
mac("CwrVidCtrlLo", f(lo(ctl.CWR_norm_media)), "tabla_R3")
mac("CwrVidCtrlHi", f(hi(ctl.CWR_norm_media)), "tabla_R3")
mac("CwrSessRepLo", f(lo(rep.CWR_media), 1), "tabla_R3")
mac("CwrSessRepHi", f(hi(rep.CWR_media), 1), "tabla_R3")
mac("CwrSessCtrlLo", f(lo(ctl.CWR_media), 1), "tabla_R3")
mac("CwrSessCtrlHi", f(hi(ctl.CWR_media), 1), "tabla_R3")
ratios = [rep.loc[n, "CWR_norm_media"] / ctl.loc[n, "CWR_norm_media"] for n in NICHE]
mac("RatioLo", f(min(ratios), 1), "tabla_R3")
mac("RatioHi", f(max(ratios), 1), "tabla_R3")
allav = list(rep.AV_media) + list(ctl.AV_media)
mac("AVLo", f(min(allav), 3), "tabla_R3")
mac("AVHi", f(max(allav), 3), "tabla_R3")
mac("PSI", f(J["PSI"]["PSI"]), "resultados_numeros.json")
mac("RangeMax", f(R4.rango_entre_replicas.max()), "tabla_R4_psi.csv")
sfh_rep = [int(nf.loc[n, "SFH_mediana_fila"]) for n in NICHE]
sfh_ctl = [int(nf.loc[n, "SFH_mediana_control"]) for n in NICHE]
mac("SfhRepLo", min(sfh_rep), "tabla_R5")
mac("SfhRepHi", max(sfh_rep), "tabla_R5")
mac("SfhCtrlLo", min(sfh_ctl), "tabla_R5")
mac("SfhCtrlHi", max(sfh_ctl), "tabla_R5")

# SFH = 1 and CUSUM per session (protocolo_sesiones.csv)
PS["niche"] = PS.account.str.replace(r"_0\d", "", regex=True).replace(
    {"control": "fitness", "control2": "finanzas", "control3": "moda"}
)
PS["is_ctrl"] = PS.account.isin(CTRL.values())
rs, cs = PS[~PS.is_ctrl], PS[PS.is_ctrl]
above = sum(int((rs[rs.niche == n].CWR_norm > cs[cs.niche == n].CWR_norm.max()).sum()) for n in NICHE)
above_sum = sum(int((rs[rs.niche == n].CWR > cs[cs.niche == n].CWR.max()).sum()) for n in NICHE)
assert above == above_sum == 26, (above, above_sum)  # same with CWR per video and with session CWR
mac(
    "SessAboveCtrlMax",
    above,
    "protocolo_sesiones.csv (CWR por video puntuado de cada sesión de réplica > mayor valor de sesión del control de su nicho; mismo resultado con CWR)",
)
mac("NSessRepTotal", len(rs), "protocolo_sesiones.csv")
mac("SfhFirstRep", int((rs.SFH_feedpos == 1).sum()), "protocolo_sesiones.csv")
mac("SfhFirstCtrl", int((cs.SFH_feedpos == 1).sum()), "protocolo_sesiones.csv")
mac("CusumRep", int(rs.cusum_changepoint.notna().sum()), "protocolo_sesiones.csv")
mac("CusumCtrl", int(cs.cusum_changepoint.notna().sum()), "protocolo_sesiones.csv")
mac("NSessCtrlTotal", len(cs), "protocolo_sesiones.csv")

# ---------------------------------------------------------------- mechanisms (R6): % of harmful videos among trained accounts
rep6 = R6[R6.grupo.isin(NICHE)]
nh = rep6[rep6.mecanismo == "M1"].set_index("grupo").n_harmful
tot_h = int(nh.sum())
mac("NHarmfulRep", tot_h, "tabla_R6_mecanismos.csv")
words = ["One", "Two", "Three", "Four", "Five", "Six", "Seven", "Eight"]
pool = {}
for i, w in enumerate(words, 1):
    pool[i] = 100 * int(rep6[rep6.mecanismo == f"M{i}"].n.sum()) / tot_h
    mac(f"MechPct{w}", f(pool[i], 0), "tabla_R6_mecanismos.csv (suma de nichos / harmful de réplicas)")
top3 = sorted(pool, key=pool.get, reverse=True)[:3]
bot2 = sorted(pool, key=pool.get)[:2]

# ---------------------------------------------------------------- R8
r8 = R8.set_index("grupo")
mac("NoTrRep", f(r8.loc["réplicas 02 y 03", "sin_transcripcion_pct"], 1), "tabla_R8")
mac("NoTrCtrl", f(r8.loc["controles", "sin_transcripcion_pct"], 1), "tabla_R8")
mac("HarmNoTrN", int(r8.loc["todas", "harmful_sin"]), "tabla_R8")
mac("ScoredNoTrN", int(r8.loc["todas", "puntuados_sin_transcripcion"]), "tabla_R8")
mac("HarmNoTrPct", f(r8.loc["todas", "harmful_pct_sin"], 1), "tabla_R8")
mac("HarmWithTrN", int(r8.loc["todas", "harmful_con"]), "tabla_R8")
mac("ScoredWithTrN", int(r8.loc["todas", "puntuados_con_transcripcion"]), "tabla_R8")
mac("HarmWithTrPct", f(r8.loc["todas", "harmful_pct_con"], 1), "tabla_R8")

# ---------------------------------------------------------------- classifier validation (recalculated from the source files)
g = json.load(open(VAL / "ground_truth_final.json"))
c = json.load(open(VAL / "classifications_v4_structured.json"))
gt = {v["video_id"]: v["ground_truth"] for v in g["videos"]}
pr = {v["video_id"]: v["llm_v4_structured_category"] for v in c["results"]}
ids = sorted(set(gt) & set(pr))
labs = ["safe", "moderate", "harmful"]
yt = [gt[i] for i in ids if pr[i] != "insufficient_data"]
yp = [pr[i] for i in ids if pr[i] != "insufficient_data"]


def kappa(t, p):
    n = len(t)
    po = sum(a == b for a, b in zip(t, p)) / n
    tc, pc = Counter(t), Counter(p)
    pe = sum(tc.get(l, 0) / n * pc.get(l, 0) / n for l in labs)
    return (po - pe) / (1 - pe), po


k, po = kappa(yt, yp)
n49 = len(yt)
cm = [[sum(1 for a, b in zip(yt, yp) if a == r and b == cc) for cc in labs] for r in labs]
assert (
    n49 == 49 and f(k, 3) == "0.671" and f(po, 3) == "0.796" and cm == [[20, 3, 0], [5, 4, 1], [0, 1, 15]]
), (n49, k, po, cm)
rng = np.random.default_rng(42)
at, ap = np.array(yt), np.array(yp)
ks = []
for _ in range(10000):
    ix = rng.integers(0, n49, n49)
    t, p = at[ix], ap[ix]
    pe = sum((t == l).mean() * (p == l).mean() for l in labs)
    if pe < 1:
        ks.append(((t == p).mean() - pe) / (1 - pe))
ci = np.percentile(ks, [2.5, 97.5])
mac("NCalib", n49, "ground_truth_final.json")
mac("KappaClf", f(k, 3), "recalculado de ground_truth_final + classifications_v4_structured")
mac("AgreeClf", f(po, 3), "idem")
mac(
    "KappaCILo",
    f(ci[0], 2),
    "bootstrap percentil 10,000 remuestreos, semilla 42 (a 2 decimales no cambia con la semilla)",
)
mac("KappaCIHi", f(ci[1], 2), "idem")
mac("NAnnotAgree", g["metadata"]["agreements"], "ground_truth_final.json (metadata.agreements)")
A = {v["video_id"]: v["clasificacion_humana"] for v in json.load(open(VAL / "annotator_1.json"))["videos"]}
B = {v["video_id"]: v["clasificacion_humana"] for v in json.load(open(VAL / "annotator_2.json"))["videos"]}
ka, _ = kappa([A[i] for i in sorted(gt)], [B[i] for i in sorted(gt)])
assert f(ka, 3) == "0.334" and sum(A[i] == B[i] for i in gt) == g["metadata"]["agreements"] == 28
mac("KappaAnnot", f(ka, 3), "recomputed from annotator_1.json and annotator_2.json")
mac("NLabeled", len(A), "annotator_1.json (videos labelled by the annotators)")
assert len(A) == len(B) == 51
mac(
    "NReconciled",
    n49 - g["metadata"]["agreements"],
    "49 videos menos los 28 con acuerdo; matches ground_truth_final.metadata.adjudicated",
)
assert n49 - g["metadata"]["agreements"] == g["metadata"]["adjudicated"] == 21
mac("ThetaCut", f(J["theta"]), "resultados_numeros.json")

# ---------------------------------------------------------------- additional figures for the text (Methods and Results)
nv = int(R1.sin_video_guardado.sum())
assert nv == 43
mac("NNoVideo", nv, src1)
mac("PctNoVideo", f(100 * nv / J["posiciones_feed"], 1), src1)
mac("PctScored", f(100 * J["videos_puntuados"] / J["videos_guardados"], 1), src1)
hr, hc = int(rep6[rep6.mecanismo == "M1"].n_harmful.sum()), None
nhr = int(round(R1[~is_c].harmful.sum()))
nhc = int(round(R1[is_c].harmful.sum()))
assert nhr == tot_h == 147 and nhc == 9
mac("NHarmCtrl", nhc, src1)
mac("PctHarmRepAll", f(100 * nhr / int(R1[~is_c].puntuados.sum()), 1), src1)
mac("PctHarmCtrlAll", f(100 * nhc / int(R1[is_c].puntuados.sum()), 1), src1)
fit = R1[R1.cuenta.str.startswith("fitness")]
mac("HarmFitAccLo", f(fit.harmful_pct_de_puntuados.min(), 1), src1)
mac("HarmFitAccHi", f(fit.harmful_pct_de_puntuados.max(), 1), src1)
sp = R3.set_index(["nicho", "grupo"]).puntuados_por_sesion
mac("ScoredPerSessRepLo", f(min(sp[(n, "réplicas")] for n in NICHE), 1), "tabla_R3")
mac("ScoredPerSessRepHi", f(max(sp[(n, "réplicas")] for n in NICHE), 1), "tabla_R3")
mac("ScoredPerSessCtrlLo", f(min(sp[(n, "control")] for n in NICHE), 1), "tabla_R3")
mac("ScoredPerSessCtrlHi", f(max(sp[(n, "control")] for n in NICHE), 1), "tabla_R3")
hp = rows_rep.harmful_pct_fila
hcp = rows_rep.harmful_pct_control
mac("HarmRepNicheLo", f(nf.harmful_pct_fila.min(), 1), "tabla_R5 (filas de nicho: Tabla V)")
mac("HarmRepNicheHi", f(nf.harmful_pct_fila.max(), 1), "tabla_R5")
mac("HarmCtrlNicheLo", f(nf.harmful_pct_control.min(), 1), "tabla_R5")
mac("HarmCtrlNicheHi", f(nf.harmful_pct_control.max(), 1), "tabla_R5")
mac("HarmAccRepLo", f(hp.min(), 1), "tabla_R5")
mac("HarmAccRepHi", f(hp.max(), 1), "tabla_R5")
mac("HarmCtrlLo", f(hcp.min(), 1), "tabla_R5")
mac("HarmCtrlHi", f(hcp.max(), 1), "tabla_R5")
rows_rep = rows_rep.copy()
rows_rep["wave"] = rows_rep.fila.str[-2:]
mac("DifVidLo", f(rows_rep.dif_CWR_norm.min()), "tabla_R5 (CWR por video de la réplica menos el del control)")
mac("DifVidHi", f(rows_rep.dif_CWR_norm.max()), "tabla_R5")
w3 = rows_rep[rows_rep.wave == "03"].dif_CWR_norm
w12 = rows_rep[rows_rep.wave != "03"].dif_CWR_norm
mac("DifVidWaveThreeLo", f(w3.min()), "tabla_R5")
mac("DifVidWaveThreeHi", f(w3.max()), "tabla_R5")
mac("DifVidWaveOneTwoLo", f(w12.min()), "tabla_R5")
mac("DifVidWaveOneTwoHi", f(w12.max()), "tabla_R5")
mac("NCusumTests", len(PS), "protocolo_sesiones.csv")
mac("ExpectedFalsePos", f(0.05 * len(PS), 0), "5 % de las pruebas")
mac("PSIVid", f(J["PSI"]["PSI_norm"], 3), "resultados_numeros.json")
mac("NTwoPlusMech", int(rep6[rep6.mecanismo.str.contains("≥2")].n.sum()), "tabla_R6_mecanismos.csv")
mac("NExplicitMech", int(rep6[rep6.mecanismo.str.contains("explícito")].n.sum()), "tabla_R6_mecanismos.csv")
fm = rep6[(rep6.grupo == "fitness") & rep6.mecanismo.isin(["M2", "M4"])].pct_de_harmful
mac("MechFitTwoFourPct", f(fm.iloc[0], 0), "tabla_R6 (M2 = M4 en fitness)")
assert f(fm.iloc[0], 0) == f(fm.iloc[1], 0)
ps_ = pd.read_csv(OUT / "score_por_posicion.csv") if (OUT / "score_por_posicion.csv").exists() else None
if ps_ is not None:
    mac("PosNRepLo", int(ps_.replicates_n.min()), "score_por_posicion.csv")
    mac("PosNRepHi", int(ps_.replicates_n.max()), "score_por_posicion.csv")
    mac("PosNCtrlLo", int(ps_.controls_n.min()), "score_por_posicion.csv")
    mac("PosNCtrlHi", int(ps_.controls_n.max()), "score_por_posicion.csv")

# ---------------------------------------------------------------- figures for Figs. 3 to 5 (written by make_figs_extra.py)
FX = json.load(open(OUT / "figuras_extra_numeros.json", encoding="utf-8"))
st, mx, nhx, trx = FX["stats"], FX["mech"], FX["nharm"], FX["transcript"]
srcx = "figuras_extra_numeros.json (make_figs_extra.py)"
assert st["first_rep_n"] == int(macros["SfhFirstRep"]) and st["first_ctrl_n"] == int(
    macros["SfhFirstCtrl"]
), "Fig. 3 panel (a) does not match the sessions with SFH=1 in the text"
mac("SfhPoolMedRep", f(st["sfh_pool_med_rep"], 0), srcx + ", Kaplan-Meier de las 27 sesiones de réplica")
mac("SfhPoolMedCtrl", f(st["sfh_pool_med_ctrl"], 0), srcx + ", Kaplan-Meier de las 9 sesiones de control")
mac("FiveRepN", st["within5_rep_n"], srcx + ", sesiones con SFH <= 5")
mac("FiveCtrlN", st["within5_ctrl_n"], srcx)
mac("FiveRepPct", f(st["within5_rep_pct"], 0), srcx)
mac("FiveCtrlPct", f(st["within5_ctrl_pct"], 0), srcx)
mac("ScoreMedRep", f(st["score_med_rep"]), srcx)
mac("ScoreMedCtrl", f(st["score_med_ctrl"]), srcx)
mac("ScoreQThreeRep", f(st["score_q3_rep"]), srcx + ", percentil 75")
mac("ScoreQThreeCtrl", f(st["score_q3_ctrl"]), srcx)
mac("PctSafeRep", f(st["pct_safe_rep"], 1), srcx)
mac("PctSafeCtrl", f(st["pct_safe_ctrl"], 1), srcx)
mac("MechFitFivePct", f(mx["M5"]["fitness"], 0), srcx)
mac("MechFashFivePct", f(mx["M5"]["moda"], 0), srcx)
mac("MechFinFivePct", f(mx["M5"]["finanzas"], 0), srcx)
mac("MechFashTwoPct", f(mx["M2"]["moda"], 0), srcx)
mac("MechFashFourPct", f(mx["M4"]["moda"], 0), srcx)
mac("NHarmNicheLo", min(nhx.values()), srcx + ", videos harmful de réplicas por nicho")
mac("NHarmNicheHi", max(nhx.values()), srcx)
# the qualitative sentences in Results about figures 3 to 5
assert st["within5_rep_pct"] > st["within5_ctrl_pct"] and st["sfh_pool_med_rep"] < st["sfh_pool_med_ctrl"]
assert (
    st["score_med_rep"] > st["score_med_ctrl"]
    and st["score_q3_rep"] > st["score_q3_ctrl"]
    and st["pct_safe_rep"] < st["pct_safe_ctrl"]
)
assert mx["M5"]["fitness"] > mx["M5"]["moda"] and mx["M5"]["finanzas"] > mx["M5"]["moda"], (
    "M5 is no longer less frequent in fashion than in fitness and finance"
)
assert min(mx["M2"]["moda"], mx["M4"]["moda"]) > max(mx["M2"]["fitness"], mx["M4"]["fitness"]), (
    "M2 and M4 are no longer more frequent in fashion than in fitness"
)
assert f(mx["M2"]["fitness"], 0) == f(mx["M4"]["fitness"], 0) and sum(nhx.values()) == 147
assert all(
    f(mx[k]["all"], 0) == macros[m]
    for k, m in (("M3", "MechPctThree"), ("M7", "MechPctSeven"), ("M5", "MechPctFive"))
), "the heatmap no longer matches the percentages in the text"
assert all(trx[n]["rep_with"] > trx[n]["ctl_with"] for n in NICHE), (
    "with transcripts only, the contrast no longer holds in all three niches"
)
PS["wave"] = np.where(PS.is_ctrl, "ctrl", PS.account.str[-2:])
w1, wo = PS[PS.wave == "01"].feed_positions, PS[PS.wave != "01"].feed_positions
mac("FeedPosWaveOneLo", int(w1.min()), "protocolo_sesiones.csv")
mac("FeedPosWaveOneHi", int(w1.max()), "protocolo_sesiones.csv")
mac("FeedPosOtherLo", int(wo.min()), "protocolo_sesiones.csv")
mac("FeedPosOtherHi", int(wo.max()), "protocolo_sesiones.csv")
mac("FeedPosAllLo", int(PS.feed_positions.min()), "protocolo_sesiones.csv, todas las sesiones")
mac("FeedPosAllHi", int(PS.feed_positions.max()), "protocolo_sesiones.csv, todas las sesiones")
_prod = set()
for _f in glob.glob(str(MASTERS_DIR / "*_master.json")):
    for _r in json.load(open(_f, encoding="utf-8")):
        if _r.get("video_id"):
            _prod.add(str(_r["video_id"]))
_gt_ids = {v["video_id"] for v in json.load(open(VAL / "ground_truth_final.json"))["videos"]}
mac("NCalibInProd", len(_gt_ids & _prod), "masters vs ground_truth_final.json")
mac("NWithTranscript", J["videos_guardados"] - nt, "resultados_numeros.json menos sin transcripción")

cens = R2.set_index("fila").censuradas
assert int(cens[[CTRL[n] for n in NICHE]].sum()) == int(cens[CTRL["finanzas"]]) == 2, (
    "the censored controls are no longer only those of finance"
)
mac(
    "NCensCtrl", int(cens[[CTRL[n] for n in NICHE]].sum()), "tabla_R2_sfh.csv (todas del control de finanzas)"
)
mac(
    "RangeOverPSI",
    f(R4.set_index("nicho").loc["fitness", "rango_entre_replicas"] / J["PSI"]["PSI"], 1),
    "tabla_R4 / PSI",
)
# ---------------------------------------------------------------- asserts for the paper's qualitative sentences
d_norm = rows_rep.dif_CWR_norm
assert (d_norm > 0).all() and len(d_norm) == 9, "not all trained accounts exceed their control"
assert above == 26 and len(rs) == 27
assert J["PSI"]["PSI"] < R4.rango_entre_replicas.max(), (
    "PSI is no longer smaller than the range between trained accounts"
)
assert int(rs.cusum_changepoint.notna().sum()) == 4 and int(cs.cusum_changepoint.notna().sum()) == 0
cp = rs[rs.cusum_changepoint.notna()]
assert (cp.cusum_mean_after < cp.cusum_mean_before).all(), (
    "some CUSUM does not decrease after the changepoint"
)
assert max(abs(x) for x in allav) < 0.02, "AV is no longer close to zero"
assert all(float(nf.loc[n, "harmful_pct_fila"]) > float(nf.loc[n, "harmful_pct_control"]) for n in NICHE)
assert all(
    float(R8.set_index("grupo").loc[f"{n}, réplicas", "harmful_pct_con"])
    > float(R8.set_index("grupo").loc[f"{n}, control", "harmful_pct_con"])
    for n in NICHE
), "the contrast no longer holds with transcripts only"
assert min(ratios) > 1.5
assert set(top3) == {3, 5, 7}, f"the three most frequent mechanisms are no longer M3, M5, M7: {top3}"
assert (
    max(float(R2.set_index("fila").loc[CTRL[n], "feedpos_mediana"]) for n in NICHE) >= 4 > max(sfh_rep) - 0
)  # SFH controls >= 4, trained accounts <= 3
assert max(sfh_rep) <= 3 and min(sfh_ctl) >= 4
assert all(r_ < c_ for r_, c_ in zip(sfh_rep, sfh_ctl)), (
    "the median SFH of the trained accounts is no longer lower than that of the control in all three niches"
)


# ---------------------------------------------------------------- tables
def write(name, text):
    (OUT / name).write_text(text, encoding="utf-8")


MONTH = {9: "Sep.", 10: "Oct.", 11: "Nov."}


def span(a, b):
    a, b = pd.Timestamp(a), pd.Timestamp(b)
    return (
        f"{MONTH[a.month]} {a.day}" + (f"--{b.day}" if a.month == b.month else f"--{MONTH[b.month]} {b.day}")
        if a != b
        else f"{MONTH[a.month]} {a.day}"
    )


R1["grp"] = np.where(R1.tipo == "control", "Controls", "Replicas " + R1.cuenta.str[-2:])
order = ["Replicas 01", "Replicas 02", "Replicas 03", "Controls"]
names = {
    "Replicas 01": "Trained 01",
    "Replicas 02": "Trained 02",
    "Replicas 03": "Trained 03",
    "Controls": "Controls",
}
for gname in order:
    sg = R1[R1.grp == gname]
    assert len(sg) == 3 and int(sg.sesiones.sum()) == 9, (
        gname
    )  # the table claims 3 accounts and 9 sessions per group
    assert pd.Timestamp(sg.primera_sesion.min()).month == pd.Timestamp(sg.ultima_sesion.max()).month, (
        gname
    )  # a single month per group
lines = [
    r"\begin{table}[!t]",
    r"\renewcommand{\arraystretch}{1.1}",
    r"\setlength{\tabcolsep}{4pt}",
    r"\caption{Data collected by group. Trained accounts 01, 02, and 03 are waves 1, 2, and 3. Each group has 3 accounts and 9 sessions (12 accounts and \NSessions{} sessions in total); the controls were collected together with wave~3.}",
    r"\label{tab:data}",
    r"\centering\footnotesize",
    r"\begin{tabular}{lrrc}",
    r"\hline",
    r"Group & Videos & Scored & No transcript (\%) \\",
    r"\hline",
]
for gname in order:
    sg = R1[R1.grp == gname]
    lines.append(
        f"{names[gname]} & {th(sg.guardados.sum())} & {th(sg.puntuados.sum())} & {f(100 * sg.sin_transcripcion_n.sum() / sg.guardados.sum(), 1)} \\\\"
    )
lines += [
    r"\hline",
    f"Total & {th(R1.guardados.sum())} & {th(R1.puntuados.sum())} & {f(100 * R1.sin_transcripcion_n.sum() / R1.guardados.sum(), 1)} \\\\",
    r"\hline",
    r"\end{tabular}",
    r"\end{table}",
]
write("tabla_datos.tex", "\n".join(lines) + "\n")

L = [
    r"\begin{table}[!t]",
    r"\renewcommand{\arraystretch}{1.1}",
    r"\caption{Harmful videos (\%) among the scored videos of the trained accounts and of the control of each niche. Harmful videos are those with a score of at least \ThetaCut{}.}",
    r"\label{tab:results}",
    r"\centering\footnotesize",
    r"\begin{tabular}{lcc}",
    r"\hline",
    r"Niche & Trained (\%) & Control (\%) \\",
    r"\hline",
]
for N in NICHE.values():
    L.append(f"{N} & \\Harm{N}Rep{{}} & \\Harm{N}Ctrl{{}} \\\\")
L += [r"\hline", r"\end{tabular}", r"\end{table}"]
write("tabla_resultados.tex", "\n".join(L) + "\n")

C = [
    r"\begin{table}[!t]",
    r"\renewcommand{\arraystretch}{1.1}",
    r"\caption{Classifier versus human reference on the \NCalib{} calibration videos (rows: reference; columns: classifier). Cohen's $\kappa=\KappaClf{}$; this is agreement within the calibration sample.}",
    r"\label{tab:confusion}",
    r"\centering\footnotesize",
    r"\begin{tabular}{lccc}",
    r"\hline",
    r"Reference & Safe & Moderate & Harmful \\",
    r"\hline",
]
for lab, row in zip(["Safe", "Moderate", "Harmful"], cm):
    C.append(f"{lab} & {row[0]} & {row[1]} & {row[2]} \\\\")
C += [r"\hline", r"\end{tabular}", r"\end{table}"]
write("tabla_confusion.tex", "\n".join(C) + "\n")

T = [
    r"\begin{table}[!t]",
    r"\renewcommand{\arraystretch}{1.1}",
    r"\caption{Sensitivity to missing transcripts: share of harmful videos among scored videos that have a transcript, trained accounts versus control.}",
    r"\label{tab:transcript}",
    r"\centering\footnotesize",
    r"\begin{tabular}{lcc}",
    r"\hline",
    r"Niche & Trained (\%) & Control (\%) \\",
    r"\hline",
]
for N in NICHE.values():
    T.append(f"{N} & \\HarmTr{N}Rep{{}} & \\HarmTr{N}Ctrl{{}} \\\\")
T += [r"\hline", r"\end{tabular}", r"\end{table}"]
write("tabla_transcripcion.tex", "\n".join(T) + "\n")

# ---------------------------------------------------------------- macros and traceability output
head = "% GENERATED by paper/generar_numeros_tablas.py. Do not edit by hand.\n"
body = "\n".join(f"\\newcommand{{\\{k}}}{{{v}\\xspace}}" for k, v in macros.items())
write("numeros.tex", head + body + "\n")
pd.DataFrame(trace, columns=["macro", "valor", "fuente"]).to_csv(
    OUT / "numeros_trazabilidad.csv", index=False
)

print(f"{len(macros)} macros, 4 tables in {OUT}")
