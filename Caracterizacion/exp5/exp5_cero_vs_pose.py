"""Curva de cero contra pose, por DOF, con la mano VACIA.

Lo que mide: cuanta fuerza publica cada dedo por el solo hecho de estar
flexionado, sin nada que tocar. Es el offset que hay que restar a cualquier
lectura tomada fuera de la pose en que se taro.
"""
import csv, os, statistics, sys, time
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..'))
from hand_modbus import (HandModbus, NDOF, ANGLE_SET, FORCE_SET, SPEED_SET,
                         POS_ACT, FORCE_ACT, DOF_NAMES)

ROT = 5
# El pulgar trabaja hasta ~230; los de soporte solo usan 910-950, pero se
# barren mas para ver la forma de la curva.
RANGO = {0: 500, 1: 500, 2: 500, 3: 500, 4: 200, 5: 400}
h = HandModbus.open_tcp('192.168.124.210', 6000, 1, 1.0)
filas = []
try:
    for d in range(NDOF):
        h.write_block(FORCE_SET, [3000] * NDOF)
        h.write_block(SPEED_SET, [300] * NDOF)
        h.write_block(ANGLE_SET, [1000] * NDOF)
        time.sleep(2.0)
        time.sleep(12)
        base = statistics.median([h.read_block(FORCE_ACT)[d] for _ in range(15)])
        print(f"\n  {DOF_NAMES[d]}  (reposo {base:+.0f} g)")
        print(f"    {'ANGLE':>6} {'POS':>6} {'FORCE':>7} {'offset':>7}")
        h.write_block(SPEED_SET, [40] * NDOF)
        fin = RANGO[d]
        angs = list(range(1000, fin - 1, -(1000 - fin) // 8))
        for ang in angs:
            v = [-1] * NDOF
            v[d] = ang
            if d == 4:
                v[ROT] = 0          # el pulgar exige la rotacion anclada
            h.write_block(ANGLE_SET, v)
            time.sleep(1.5)
            f = statistics.median([h.read_block(FORCE_ACT)[d] for _ in range(11)])
            p = statistics.median([h.read_block(POS_ACT)[d] for _ in range(5)])
            print(f"    {ang:>6} {p:>6.0f} {f:>7.0f} {f - base:>+7.0f}")
            filas.append(dict(dof=d, nombre=DOF_NAMES[d], angle=ang, pos=p,
                              force=f, base=base, offset=f - base))
finally:
    h.write_block(FORCE_SET, [3000] * NDOF)
    h.write_block(SPEED_SET, [300] * NDOF)
    h.write_block(ANGLE_SET, [1000] * NDOF)
    time.sleep(1.0)
    h.close()
    out = os.path.join(os.path.dirname(os.path.abspath(__file__)),
                       'data', 'offset_pose_vacio.csv')
    if filas:
        with open(out, 'w', newline='') as fh:
            w = csv.DictWriter(fh, fieldnames=list(filas[0]))
            w.writeheader(); w.writerows(filas)
        print(f"\n  guardado: {out}")
    print("  mano abierta.")
