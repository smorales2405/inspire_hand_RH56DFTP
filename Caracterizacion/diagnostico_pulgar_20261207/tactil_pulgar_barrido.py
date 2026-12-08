"""Barrido táctil del pulgar: ¿responde cada taxel? Comparado con la Fase 0 (julio 2026).

Solo LEE registros (no mueve la mano). Mientras corre, presiona con la yema del dedo
cada zona del pulgar, deslizándolo para cubrir toda la superficie:
    z12 Punta (3x3) · z13 Distal (12x8) · z14 Medio (3x3) · z15 Palmar (12x8)
Los primeros --base-s segundos son la referencia en reposo: NO tocar.

Criterio de respuesta igual al de la Fase 0 (fase0_smoke_test.py):
    subida = máx(lectura) - media_reposo  >  max(5·sigma_reposo, 20)
Comparación por taxel contra Caracterizacion/tactil/fase0/data/taxel_diagnosis.csv.
Un taxel que no responde puede ser falta de COBERTURA (el dedo no lo pisó), no
muerte: en julio z14 ya dio 7/9 sin respuesta por eso.

Incluye por defecto la punta del ÍNDICE (z9) como CONTROL POSITIVO en la misma
grabación: si el índice responde y el pulgar no, el fallo no es del script ni de la
presión. El script avisa en pantalla qué zona presionar en cada ventana de tiempo.

Uso: python3 tactil_pulgar_barrido.py [--dur 125] [--zones 9,12,13,14,15] [--tag hoy]
"""
import argparse
import csv
import os
import statistics as st
import struct
import sys
import time

from pymodbus.client import ModbusTcpClient

HERE = os.path.dirname(os.path.abspath(__file__))
JULIO = os.path.join(os.path.dirname(HERE), "tactil", "fase0", "data", "taxel_diagnosis.csv")
TODAS = {  # zona: (nombre, dirección, filas, columnas)
    9: ("Índice Punta (control)", 4110, 3, 3),
    12: ("Pulgar Punta", 4480, 3, 3),
    13: ("Pulgar Distal", 4498, 12, 8),
    14: ("Pulgar Medio", 4690, 3, 3),
    15: ("Pulgar Palmar", 4708, 12, 8),
}

p = argparse.ArgumentParser()
p.add_argument("--ip", default="192.168.124.210")
p.add_argument("--dur", type=float, default=125.0)
p.add_argument("--zones", default="9,12,13,14,15")
p.add_argument("--base-s", type=float, default=3.0)
p.add_argument("--k", type=float, default=5.0)
p.add_argument("--floor", type=float, default=20.0)
p.add_argument("--hz", type=float, default=30.0, help="cuadros/s (el táctil refresca a ~30 Hz)")
p.add_argument("--tag", default=time.strftime("%Y%m%d_%H%M%S"))
a = p.parse_args()
ZONAS = {int(z): TODAS[int(z)] for z in a.zones.split(",")}
FASES = [  # (inicio, fin, qué presionar)
    (5, 20, "ÍNDICE: punta (control)"),
    (25, 45, "PULGAR: punta"),
    (50, 70, "PULGAR: segmento distal"),
    (75, 95, "PULGAR: almohadilla pequeña del medio"),
    (100, 120, "PULGAR: almohadilla grande del segmento proximal"),
]

julio = {}
with open(JULIO) as f:
    for r in csv.DictReader(f):
        z = int(r["zone"])
        if z in ZONAS:
            julio.setdefault(z, []).append(r)

c = ModbusTcpClient(a.ip, port=6000, timeout=1.0)
if not c.connect():
    sys.exit(f"sin conexión con {a.ip}")


def leer(z):
    _, addr, nr, nc = ZONAS[z]
    n = nr * nc
    r = c.read_holding_registers(addr, n, 1)
    if r.isError():
        return None
    return list(struct.unpack(">" + "h" * n, struct.pack(">" + "H" * n, *r.registers)))


print(f"Barrido táctil, {a.dur:.0f} s. Los primeros {a.base_s:.0f} s: NO TOCAR (referencia). Calendario:")
for i0, i1, txt in FASES:
    print(f"   {i0:3d}-{i1:3d} s  {txt}")
