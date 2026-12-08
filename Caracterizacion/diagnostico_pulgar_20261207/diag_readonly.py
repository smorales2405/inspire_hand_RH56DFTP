"""Diagnóstico SOLO LECTURA de la Inspire RH56DFTP (derecha) por Modbus TCP.

No contiene ninguna llamada de escritura: solo read_holding_registers.
Uso: python3 -I diag_readonly.py [ip] [segundos] [csv_out]
"""
import csv
import statistics as st
import struct
import sys
import time

from pymodbus.client import ModbusTcpClient

IP = sys.argv[1] if len(sys.argv) > 1 else "192.168.124.210"
DUR = float(sys.argv[2]) if len(sys.argv) > 2 else 4.0
OUT = sys.argv[3] if len(sys.argv) > 3 else None
DEV = 1
NAMES = ["Meñique", "Anular", "Medio", "Índice", "Pulgar flex", "Pulgar rot"]

c = ModbusTcpClient(IP, port=6000, timeout=1.0)
if not c.connect():
    sys.exit(f"No conecta a {IP}:6000")


def raw(addr, n):
    try:
        r = c.read_holding_registers(addr, n, DEV)
    except Exception as e:
        return f"EXC {e}"
    if r.isError():
        return f"ERR {r}"
    return list(r.registers)


def s16(regs):
    if not isinstance(regs, list):
        return regs
    return list(struct.unpack(">" + "h" * len(regs), struct.pack(">" + "H" * len(regs), *regs)))


def bytes_hi_first(regs):
    out = []
    for v in regs:
        out += [(v >> 8) & 0xFF, v & 0xFF]
    return out


ERR_BITS = ["rotor bloqueado", "sobretemperatura", "sobrecorriente",
            "operación anómala del motor", "error de comunicación"]


def decode_err(b):
    return ", ".join(n for i, n in enumerate(ERR_BITS) if b & (1 << i)) or "ok"


# ── 1. Registros de configuración / estado (instantánea) ─────────────────
print(f"== Instantánea {IP}  {time.strftime('%Y-%m-%d %H:%M:%S')}")
for a, name in [(1000, "HAND_ID"), (1002, "REDU_RATIO"), (1004, "CLEAR_ERROR"),
                (1005, "SAVE"), (1006, "RESET_PARA"), (1009, "FORCE_CLB")]:
    print(f"  {a} {name:12s} {raw(a, 1)}")
print(f"  1700 IP        {raw(1700, 4)}")

blocks = [(1032, "DEF_SPEED"), (1044, "DEF_FORCE"), (1474, "POS_SET"), (1486, "ANGLE_SET"),
          (1498, "FORCE_SET"), (1522, "SPEED_SET"), (1534, "POS_ACT"), (1546, "ANGLE_ACT"),
          (1582, "FORCE_ACT"), (1594, "CURRENT")]
print(f"\n  {'bloque':10s} " + " ".join(f"{n[:11]:>11s}" for n in NAMES))
for a, name in blocks:
    v = s16(raw(a, 6))
    if isinstance(v, list):
        print(f"  {name:10s} " + " ".join(f"{x:>11d}" for x in v))
    else:
        print(f"  {name:10s} {v}")

for a, name in [(1606, "ERROR"), (1612, "STATUS"), (1618, "TEMP")]:
    r6 = raw(a, 6)
    print(f"\n  {name} raw 6 regs: " + (" ".join(f"0x{x:04X}" for x in r6) if isinstance(r6, list) else str(r6)))
    if isinstance(r6, list):
        b = bytes_hi_first(r6[:3])
        print(f"  {name} bytes (hi-first, SDK Inspire): {b}")
        if name == "ERROR":
            for i, x in enumerate(b[:6]):
                print(f"     {NAMES[i]:12s} 0x{x:02X}  {decode_err(x)}")

# ── 2. Serie temporal (lectura repetida, sin tocar nada) ─────────────────
print(f"\n== Serie temporal {DUR:.1f} s")
rows = []
t0 = time.perf_counter()
while time.perf_counter() - t0 < DUR:
    t = time.perf_counter() - t0
    pos, ang, frc, cur = (s16(raw(a, 6)) for a in (1534, 1546, 1582, 1594))
    er, stt = raw(1606, 3), raw(1612, 3)
    if not all(isinstance(x, list) for x in (pos, ang, frc, cur, er, stt)):
        rows.append({"t": t, "fail": 1})
        continue
    rows.append({"t": t, "pos": pos, "ang": ang, "frc": frc, "cur": cur,
                 "err": bytes_hi_first(er), "st": bytes_hi_first(stt)})
ok = [r for r in rows if "pos" in r]
print(f"  {len(rows)} lecturas, {len(rows) - len(ok)} fallidas, {len(ok) / DUR:.0f} Hz")


def summ(key):
    return [(min(r[key][k] for r in ok), max(r[key][k] for r in ok),
             st.mean(r[key][k] for r in ok)) for k in range(6)]


print(f"\n  {'señal':10s} " + " ".join(f"{n[:11]:>15s}" for n in NAMES))
for key, lab in [("pos", "POS_ACT"), ("ang", "ANGLE_ACT"), ("frc", "FORCE_g"), ("cur", "CURRENT_mA")]:
    s = summ(key)
    print(f"  {lab:10s} " + " ".join(f"{f'{lo}..{hi}':>15s}" for lo, hi, _ in s))
for key, lab in [("err", "ERROR"), ("st", "STATUS")]:
    vals = [sorted({r[key][k] for r in ok}) for k in range(6)]
    print(f"  {lab:10s} " + " ".join(f"{str(v):>15s}" for v in vals))

if OUT and ok:
    with open(OUT, "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["t"] + [f"{k}_{i}" for k in ("POS", "ANGLE", "FORCE", "CURRENT", "ERR", "STATUS") for i in range(6)])
        for r in ok:
            w.writerow([f"{r['t']:.6f}"] + r["pos"] + r["ang"] + r["frc"] + r["cur"] + r["err"][:6] + r["st"][:6])
    print(f"\n  CSV: {OUT}")
c.close()
