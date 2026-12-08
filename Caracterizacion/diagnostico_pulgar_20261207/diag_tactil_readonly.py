"""Táctil SOLO LECTURA: resumen por zona (5 frames) para ver si algo presiona.

Sin escrituras Modbus. Uso: python3 diag_tactil_readonly.py [ip]
"""
import struct
import sys

from pymodbus.client import ModbusTcpClient

IP = sys.argv[1] if len(sys.argv) > 1 else "192.168.124.210"
ZONES = [
    ("Meñique Punta", 3000, 9), ("Meñique Distal", 3018, 96), ("Meñique Palmar", 3210, 80),
    ("Anular Punta", 3370, 9), ("Anular Distal", 3388, 96), ("Anular Palmar", 3580, 80),
    ("Medio Punta", 3740, 9), ("Medio Distal", 3758, 96), ("Medio Palmar", 3950, 80),
    ("Índice Punta", 4110, 9), ("Índice Distal", 4128, 96), ("Índice Palmar", 4320, 80),
    ("Pulgar Punta", 4480, 9), ("Pulgar Distal", 4498, 96), ("Pulgar Medio", 4690, 9),
    ("Pulgar Palmar", 4708, 96), ("Palma", 4900, 112),
]
c = ModbusTcpClient(IP, port=6000, timeout=1.0)
if not c.connect():
    sys.exit("sin conexión")


def zone(addr, n):
    r = c.read_holding_registers(addr, n, 1)
    if r.isError():
        return None
    return list(struct.unpack(">" + "h" * n, struct.pack(">" + "H" * n, *r.registers)))


print(f"{'zona':16s} {'n':>4s} {'max':>6s} {'media':>7s} {'n>0':>5s} {'n>200':>6s}")
for name, a, n in ZONES:
    frames = [zone(a, n) for _ in range(5)]
    frames = [f for f in frames if f]
    if not frames:
        print(f"{name:16s} lectura fallida")
        continue
    mean_tax = [sum(f[i] for f in frames) / len(frames) for i in range(n)]
    print(f"{name:16s} {n:4d} {max(mean_tax):6.0f} {sum(mean_tax) / n:7.1f} "
          f"{sum(v > 0 for v in mean_tax):5d} {sum(v > 200 for v in mean_tax):6d}")
c.close()
