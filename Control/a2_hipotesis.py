#!/usr/bin/env python3
"""A2 · metricas de la hipotesis sobre la bitacora cruda del protocolo intercalado.

`a2_comparar.py` trabaja con el indice, que guarda una sola cifra por trial (el
error en la cola de 10 s y el pico). La hipotesis de la tesis pide ademas el
**tiempo de establecimiento** y el error **RMS** en la ventana de sostenimiento,
y esos solo salen de la traza. Este script los calcula sobre la bitacora
`a1_comparar_*.csv` de la misma tanda.

Definiciones (fijadas antes de mirar los numeros por brazo):

- **Trial**: tramo continuo de la bitacora. Entre trials no se registra nada
  mientras se espera la tara, asi que un hueco de mas de 1.5 s separa trials.
  El brazo de cada tramo se toma del indice, en orden.
- **Toma de control**: el lazo la toma cuando la aproximacion alcanza
  `frac-aprox * F*` (el mismo umbral que usa `lazo.py`); el firmware, cuando se
  le manda el angulo objetivo con `FORCE_SET = F*`.
- **Establecimiento**: desde la toma de control hasta la ultima salida de la
  banda `F* +- banda`; si el trial termina fuera, no se establece. La fuerza se
  filtra antes con una mediana de 31 muestras (~0.1 s), para que una lectura
  suelta no fabrique una salida de banda.
- **RMS**: de `F - F*` desde 2 s despues de la toma de control hasta el final.
- **Sobreimpulso**: pico de la fuerza cruda menos `F*`.

Uso:
    .venv/bin/python Control/a2_hipotesis.py \\
        Control/data/a1_comparar_20260919_191452.csv \\
        Control/data/a2_intercalado_dof4_F250.csv --dof 4
"""
from __future__ import annotations

import argparse
import csv
import statistics
import sys

from a2_comparar import permutacion

COLUMNA = {4: 'T', 3: 'I', 2: 'M'}   # dof -> sufijo de la bitacora (F_T, cmd_T, ...)
G_A_N = 9.80665e-3


def lee_bitacora(ruta, dof):
    suf = COLUMNA[dof]
    t, f, c = [], [], []
    with open(ruta, newline='') as fh:
        for r in csv.DictReader(fh):
            if not r[f'F_{suf}'] or not r[f'cmd_{suf}']:
                continue
            t.append(float(r['t']))
            f.append(float(r[f'F_{suf}']))
            c.append(float(r[f'cmd_{suf}']))
    return t, f, c


def trials(t, hueco):
    ini = 0
    for i in range(1, len(t)):
        if t[i] - t[i - 1] > hueco:
            yield ini, i
            ini = i
    yield ini, len(t)


def mediana_movil(x, n):
    p = n // 2
    return [statistics.median(x[max(0, i - p):i + p + 1]) for i in range(len(x))]


def analiza_trial(t, f, c, brazo, args):
    t = [x - t[0] for x in t]
    fs = mediana_movil(f, args.filtro)
    # el trial arranca con el primer comando por debajo de la pre-posicion
    i_cmd = next(i for i, x in enumerate(c) if x < c[0])
    if brazo == 'lazo':
        umbral = args.frac_aprox * args.ref
        i_on = next(i for i in range(i_cmd, len(t)) if fs[i] >= umbral)
    else:
        i_on = i_cmd
    t_on = t[i_on]
    lo, hi = args.ref - args.banda, args.ref + args.banda
    fuera = [i for i in range(i_on, len(t)) if not lo <= fs[i] <= hi]
    if not fuera:
        ts = 0.0
    elif fuera[-1] == len(t) - 1:
        ts = None
    else:
        ts = t[fuera[-1] + 1] - t_on
    ventana = [f[i] - args.ref for i in range(len(t)) if t[i] >= t_on + 2.0]
    rms = (sum(e * e for e in ventana) / len(ventana)) ** 0.5
    sobre = max(f[i_cmd:]) - args.ref
    return dict(ts=ts, rms=rms, sobre=sobre)


def lee_brazos(ruta):
    with open(ruta, newline='') as fh:
        return [r['brazo'] for r in csv.DictReader(fh)]


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__,
                                formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument('bitacora', help='a1_comparar_*.csv de la tanda')
    p.add_argument('indice', help='a2_intercalado_*.csv de la misma tanda')
    p.add_argument('--dof', type=int, default=4, choices=sorted(COLUMNA))
    p.add_argument('--ref', type=float, default=250.0)
    p.add_argument('--banda', type=float, default=30.0,
                   help='banda de establecimiento en g. 30 g ~ 0.3 N, el error de la hipotesis')
    p.add_argument('--frac-aprox', type=float, default=0.6)
    p.add_argument('--hueco', type=float, default=1.5)
    p.add_argument('--filtro', type=int, default=31)
    args = p.parse_args(argv)

    t, f, c = lee_bitacora(args.bitacora, args.dof)
    brazos = lee_brazos(args.indice)
    tramos = list(trials(t, args.hueco))
    if len(tramos) != len(brazos):
        print(f"la bitacora tiene {len(tramos)} tramos y el indice {len(brazos)} trials: "
              "no son la misma tanda, o hubo un corte")
        return 1

    res = {'firmware': [], 'lazo': []}
    print(f" n  brazo      establec.   RMS     sobreimpulso")
    for k, ((a, b), brazo) in enumerate(zip(tramos, brazos), 1):
        m = analiza_trial(t[a:b], f[a:b], c[a:b], brazo, args)
        res[brazo].append(m)
        ts = 'no entra' if m['ts'] is None else f"{m['ts']:.2f} s"
        print(f"{k:2d}  {brazo:9s} {ts:>9s}  {m['rms']:5.1f} g  {m['sobre']:+6.0f} g")

    print(f"\nBanda +-{args.banda:.0f} g sobre F* = {args.ref:.0f} g")
    for b in ('firmware', 'lazo'):
        v = res[b]
        ts = [x['ts'] for x in v if x['ts'] is not None]
        rms = [x['rms'] for x in v]
        so = [x['sobre'] for x in v]
        lin = f"  {b:9s} establecimiento "
        lin += (f"mediana {statistics.median(ts):.2f} s ({min(ts):.2f}-{max(ts):.2f}), "
                if ts else "ninguno, ")
        lin += f"{len(ts)}/{len(v)} entran y se quedan"
        print(lin)
        print(f"  {'':9s} RMS mediana {statistics.median(rms):.1f} g "
              f"({min(rms):.1f}-{max(rms):.1f}) = {statistics.median(rms) * G_A_N:.2f} N")
        print(f"  {'':9s} sobreimpulso mediana {statistics.median(so):+.1f} g "
              f"({min(so):+.0f} a {max(so):+.0f})")
    rl = [x['rms'] for x in res['lazo']]
    rf = [x['rms'] for x in res['firmware']]
    sl = statistics.median([x['sobre'] for x in res['lazo']])
    sf = statistics.median([x['sobre'] for x in res['firmware']])
    pv, exacta = permutacion(rl, rf)
    print(f"\n  RMS: p = {pv:.4f} ({'exacta' if exacta else 'Monte Carlo'})")
    if sf > 0:
        print(f"  reduccion del sobreimpulso (medianas): {100 * (1 - sl / sf):.0f} %")
    return 0


if __name__ == '__main__':
    sys.exit(main())
