"""Figura del diagnóstico del pulgar: FORCE_ACT(4) contra POS_ACT(4), sano frente a dañado.

Panel izquierdo: flexión (POS creciente). Panel derecho: extensión (POS decreciente).
Mismo eje Y en los dos paneles (sin doble eje).
Uso: python3 figura_fuerza_posicion.py [salida.png]
"""
import csv
import os
import sys

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

HERE = os.path.dirname(os.path.abspath(__file__))
REPO_CAR = os.path.dirname(HERE)
OUT = sys.argv[1] if len(sys.argv) > 1 else os.path.join(HERE, "figuras", "fuerza_vs_pos_pulgar.png")

INK, INK2, GRID = "#191919", "#666666", "#e6e6e6"
C_SANO, C_ROT0, C_ROT1000 = "#257de0", "#f47230", "#00b894"   # slots 1-3 de la paleta


def traza_prueba(fname, paso):
    """(pos, fuerza) de un paso, solo cuando cambia algún valor (refresco ~33 Hz)."""
    pts, last = [], None
    with open(os.path.join(HERE, "data", fname)) as f:
        for r in csv.DictReader(f):
            if r["paso"] != str(paso):
                continue
            k = (int(r["pos4"]), int(r["f4"]))
            if k != last:
                pts.append(k)
                last = k
    return pts


def traza_sana():
    """Exp 1, pulgar por TCP, v=100, rotación anclada en 0 (sept. 2026)."""
    pts = []
    with open(os.path.join(REPO_CAR, "exp1", "data_dof4_tcp", "trial_dof4_v100_n00.csv")) as f:
        for r in csv.DictReader(f):
            if r["force_g"]:
                pts.append((int(r["pos_act"]), int(r["force_g"])))
    return pts


def paradas_sanas():
    with open(os.path.join(REPO_CAR, "exp1", "data_dof4_tcp", "pose_dof4.csv")) as f:
        return [(int(r["pos_act"]), int(r["force_g"])) for r in csv.DictReader(f)]


plt.rcParams.update({"font.size": 10, "axes.edgecolor": INK2, "axes.labelcolor": INK,
                     "xtick.color": INK2, "ytick.color": INK2, "text.color": INK})
fig, (axf, axe) = plt.subplots(1, 2, figsize=(12, 5.2), sharey=True)

series_flex = [
    ("Sano (sept., rotación 0)", traza_sana(), C_SANO),
    ("Dañado, rotación 0", traza_prueba("t1_flex_rot0.csv", 1), C_ROT0),
    ("Dañado, rotación 1000", traza_prueba("t2_flex_rot1000.csv", 3), C_ROT1000),
]
series_ext = [
    ("Dañado, rotación 0", traza_prueba("t1_flex_rot0.csv", 2), C_ROT0),
    ("Dañado, rotación 1000", traza_prueba("t2_flex_rot1000.csv", 4), C_ROT1000),
]

for ax, series, titulo in [(axf, series_flex, "Flexión (cerrando →)"),
                           (axe, series_ext, "Extensión (← abriendo)")]:
    for name, pts, col in series:
        ax.plot([p for p, _ in pts], [f for _, f in pts], color=col, lw=2, label=name,
                solid_capstyle="round")
    ax.axhline(0, color=INK2, lw=0.8)
    ax.axvline(1103, color=INK2, lw=1, ls=(0, (4, 3)))
    ax.axvline(820, color=INK2, lw=1, ls=(0, (1, 2)))
    ax.set_xlim(200, 1140)
    ax.set_ylim(-950, 750)
    ax.grid(True, color=GRID, lw=0.8)
    ax.set_axisbelow(True)
    for s in ("top", "right"):
        ax.spines[s].set_visible(False)
    ax.set_xlabel("POS_ACT(4)  [counts]   ·   245 = extendido, 1103 = flexión completa (sano)")
    ax.set_title(titulo, loc="left", color=INK, fontsize=11)

# Paradas estáticas sanas como referencia en el panel de extensión
ps = paradas_sanas()
axe.plot([p for p, _ in ps], [f for _, f in ps], "o", ms=8, color=C_SANO, mec="white", mew=2,
         label="Sano, paradas estáticas (sept.)")

axf.set_ylabel("FORCE_ACT(4)  [g]   (+ se opone a cerrar, − se opone a abrir)")
for ax in (axf, axe):
    ax.text(1098, -935, "fin sano\n1103", ha="right", va="bottom", color=INK2, fontsize=8.5)
    ax.text(826, -935, "tope\n~820", ha="left", va="bottom", color=INK2, fontsize=8.5)

# Etiquetas directas (texto en tinta de texto; la línea al lado da la identidad)
axf.annotate("Sano", xy=(700, -10), xytext=(640, -170), color=INK, fontsize=9,
             arrowprops=dict(arrowstyle="-", color=INK2, lw=0.8))
axf.text(640, 20, "Rotación 0", color=INK, fontsize=9)
axf.text(520, 235, "Rotación 1000", color=INK, fontsize=9)
axe.annotate("Rotación 0", xy=(253, -870), xytext=(330, -920), color=INK, fontsize=9)
axe.text(380, -110, "Rotación 1000", color=INK, fontsize=9)

handles = [axf.lines[0], axf.lines[1], axf.lines[2], axe.lines[-1]]
fig.legend(handles, [h.get_label() for h in handles], loc="upper center", ncol=4,
           frameon=False, bbox_to_anchor=(0.5, 1.0))
fig.text(0.01, 0.005, "v = 100, FORCE_SET 600 g (dañado) / 3000 g (sano). Mano derecha RH56DFTP, "
         "Modbus TCP. Dañado: 2026-12-07.", color=INK2, fontsize=8)
fig.tight_layout(rect=(0, 0.03, 1, 0.93))
os.makedirs(os.path.dirname(OUT), exist_ok=True)
fig.savefig(OUT, dpi=150, facecolor="white")
print(OUT)
