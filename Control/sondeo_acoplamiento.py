"""Acepta o rechaza el montaje de `block1` como actuador de perturbacion.

El 27-10-2026 se desmonto y remonto el bloque, y el acoplamiento soporte->pulgar
se derrumbo de **1.75 g/u a 0.72 g/u**; un segundo reasentamiento dio **0.17 g/u
en una pasada y 0.60 en la siguiente**. Con eso las amplitudes 16/28/40 u del
articulo entregan +7/+18/+29 g en vez de +20/+43/+70, y las dos primeras caen por
debajo de la banda muerta de 24 g: la tanda de 68 min sale vacia.

Asi que el montaje no se da por bueno a ojo. Tres criterios, medidos:

1. **Transmision** — al flexionar el soporte, lo que gana el pulgar frente a lo
   que cambian los cuatro. Si el soporte carga y el pulgar no, el bloque pivota
   en vez de trasladarse.
2. **Sin meseta** — del primer contacto a la consigna en unas decenas de counts.
   Escorado, el pulgar recorria 180 counts a fuerza constante: el bloque cede.
3. **Acoplamiento y repetibilidad** — >= `--min-gu` g/u, y dos pasadas que
   coincidan. Un actuador que da +7 g una vez y +24 la siguiente no sirve a
   ninguna amplitud, que es lo que invalida tambien la opcion de reescalar.

La repetibilidad se mide abriendo la mano entre pasadas: es justo el ciclo que
reasienta el bloque.

**Los tres criterios son DIFERENCIALES, y tiene que ser asi.** La primera version
juzgaba el reparto por las cuatro fuerzas absolutas del soporte, y estaba mal: la
tara se toma con la mano abierta y la medida con el soporte flexionado, asi que
cada lectura arrastra el offset de pose que documenta `Caracterizacion/exp5` —
hasta +331 g en el anular con la mano vacia. Esa comparacion dio un reparto de
81x donde el real era 14x. Un offset constante a pose fija se cancela en una
resta, de modo que lo que se compara aqui son siempre cambios, nunca niveles.
"""
from __future__ import annotations

import argparse
import os
import statistics
import sys
import time

sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', 'Caracterizacion'))

from hand_modbus import (                                    # noqa: E402
    HandModbus, NDOF, ANGLE_SET, FORCE_SET, SPEED_SET,
    POS_ACT, FORCE_ACT, DOF_NAMES,
)

SOPORTE = [0, 1, 2, 3]      # menique, anular, medio, indice
PULGAR, ROT = 4, 5
FSET_ABRIR = 3000


def vec(cmds):
    """Bloque ANGLE_SET; el resto en -1, que la mano lee como «no tocar»."""
    v = [-1] * NDOF
    for d, a in cmds.items():
        v[d] = int(a)
    return v


