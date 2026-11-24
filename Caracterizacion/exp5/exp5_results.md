# Exp 5 · El cero de fuerza depende de la pose

## Cómo apareció

No se buscaba. El 24-11-2026, verificando el reasentamiento de `block1` como
actuador de perturbación, el usuario observó que **el anular marcaba más de 300 g
con el bloque desmontado**. El criterio de reparto del sondeo de montaje estaba
construido sobre esas lecturas, así que había que explicarlo antes de seguir.

## Lo que es, y lo que no

| | |
|---|---|
| ¿Sensor averiado? | **No.** En reposo, mano abierta, el anular da mediana 5 g con ruido ±1. |
| ¿Fallo declarado? | **No.** `ERROR` (1606) lee cero en los seis actuadores. |
| ¿Deriva térmica? | **No.** Ya medido: 32→42 °C mueve el cero ±0.08 N. |
| ¿Transitorio de asentamiento? | **No.** Ver abajo. |

**Es un offset estático que aparece al flexionar.** Flexionando el anular a
`ANGLE` 950 sin nada que tocar:

| t tras el movimiento | 0 s | 1 s | 5 s | 20 s | 60 s | 90 s |
|---|---|---|---|---|---|---|
| **Anular** | −23 g | **+358** | +349 | +344 | +341 | **+340** |
| **Índice** | −13 g | +60 | +62 | +64 | +64 | +65 |

Aparece en menos de 1 s y en 90 s decae 18 g, un 5 %. No es deriva: es la
tensión del tren de transmisión —precarga del muelle de retorno incluida— que el
sensor lee como fuerza. El registro no distingue tensión interna de contacto
externo.

## Curvas de offset contra pose, mano vacía

`exp5_cero_vs_pose.py`, los seis DOF, tara con la mano abierta y ≥12 s de reposo
antes de cada barrido (el mismo procedimiento de tara que usa todo el proyecto).
Datos en `data/offset_pose_vacio.csv`.

### Los cuatro dedos de soporte · un escalón, no una rampa

| `ANGLE` | 1000 | 937 | 874 | 811 | 748 | 685 | 622 | 559 |
|---|---|---|---|---|---|---|---|---|
| Meñique | 0 | **+51** | +49 | +49 | +53 | +59 | +69 | +74 |
| **Anular** | 0 | **+331** | +315 | +309 | +302 | +293 | +251 | +285 |
| Medio | 0 | **+74** | +69 | +62 | +58 | +58 | +53 | +54 |
| Índice | 0 | **+82** | +78 | +70 | +67 | +62 | +59 | +60 |

El offset **salta casi todo su valor en el primer escalón de flexión** y después
se queda plano o baja despacio. No es proporcional al ángulo: es el precio de
engranar el tren, no de flexionar más.

> **El anular es anómalo: 331 g contra los 51–82 g de sus tres vecinos**, cuatro
> a seis veces más al mismo ángulo. Su lectura en reposo es limpia, así que no es
> el sensor. Apunta a una precarga mecánica mayor en ese dedo —muelle más duro,
> tendón mal asentado o ligadura—. Fuera del alcance del artículo, que es
> pulgar, pero **es el dedo sobre el que se apoyaba `block1`**.

### El pulgar · rampa monótona, y es el que importa

| `ANGLE` | 1000 | 900 | 800 | 700 | 600 | 500 | 400 | 300 | 200 |
|---|---|---|---|---|---|---|---|---|---|
| **Pulgar flex.** | −62 | −41 | −24 | −8 | +34 | +58 | **+69** | **+91** | **+107** |

El pulgar se comporta distinto de los cuatro: **sube de forma suave y monótona**
a lo largo de todo el recorrido, sin escalón inicial. En su rango de trabajo
—`ANGLE` ≈ 230–460 en el montaje `block1`— el offset vale **+70 a +100 g**.

La rotación del pulgar da +294 g planos desde el primer escalón, y explica el
−220 g de reposo que se venía viendo en ese canal. No es portante y va anclada,
así que no contamina al DOF 4, que tiene sensor propio.

## Qué invalida

**El reparto de carga que midió el sondeo de montaje.** Taraba con la mano
abierta y medía con el soporte a 950, así que lo que se leyó como «carga del
anular, 163 g» era el offset de flexión (~331 g) menos lo que el bloque descarga.
Con la referencia correcta —fuerza con bloque menos fuerza a la misma pose sin
bloque— las cargas son **negativas**, que es lo que debe dar un peso apoyado
encima empujando los dedos hacia la extensión:

| | meñique | anular | medio | índice |
|---|---|---|---|---|
| carga real de `block1` | ≈ −38 g | ≈ −170 g | ≈ −12 g | ≈ −85 g |

El reparto sigue siendo desigual, pero es 14×, no los 81× que reportó el
criterio mal referido.

**Consecuencia para el sondeo de montaje:** el criterio de reparto era el único
**absoluto** de los cuatro, y es el único que cae. Los otros tres —meseta,
acoplamiento y repetibilidad— son **diferenciales** y sobreviven intactos, porque
un offset constante a pose fija se cancela en una resta.

## Qué pone en duda del artículo

Las afirmaciones centrales son **diferencias a pose casi fija** —residual tras la
perturbación, sobreimpulso, error RMS en torno a la consigna— y el `POS` del
pulgar se mueve 0–2 counts durante un hold. Un offset constante se cancela en
todas ellas. **El cuerpo del resultado aguanta.**

Lo que no se cancela son los **niveles absolutos**. `F* = 250 g` es 250 g de
registro en una pose cuyo offset vacío es +70 a +100 g. Si ese término se sumara
linealmente bajo carga, la fuerza de contacto real estaría más cerca de 150–180 g
y todos los newtons absolutos del artículo estarían sobreestimados en torno a un
30 %.

> **El condicional es deliberado y no se puede resolver con estos datos.** El
> offset se midió **sin nada que tocar**. Bajo carga la tensión del tren la
> domina la fuerza externa, y no está dicho que los dos términos se sumen. Lo que
> decide la cuestión es exactamente la **calibración estática contra los pesos de
> 1.23 y 3.92 N** que el artículo tiene pendiente en la línea 95.

Eso cambia la prioridad de esa pendiente. Hasta ahora era la más barata y la más
fundamental por trazabilidad; ahora además es **la única que puede medir el
tamaño de este sesgo**. Deja de ser aplazable al final.

Un caveat adicional de método: la misma `ANGLE` 1000 dio **+44 g** asentada y
**−18 g** llegando desde un barrido, 62 g de diferencia. Hay **dependencia del
camino** además de la pose, así que estas curvas valen como orden de magnitud y
sentido, no como tabla de corrección.

## Pendiente

- **Calibración estática** contra pesos conocidos, que es lo que convierte esto
  de un hallazgo en una corrección aplicable. Bloqueada: faltan pesas y soportes.
- **Repetir la curva del pulgar bajo carga conocida** para ver si el offset se
  suma o lo absorbe la fuerza externa.
- **Mirar el anular**: 4–6× la precarga de sus vecinos es un síntoma mecánico.
