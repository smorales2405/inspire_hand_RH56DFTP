"""Prueba de movimiento CONTROLADA del pulgar (DOF 4 flexión, DOF 5 rotación).

Un solo cliente Modbus, un solo hilo, lectura/escritura intercaladas, perf_counter.
Solo escribe:
  · ANGLE_SET: los dedos 0-3 reciben SIEMPRE −1 (no cambiar). NO se reescribe el valor
    leído: al arrancar, ANGLE_SET puede guardar un objetivo que el dedo no ha ejecutado
    (mano izquierda: índice con ANGLE_SET 0 y el dedo abierto) y reescribirlo lo cerraría.
    Solo cambia el DOF del paso; el otro DOF del pulgar se re-comanda a su último objetivo.
  · SPEED_SET / FORCE_SET: solo los DOF 4-5; los dedos conservan su valor. Al
    terminar (o ante cualquier excepción) se restauran los valores originales.
Abortos (congelan el DOF en su ANGLE_ACT actual y terminan la secuencia):
  · ERROR != 0 en el DOF 4 o 5
  · |FORCE_ACT| del DOF en movimiento > --abort-force
Uso: python3 prueba_pulgar.py --steps 4:1000,4:0,4:1000 --tag t1   (CSV en ./data/)
"""
import argparse
import csv
import os
import struct
import sys
import time

from pymodbus.client import ModbusTcpClient

ANGLE_SET, FORCE_SET, SPEED_SET, POS_SET = 1486, 1498, 1522, 1474
POS_ACT, ANGLE_ACT, FORCE_ACT, CURRENT, ERROR, STATUS = 1534, 1546, 1582, 1594, 1606, 1612

p = argparse.ArgumentParser()
p.add_argument("--ip", default="192.168.124.210")
p.add_argument("--steps", required=True, help="dof:angle,... p. ej. 4:1000,4:0")
p.add_argument("--speed", type=int, default=100)
p.add_argument("--force-set", type=int, default=600)
p.add_argument("--abort-force", type=int, default=1000)
p.add_argument("--stable-s", type=float, default=0.6)
p.add_argument("--timeout-s", type=float, default=10.0)
p.add_argument("--tag", default="prueba")
p.add_argument("--outdir", default=os.path.join(os.path.dirname(os.path.abspath(__file__)), "data"))
a = p.parse_args()
steps = [tuple(int(x) for x in s.split(":")) for s in a.steps.split(",")]
assert all(d in (4, 5) and 0 <= ang <= 1000 for d, ang in steps)

c = ModbusTcpClient(a.ip, port=6000, timeout=1.0)
if not c.connect():
    sys.exit("sin conexión")


def rd(addr, n=6):
    r = c.read_holding_registers(addr, n, 1)
    if r.isError():
        raise IOError(f"lectura {addr} falló: {r}")
    return list(struct.unpack(">" + "h" * n, struct.pack(">" + "H" * n, *r.registers)))


def rd_bytes(addr):
    r = c.read_holding_registers(addr, 3, 1)
    if r.isError():
        raise IOError(f"lectura {addr} falló: {r}")
    out = []
    for v in r.registers:
        out += [(v >> 8) & 0xFF, v & 0xFF]
    return out


def wr(addr, vals):
    r = c.write_registers(addr, [int(v) & 0xFFFF for v in vals], 1)
    if r.isError():
        raise IOError(f"escritura {addr} falló: {r}")


orig_speed, orig_force, angle_vec = rd(SPEED_SET), rd(FORCE_SET), rd(ANGLE_SET)
print(f"original SPEED_SET={orig_speed} FORCE_SET={orig_force} ANGLE_SET={angle_vec}")
target = {4: rd(ANGLE_ACT)[4], 5: rd(ANGLE_ACT)[5]}   # punto de partida = donde está
target[4] = angle_vec[4] if angle_vec[4] >= 0 else target[4]
target[5] = angle_vec[5] if angle_vec[5] >= 0 else target[5]

rows, summary = [], []
t0 = time.perf_counter()
aborted = None
try:
    wr(SPEED_SET, orig_speed[:4] + [a.speed, a.speed])
    wr(FORCE_SET, orig_force[:4] + [a.force_set, a.force_set])
    for i, (dof, ang) in enumerate(steps):
        target[dof] = ang
        vec = [-1] * 4 + [target[4], target[5]]
        pos0 = rd(POS_ACT)
        ts = time.perf_counter()
        wr(ANGLE_SET, vec)
        last_pos, last_change, fmax, fmin, cmax = pos0[dof], ts, -99999, 99999, 0
        while True:
            t = time.perf_counter()
            pos, angl, frc, cur = rd(POS_ACT), rd(ANGLE_ACT), rd(FORCE_ACT), rd(CURRENT)
            err, st = rd_bytes(ERROR), rd_bytes(STATUS)
            rows.append([f"{t - t0:.4f}", i, dof, ang, pos[4], pos[5], angl[4], angl[5],
                         frc[4], frc[5], cur[4], cur[5], err[4], err[5], st[4], st[5]])
            fmax, fmin, cmax = max(fmax, frc[dof]), min(fmin, frc[dof]), max(cmax, cur[dof])
            if err[4] or err[5]:
                aborted = f"ERROR flex=0x{err[4]:02X} rot=0x{err[5]:02X}"
            elif abs(frc[dof]) > a.abort_force:
                aborted = f"|FORCE_ACT({dof})|={abs(frc[dof])} > {a.abort_force}"
            if aborted:
                hold = [-1] * 4 + [angl[4], angl[5]]
                wr(ANGLE_SET, hold)
                print(f"!! ABORTO en paso {i}: {aborted}; congelado en {hold[4:]}")
                break
            if abs(pos[dof] - last_pos) > 2:
                last_pos, last_change = pos[dof], t
            if t - ts > 0.5 and t - last_change >= a.stable_s:
                break
            if t - ts > a.timeout_s:
                print(f"  (timeout paso {i})")
                break
        pset = rd(POS_SET)
        summary.append((i, dof, ang, pos0[dof], pos[dof], pset[dof], angl[dof], frc[dof],
                        fmin, fmax, cmax, round(last_change - ts, 2), st[dof]))
        if aborted:
            break
finally:
    try:
        wr(SPEED_SET, orig_speed)
        wr(FORCE_SET, orig_force)
        print(f"restaurado SPEED_SET={rd(SPEED_SET)} FORCE_SET={rd(FORCE_SET)}")
    except Exception as e:
        print(f"!! no se pudo restaurar SPEED/FORCE: {e}")

out = f"{a.outdir}/{a.tag}.csv"
with open(out, "w", newline="") as f:
    w = csv.writer(f)
    w.writerow(["t", "paso", "dof", "angle_cmd", "pos4", "pos5", "ang4", "ang5", "f4", "f5",
                "i4", "i5", "err4", "err5", "st4", "st5"])
    w.writerows(rows)
print(f"\n{'paso':>4} {'dof':>3} {'cmd':>5} {'pos_ini':>7} {'pos_fin':>7} {'POS_SET':>7} "
      f"{'ANG_fin':>7} {'F_fin':>6} {'F_min':>6} {'F_max':>6} {'mA_max':>6} {'t_mov':>6} {'st':>3}")
for s in summary:
    print(" ".join(f"{x:>{w}}" for x, w in zip(s, (4, 3, 5, 7, 7, 7, 7, 6, 6, 6, 6, 6, 3))))
print(f"\nCSV: {out}  ({len(rows)} muestras)")
c.close()