def main(argv=None):
    p = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument('--ip', default='192.168.124.210')
    p.add_argument('--port', type=int, default=6000)
    p.add_argument('--device-id', type=int, default=1)
    p.add_argument('--soporte', type=int, default=950,
                   help='ANGLE_SET de los 4 dedos; pre-flexionarlos deja margen de perturbar')
    p.add_argument('--rot', type=int, default=0,
                   help='ancla la rotacion del pulgar; sin anclar describe otra trayectoria')
    p.add_argument('--fuerza', type=float, default=250.0, help='consigna de trabajo, g')
    p.add_argument('--desde', type=int, default=520, help='ANGLE donde arranca la rampa')
    p.add_argument('--paso', type=int, default=6)
    p.add_argument('--suelo', type=int, default=120, help='ANGLE minimo de la rampa')
    p.add_argument('--pasos', default='8,16,24,32,40', help='flexiones del soporte, u')
    p.add_argument('--repite', type=int, default=2, help='pasadas, abriendo la mano entre ellas')
    p.add_argument('--techo', type=float, default=600.0, help='aborta si el pulgar pasa de aqui')
    p.add_argument('--tara-s', type=float, default=12.0)
    # Criterios de aceptacion
    p.add_argument('--min-gu', type=float, default=1.5, help='g/u minimo en el paso mayor')
    p.add_argument('--min-transmision', type=float, default=0.30,
                   help='fraccion minima del cambio total de fuerza que llega al pulgar')
    p.add_argument('--max-meseta', type=int, default=80,
                   help='counts maximos del contacto a la consigna')
    p.add_argument('--max-dispersion', type=float, default=0.20,
                   help='discrepancia relativa maxima entre pasadas')
    p.add_argument('--sin-abrir', action='store_true',
                   help='entre pasadas NO abre la mano: el soporte sigue a 950 y solo '
                        'se retrae el pulgar. Aisla si el bloque se reasienta al abrir')
    p.add_argument('--dofs-pert', default='0,1,2,3',
                   help='que dedos FLEXIONAN como perturbacion. Los demas del soporte '
                        'siguen sosteniendo el bloque, quietos. El anular (1) tiene una '
                        'precarga anomala (exp5) y pierde contacto a mitad de curva')
    p.add_argument('--abrir-todo', action='store_true',
                   help='abre la mano ENTERA entre pasadas. Por defecto solo se retrae '
                        'el pulgar, porque al abrir el soporte el bloque se reasienta '
                        'y el acoplamiento cambia 3x entre pasadas (medido 24-11)')
    p.add_argument('--asistir', action='store_true',
                   help='no mide nada: deja el soporte quieto y imprime las cuatro '
                        'cargas en vivo para colocar el bloque a mano')
    a = p.parse_args(argv)
    pasos = [int(x) for x in a.pasos.split(',')]
    pert = [int(x) for x in a.dofs_pert.split(',')]

    h = HandModbus.open_tcp(a.ip, a.port, a.device_id, 1.0)

    def abre():
        h.write_block(FORCE_SET, [FSET_ABRIR] * NDOF)
        h.write_block(SPEED_SET, [300] * NDOF)
        h.write_block(ANGLE_SET, [1000] * NDOF)
        time.sleep(1.2)

    def medias(n=15):
        """Mediana de las seis fuerzas y del POS del pulgar."""
        ff, pp = [[] for _ in range(NDOF)], []
        for _ in range(n):
            f, pos = h.read_block(FORCE_ACT), h.read_block(POS_ACT)
            for d in range(NDOF):
                ff[d].append(f[d])
            pp.append(pos[PULGAR])
        return [statistics.median(x) for x in ff], statistics.median(pp)

    pasadas = []
    try:
        print(f"  temps: {h.read_temps()}")
        abre()
        print(f"  mano abierta y descargada; {a.tara_s:.0f} s para que el cero se asiente...")
        time.sleep(a.tara_s)
        cero = list(h.read_block(FORCE_ACT))
        print(f"  cero: {cero}")

        if a.asistir:
            # El soporte se queda QUIETO y el pulgar abierto: no se manda ningun
            # movimiento mientras la persona tiene las manos en el bloque.
            h.write_block(SPEED_SET, [60] * NDOF)
            h.write_block(ANGLE_SET, vec({d: a.soporte for d in SOPORTE}))
            time.sleep(2.5)
            print(f"\n  soporte quieto en {a.soporte}, pulgar abierto. NO se manda")
            print("  ningun movimiento mas: coloca el bloque y mira los numeros.")
            print("  La PRIMERA lectura se toma como referencia a esta pose, asi que")
            print("  arranca con el bloque QUITADO y colocalo despues.")
            print("  Objetivo: que las cuatro CAMBIEN al apoyar el bloque. El nivel")
            print("  absoluto no dice nada: lleva el offset de pose de exp5 (el anular")
            print("  marca +331 g con la mano vacia).   Ctrl-C para salir.\n")
            vacio = None
            try:
                while True:
                    f, _ = medias(7)
                    neto = [f[d] - cero[d] for d in SOPORTE]
                    if vacio is None:
                        vacio = list(neto)
                        print(f"  referencia a esta pose, SIN bloque: "
                              + '  '.join(f"{DOF_NAMES[d][:3]} {vacio[i]:>4.0f}"
                                          for i, d in enumerate(SOPORTE)) + "\n")
                    dl = [neto[i] - vacio[i] for i in range(len(SOPORTE))]
                    barras = '  '.join(
                        f"{DOF_NAMES[d][:3]} {dl[i]:>+5.0f}" for i, d in enumerate(SOPORTE))
                    tocan = sum(1 for x in dl if abs(x) >= 25)
                    print(f"\r  {'OK ' if tocan == 4 else '   '}{barras}   "
                          f"apoyan {tocan}/4", end='', flush=True)
                    time.sleep(0.4)
            except KeyboardInterrupt:
                print("\n")
            return 0

        for k in range(1, a.repite + 1):
            print(f"\n{'=' * 64}\n  PASADA {k}/{a.repite}")
            if k > 1 and a.sin_abrir:
                # Solo el pulgar se retira; el soporte nunca suelta el bloque,
                # asi que el bloque no puede reasentarse entre pasadas.
                h.write_block(SPEED_SET, [300] * NDOF)
                h.write_block(ANGLE_SET, vec({PULGAR: 1000, ROT: a.rot}))
                time.sleep(3.0)
            elif k > 1:
                abre()
                time.sleep(3.0)
            h.write_block(SPEED_SET, [60] * NDOF)
            h.write_block(ANGLE_SET, vec({d: a.soporte for d in SOPORTE} | {ROT: a.rot}))
            time.sleep(2.5)

            # ── rampa del pulgar ──────────────────────────────────────────
            h.write_block(ANGLE_SET, vec({PULGAR: a.desde, ROT: a.rot}))
            time.sleep(2.0)
            ang, contacto, onset = a.desde, None, None
            while ang > a.suelo:
                f = statistics.median(
                    [h.read_block(FORCE_ACT)[PULGAR] for _ in range(9)]) - cero[PULGAR]
                if f > a.techo:
                    raise RuntimeError(f"ABORTA: pulgar en {f:.0f} g")
                # El onset se toma la PRIMERA vez que la fuerza se despega del
                # cero de forma sostenida; antes de eso la lectura todavia
                # arrastra el transitorio del viaje desde mano abierta.
                if onset is None and f > 50 and ang < a.desde - 3 * a.paso:
                    onset = ang
                if f >= a.fuerza:
                    contacto = ang
                    break
                ang -= a.paso
                h.write_block(ANGLE_SET, vec({PULGAR: ang, ROT: a.rot}))
                time.sleep(0.45)
            if contacto is None:
                print(f"  !! no se alcanzaron {a.fuerza:.0f} g antes de ANGLE {a.suelo}")
                return 1
            meseta = (onset - contacto) if onset else None
            time.sleep(1.0)

            f0, pos0 = medias()
            neto0 = [f0[d] - cero[d] for d in range(NDOF)]
            sop = [neto0[d] for d in SOPORTE]
            print(f"    punto de trabajo ANGLE={contacto}  F={neto0[PULGAR]:.0f} g  "
                  f"POS={pos0:.0f}")
            print(f"    contacto en ANGLE {onset}  ->  meseta de "
                  f"{meseta if meseta is not None else '?'} counts")
            # Lectura BRUTA: lleva el offset de pose de exp5, asi que no se
            # juzga nada con ella. Se imprime solo como diagnostico.
            print("    soporte, lectura bruta (con offset de pose): " + '  '.join(
                f"{DOF_NAMES[d][:3]} {neto0[d]:.0f}" for d in SOPORTE))

            # ── curva de acoplamiento ─────────────────────────────────────
            print(f"\n    {'soporte':>8} {'F pulgar':>9} {'delta':>7} {'g/u':>6} "
                  f"{'dPOS':>6}   cambio del soporte (Men Anu Med Ind)")
            curva, dsop = {}, {}
            for u in pasos:
                h.write_block(ANGLE_SET, vec({d: a.soporte - u for d in pert}))
                time.sleep(1.6)
                fu, posu = medias()
                netu = fu[PULGAR] - cero[PULGAR]
                if netu > a.techo:
                    print(f"    ABORTA: {netu:.0f} g supera el techo")
                    break
                curva[u] = netu - neto0[PULGAR]
                dsop[u] = [fu[d] - f0[d] for d in SOPORTE]
                print(f"    {-u:>8d} {netu:>9.0f} {curva[u]:>+7.0f} "
                      f"{curva[u] / u:>+6.2f} {posu - pos0:>+6.0f}   "
                      + '  '.join(f"{x:>+5.0f}" for x in dsop[u]))
            pasadas.append(dict(contacto=contacto, meseta=meseta, sop=sop,
                                curva=curva, dsop=dsop))
    finally:
        try:
            abre()
            print("\n  mano abierta.")
        except Exception as e:
            print(f"\n  !! no se pudo abrir: {e}")
        h.close()

    # ── veredicto ─────────────────────────────────────────────────────────
    if not pasadas:
        return 1
    print(f"\n{'=' * 64}\n  VEREDICTO")
    u_max = max(pasos)
    gu = [p['curva'].get(u_max, 0.0) / u_max for p in pasadas]
    ok = []

    # Transmision: de todo lo que se movio en la mano al perturbar, que
    # fraccion llego al pulgar. Diferencial, asi que el offset de pose se va.
    trans = []
    for p in pasadas:
        d = p['dsop'].get(u_max)
        if d is None:
            continue
        movido = abs(p['curva'].get(u_max, 0.0)) + sum(abs(x) for x in d)
        if movido > 1:
            trans.append(abs(p['curva'][u_max]) / movido)
    peor_trans = min(trans) if trans else 0.0
    c1 = peor_trans >= a.min_transmision
    ok.append(c1)
    print(f"  1. transmision  {100 * peor_trans:>5.0f} %   (minimo "
          f"{100 * a.min_transmision:.0f} %)   {'OK' if c1 else 'FALLA'}")

    mes = [p['meseta'] for p in pasadas if p['meseta'] is not None]
    peor_mes = max(mes) if mes else None
    c2 = peor_mes is not None and peor_mes <= a.max_meseta
    ok.append(c2)
    print(f"  2. meseta       {peor_mes if peor_mes is not None else '?':>6} c   "
          f"(limite {a.max_meseta} c)   {'OK' if c2 else 'FALLA'}")

    c3 = min(gu) >= a.min_gu
    ok.append(c3)
    print(f"  3. acoplamiento {min(gu):>6.2f} g/u (minimo {a.min_gu:.2f})"
          f"   {'OK' if c3 else 'FALLA'}"
          + ("   [" + ', '.join(f"{g:.2f}" for g in gu) + "]" if len(gu) > 1 else ""))

    if len(pasadas) > 1:
        # Sobre CADA amplitud, no solo la mayor: la version anterior daba 14 %
        # OK mientras el escalon de 24 u variaba 4x entre pasadas.
        peor_u, peor_d = None, 0.0
        for u in pasos:
            vs = [p['curva'][u] for p in pasadas if u in p['curva']]
            if len(vs) < 2 or max(abs(v) for v in vs) < 10:
                continue            # por debajo de 10 g la relativa no dice nada
            d = (max(vs) - min(vs)) / max(abs(statistics.mean(vs)), 1e-9)
            if d > peor_d:
                peor_u, peor_d = u, d
        c4 = peor_d <= a.max_dispersion
        ok.append(c4)
        print(f"  4. repetible    {100 * peor_d:>5.0f} %   (limite "
              f"{100 * a.max_dispersion:.0f} %)   {'OK' if c4 else 'FALLA'}"
              f"   peor en {peor_u} u")

    print(f"\n  >> MONTAJE {'ACEPTADO' if all(ok) else 'RECHAZADO'}")
    return 0 if all(ok) else 2


if __name__ == '__main__':
    sys.exit(main())