print()
fase_avisada = set()
raw, t0, last_print, fails = [], time.perf_counter(), -99.0, 0
prev = {z: None for z in ZONAS}
next_t = 0.0
base = {z: [] for z in ZONAS}
while (t := time.perf_counter() - t0) < a.dur:
    if t < next_t:
        time.sleep(max(0.0, next_t - t))
        continue
    next_t += 1.0 / a.hz
    frame = {}
    for z in ZONAS:
        v = leer(z)
        if v is None:
            fails += 1
            continue
        frame[z] = v
        if v != prev[z]:            # solo cuadros que cambian (el crudo no crece en reposo)
            raw.append([f"{t:.3f}", z] + v)
            prev[z] = v
        if t < a.base_s:
            base[z].append(v)
    for k, (i0, i1, txt) in enumerate(FASES):
        if k not in fase_avisada and t >= i0:
            fase_avisada.add(k)
            print(f">>> t={t:4.0f} s  AHORA presiona y desliza: {txt}  (hasta t={i1} s)")
        if (k, "fin") not in fase_avisada and t >= i1:
            fase_avisada.add((k, "fin"))
            print(f"    t={t:4.0f} s  suelta")
    if t - last_print >= 5.0:
        last_print = t
        if t < a.base_s:
            print(f"  t={t:4.0f} s  referencia… no tocar")
        else:
            act = {z: max(frame[z]) for z in frame}
            zmax = max(act, key=act.get) if act else None
            msg = f"z{zmax} {ZONAS[zmax][0]} = {act[zmax]}" if zmax is not None and act[zmax] > 0 else "nada presionado"
            print(f"  t={t:4.0f} s  señal máxima ahora: {msg}")
c.close()

# ── Análisis ────────────────────────────────────────────────────────────
peak = {z: None for z in ZONAS}
t_pico = {z: (0, None) for z in ZONAS}   # (valor máximo de la zona, instante)
for row in raw:
    z, v = int(row[1]), [int(x) for x in row[2:]]
    peak[z] = v if peak[z] is None else [max(x, y) for x, y in zip(peak[z], v)]
    if max(v) > t_pico[z][0]:
        t_pico[z] = (max(v), float(row[0]))

out_rows, resumen = [], []
print(f"\n{len(raw)} cuadros distintos guardados, {fails} lecturas fallidas.\n")
print("Mapa por taxel:  o = responde · X = NO responde y en julio sí · - = no responde (tampoco en julio)")
for z, (nombre, _, nr, nc) in ZONAS.items():
    n = nr * nc
    mu = [st.mean(f[i] for f in base[z]) for i in range(n)]
    sd = [st.pstdev([f[i] for f in base[z]]) for i in range(n)]
    J = julio[z]
    grid = [["?"] * nc for _ in range(nr)]
    cnt = {"o": 0, "X": 0, "-": 0}
    for i in range(n):
        thr = max(a.k * sd[i], a.floor)
        rise = peak[z][i] - mu[i]
        resp = rise > thr
        jst = J[i]["status"]
        jok = jst in ("ok", "noisy")   # 'noisy' en julio también respondía al presionar
        sym = "o" if resp else ("X" if jok else "-")
        cnt[sym] += 1
        rr, cc = int(J[i]["row"]), int(J[i]["col"])
        grid[rr][cc] = sym
        out_rows.append([z, nombre, i, rr, cc, f"{mu[i]:.1f}", f"{sd[i]:.1f}", f"{rise:.0f}",
                         f"{thr:.0f}", int(resp), jst, J[i]["own_rise"],
                         "responde" if resp else ("NO responde (en julio sí)" if jok else "no responde (tampoco en julio)")])
    j_ok = sum(r["status"] in ("ok", "noisy") for r in J)
    resumen.append((z, nombre, n, cnt["o"], j_ok, cnt["X"], max(peak[z][i] - mu[i] for i in range(n))))
    tp = f" en t={t_pico[z][1]:.0f} s" if t_pico[z][1] is not None else ""
    print(f"\nz{z} {nombre} ({nr}x{nc}): responden {cnt['o']}/{n} hoy, {j_ok}/{n} en julio; "
          f"X = {cnt['X']}; subida máx {resumen[-1][-1]:.0f}{tp}")
    for fila in grid:
        print("    " + " ".join(fila))

os.makedirs(os.path.join(HERE, "data"), exist_ok=True)
f_res = os.path.join(HERE, "data", f"tactil_pulgar_{a.tag}.csv")
with open(f_res, "w", newline="") as f:
    w = csv.writer(f)
    w.writerow(["zona", "nombre", "i", "fila", "col", "mu_reposo", "sigma_reposo", "subida", "umbral",
                "responde", "estado_julio", "subida_julio", "veredicto"])
    w.writerows(out_rows)
f_raw = os.path.join(HERE, "data", f"tactil_pulgar_{a.tag}_crudo.csv")
with open(f_raw, "w", newline="") as f:
    w = csv.writer(f)
    w.writerow(["t", "zona"] + [f"v{i}" for i in range(96)])
    w.writerows(raw)
ctrl = [r for r in resumen if r[0] == 9]
pul = [r for r in resumen if r[0] in (12, 13, 14, 15)]
if ctrl and pul:
    ok_ctrl = ctrl[0][3] > 0
    pul_resp = sum(r[3] for r in pul)
    print(f"\nVEREDICTO: control índice {'RESPONDE' if ok_ctrl else 'NO responde (barrido no válido)'}; "
          f"pulgar: {pul_resp}/{sum(r[2] for r in pul)} taxeles responden.")
print(f"\nResumen por taxel: {f_res}\nCrudo: {f_raw}")
