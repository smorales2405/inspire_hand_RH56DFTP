"""Figuras del diagnóstico del pulgar derecho, con la mano izquierda sana como referencia.

  figuras/fuerza_vs_pos_pulgar.png  FORCE_ACT(4) contra POS_ACT(4); un panel por rotación (0 y 1000).
  figuras/corriente_pulgar.png      |CURRENT(4)| contra POS_ACT(4) por rotación, y |CURRENT(5)| durante
                                    el giro 0 -> 1000.
Color = mano (derecha dañada / izquierda sana / derecha en sept.); línea continua = flexión,
discontinua = extensión. Un solo eje Y por figura. Imprime también la tabla de corrientes por zona.
Uso: python3 figura_fuerza_posicion.py
"""
import csv
import os
import statistics as st

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.lines import Line2D

HERE = os.path.dirname(os.path.abspath(__file__))
REPO_CAR = os.path.dirname(HERE)
FIG = os.path.join(HERE, "figuras")
INK, INK2, GRID = "#191919", "#666666", "#e6e6e6"
C_DER, C_IZQ, C_SEP = "#f47230", "#257de0", "#00b894"   # slots 2, 1, 3 de la paleta
plt.rcParams.update({"font.size": 13, "axes.edgecolor": INK2, "axes.labelcolor": INK,
                     "xtick.color": INK2, "ytick.color": INK2, "text.color": INK})


def filas(fname):
    with open(os.path.join(HERE, "data", fname)) as f:
        return list(csv.DictReader(f))


def paso(rows, n):
    return [r for r in rows if r["paso"] == str(n)]


def serie(rows, xk, yk, absy=False, med=1):
    """(x, y) sin repeticiones consecutivas; mediana móvil opcional de `med` muestras."""
    pts, last = [], None
    for r in rows:
        k = (int(r[xk]), abs(int(r[yk])) if absy else int(r[yk]))
        if k != last:
            pts.append(k)
            last = k
    if med > 1:
        h = med // 2
        ys = [p[1] for p in pts]
        pts = [(pts[i][0], st.median(ys[max(0, i - h):i + h + 1])) for i in range(len(pts))]
    return [p[0] for p in pts], [p[1] for p in pts]


def sana_sept():
    xs, ys = [], []
    with open(os.path.join(REPO_CAR, "exp1", "data_dof4_tcp", "trial_dof4_v100_n00.csv")) as f:
        for r in csv.DictReader(f):
            if r["force_g"]:
                xs.append(int(r["pos_act"]))
                ys.append(int(r["force_g"]))
    return xs, ys


# (archivo, paso flexión, paso extensión, paso giro 0->1000 o None)
D = {
    ("der", 0): ("t1_flex_rot0.csv", 1, 2, None),
    ("der", 1000): ("t2_flex_rot1000.csv", 3, 4, 1),
    ("izq", 0): ("izq_t1_flex_rot0.csv", 3, 4, None),
    ("izq", 1000): ("izq_t2_flex_rot1000.csv", 3, 4, 1),
}
COL = {"der": C_DER, "izq": C_IZQ}


def estilo(ax, titulo, xlabel):
    ax.grid(True, color=GRID, lw=0.8)
    ax.set_axisbelow(True)
    for s in ("top", "right"):
        ax.spines[s].set_visible(False)
    ax.set_title(titulo, loc="left", fontsize=14)
    ax.set_xlabel(xlabel)


leyenda = [Line2D([], [], color=C_DER, lw=2, label="Derecha dañada (hoy)"),
           Line2D([], [], color=C_IZQ, lw=2, label="Izquierda sana (hoy)"),
           Line2D([], [], color=C_SEP, lw=2, label="Derecha sana (sept. 2026, solo flexión)"),
           Line2D([], [], color=INK2, lw=2, label="flexión (cerrando)"),
           Line2D([], [], color=INK2, lw=2, ls=(0, (4, 2)), label="extensión (abriendo)")]
XL = "POS_ACT(4)  [counts]   ·   ~245 = extendido"

# ── Figura 1: fuerza ────────────────────────────────────────────────────
fig, axs = plt.subplots(1, 2, figsize=(13, 6.6), sharey=True)
for ax, rot in zip(axs, (0, 1000)):
    for mano in ("der", "izq"):
        fn, pf, pe, _ = D[(mano, rot)]
        rows = filas(fn)
        for p, ls in ((pf, "-"), (pe, (0, (4, 2)))):
            x, y = serie(paso(rows, p), "pos4", "f4")
            ax.plot(x, y, color=COL[mano], lw=2, ls=ls)
    if rot == 0:
        x, y = sana_sept()
        ax.plot(x, y, color=C_SEP, lw=2)
    ax.axhline(0, color=INK2, lw=0.8)
    ax.axvline(820, color=INK2, lw=1, ls=(0, (1, 2)))
    ax.text(826, -985, "tope derecha\n~820", ha="left", va="bottom", color=INK2, fontsize=11)
    ax.set_xlim(200, 1160)
    ax.set_ylim(-1000, 750)
    estilo(ax, f"Rotación {rot} {'(oposición)' if rot == 0 else '(abierta)'}", XL)
