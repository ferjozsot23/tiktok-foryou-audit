# Results

Official outputs of the analysis on the 36 sessions of the 12 accounts (1,038 saved videos, 916 scored). Regenerate them with:

```bash
python -m tiktok_audit.analysis.audit_masters     --out out/
python -m tiktok_audit.analysis.run_protocol      --out out/ --theta 0.52
python -m tiktok_audit.analysis.aggregate_results --protocol out/ --out out/
```

| File | Content |
|---|---|
| `auditoria_integridad.json`, `auditoria_sesiones.csv` | Integrity checks on the masters and counts per session |
| `protocolo_sesiones.csv` | Per-session metrics: SFH (feed-position and compact variants), CWR, AV, CUSUM |
| `tabla_R1_datos_por_cuenta.csv` | R1 data by account |
| `tabla_R2_sfh.csv` | R2 steps to first harm, by account and niche |
| `tabla_R3_cwr_av_cusum.csv` | R3 CWR, AV and CUSUM by niche and control |
| `tabla_R4_psi.csv` | R4 CWR by niche and trained account, range and PSI |
| `tabla_R5_control.csv` | R5 each niche versus its control |
| `tabla_R6_mecanismos.csv` | R6 frequency of M1-M8 and E1-E3 among harmful videos |
| `tabla_R7_niche_match.csv` | R7 secondary analysis by niche match |
| `tabla_R8_transcripcion.csv` | R8 harmful videos with and without transcript |
| `resultados_numeros.json`, `tablas.md`, `figura_R1..R5.png` | Key figures, the tables in Markdown, exploratory figures |
| `frozen_manifest.json` | SHA-256 of the released master files and of the two prompt files, theta = 0.52 |
| `frozen_manifest_pre_pseudonymization.json` | The same fingerprints for the master files **as analysed, before pseudonymization** (see `docs/DATA.md`) |

Column names and row labels are in Spanish (as in the original analysis); "replicas" ("réplicas") in the files are the *trained accounts* of the paper. The unit of analysis is the session,
theta = 0.52, and the comparison with controls is descriptive (no significance tests).
