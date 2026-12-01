"""The scripts in paper/ regenerate the numbers the paper prints from the shipped data."""

import os
import re
import subprocess
import sys

from tiktok_audit.paths import REPO_ROOT

EXPECTED = {
    "NAccounts": "12",
    "NSessions": "36",
    "NFeedPositions": "1,081",
    "NSaved": "1,038",
    "NScored": "916",
    "NInsuff": "122",
    "NScoredRep": "709",
    "NScoredCtrl": "207",
    "PctHarmRepAll": "20.7",
    "PctHarmCtrlAll": "4.3",
    "PSI": "1.49",
    "ThetaCut": "0.52",
    "NCalib": "49",
    "KappaClf": "0.671",
    "KappaAnnot": "0.334",
    "NAnnotAgree": "28",
    "NReconciled": "21",
}


def test_paper_scripts_regenerate_the_macros(tmp_path):
    env = {**os.environ, "MPLBACKEND": "Agg", "MPLCONFIGDIR": str(tmp_path / "mpl")}
    for script in ("make_fig_preguntas.py", "make_figs_extra.py", "generar_numeros_tablas.py"):
        subprocess.run(
            [sys.executable, str(REPO_ROOT / "paper" / script), "--out", str(tmp_path)],
            check=True,
            capture_output=True,
            env=env,
        )
    macros = dict(
        re.findall(
            r"\\newcommand\{\\(\w+)\}\{(.*?)\\xspace\}", (tmp_path / "generated" / "numeros.tex").read_text()
        )
    )
    for name, value in EXPECTED.items():
        assert macros[name] == value, name
    for table in ("tabla_datos", "tabla_resultados", "tabla_confusion", "tabla_transcripcion"):
        assert (tmp_path / "generated" / f"{table}.tex").exists()