axs[0].set_ylabel("FORCE_ACT(4)  [g]   (+ se opone a cerrar, − se opone a abrir)")
fig.legend(handles=leyenda, loc="upper center", ncol=3, frameon=False, fontsize=12, bbox_to_anchor=(0.5, 1.0))
fig.text(0.01, 0.005, "v = 100, FORCE_SET 600 g (hoy) / 3000 g (sept.). Modbus TCP. Derecha 192.168.124.210, "
         "izquierda 192.168.124.211. 2026-12-07.", color=INK2, fontsize=10)
fig.tight_layout(rect=(0, 0.03, 1, 0.88))
os.makedirs(FIG, exist_ok=True)
fig.savefig(os.path.join(FIG, "fuerza_vs_pos_pulgar.png"), dpi=150, facecolor="white")

# ── Figura 2: corrientes ────────────────────────────────────────────────
fig = plt.figure(figsize=(13, 9.6))
gs = fig.add_gridspec(2, 2, height_ratios=[1, 0.85])
a0 = fig.add_subplot(gs[0, 0])
axs = [a0, fig.add_subplot(gs[0, 1], sharey=a0), fig.add_subplot(gs[1, :], sharey=a0)]
for ax, rot in zip(axs[:2], (0, 1000)):
    for mano in ("der", "izq"):
        fn, pf, pe, _ = D[(mano, rot)]
        rows = filas(fn)
        for p, ls in ((pf, "-"), (pe, (0, (4, 2)))):
            x, y = serie(paso(rows, p), "pos4", "i4", absy=True, med=5)
            ax.plot(x, y, color=COL[mano], lw=1.6, ls=ls)
    ax.axvline(820, color=INK2, lw=1, ls=(0, (1, 2)))
    ax.set_xlim(200, 1160)
    estilo(ax, f"Flexión del pulgar · rotación {rot}", XL)
ax = axs[2]
for mano in ("der", "izq"):
    fn, _, _, pg = D[(mano, 1000)]
    x, y = serie(paso(filas(fn), pg), "pos5", "i5", absy=True, med=5)
    ax.plot(x, y, color=COL[mano], lw=1.6)
ax.set_xlim(1600, 0)
estilo(ax, "Rotación 0 → 1000 (flexión en 750)", "POS_ACT(5)  [counts]   ·   1556 = oposición, 51 = abierta")
axs[0].set_ylabel("|CURRENT(4)|  [mA]")
axs[2].set_ylabel("|CURRENT(5)|  [mA]")
axs[0].set_ylim(0, 620)
fig.legend(handles=leyenda[:2] + leyenda[3:], loc="upper center", ncol=4, frameon=False, fontsize=12,
           bbox_to_anchor=(0.5, 1.0))
fig.text(0.01, 0.005, "v = 100, FORCE_SET 600 g. Mediana móvil de 5 muestras. La corriente cae a 0 al detenerse el actuador.",
         color=INK2, fontsize=10)
fig.tight_layout(rect=(0, 0.03, 1, 0.95))
fig.savefig(os.path.join(FIG, "corriente_pulgar.png"), dpi=150, facecolor="white")

# ── Tabla: mediana de |corriente| con el actuador en movimiento, por zona ─
ZONAS = [("media carrera 400-700", 400, 700), ("zona del tope 800-900", 800, 900),
         ("extremo extendido 245-300", 245, 300)]
print("Mediana de |i4| (mA), solo muestras con corriente != 0")
for mano in ("izq", "der"):
    for rot in (0, 1000):
        fn, pf, pe, _ = D[(mano, rot)]
        rows = filas(fn)
        out = []
        for lab, p in (("flex", pf), ("ext", pe)):
            for zl, lo, hi in ZONAS:
                v = [abs(int(r["i4"])) for r in paso(rows, p) if lo <= int(r["pos4"]) <= hi and int(r["i4"]) != 0]
                out.append(f"{lab} {zl}: {st.median(v):.0f} (n={len(v)})" if v else f"{lab} {zl}: —")
        print(f"  {mano} rot{rot}: " + " | ".join(out))
for mano in ("izq", "der"):
    fn, _, _, pg = D[(mano, 1000)]
    v = [abs(int(r["i5"])) for r in paso(filas(fn), pg) if int(r["i5"]) != 0]
    print(f"  {mano} giro 0->1000: mediana |i5| {st.median(v):.0f} mA, p95 {sorted(v)[int(0.95 * len(v))]} mA (n={len(v)})")
print(os.path.join(FIG, "fuerza_vs_pos_pulgar.png"), os.path.join(FIG, "corriente_pulgar.png"))
