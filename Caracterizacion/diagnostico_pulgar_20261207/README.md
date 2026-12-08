# Diagnóstico del pulgar derecho tras el golpe (2026-12-07)

Mano RH56DFTP **derecha**, Modbus TCP `192.168.124.210:6000`. El informe completo de estado
(con fotos) está fuera del repo, en `~/Documents/Inspire RH56DFTP/`.

## Archivos

| Archivo | Qué hace |
|---|---|
| `diag_readonly.py` | Foto de todos los registros + serie temporal. **Solo lectura.** `python3 diag_readonly.py [ip] [s] [csv]` |
| `diag_tactil_readonly.py` | Resumen por zona de los 17 táctiles. **Solo lectura.** |
| `prueba_pulgar.py` | Movimiento controlado de los DOF 4/5: un DOF a la vez, `--speed`, `--force-set`, aborto por ERROR o fuerza; restaura SPEED/FORCE al salir. CSV en `data/`. |
| `tactil_pulgar_barrido.py` | Barrido táctil (solo lectura) de las 4 zonas del pulgar + la punta del índice como control; avisa qué presionar y compara cada taxel con la Fase 0 (julio). |
| `informe_md_a_pdf.py` | Convierte el informe Markdown a PDF (markdown-it-py → LaTeX → xelatex). |
| `figura_fuerza_posicion.py` | `figuras/fuerza_vs_pos_pulgar.png` (FORCE_ACT(4) contra POS_ACT(4)) y `figuras/corriente_pulgar.png` (corrientes de flexión, extensión y giro): derecha dañada frente a la izquierda sana y a la derecha en sept.; imprime la tabla de corrientes por zona. |

| Datos (`data/`) | Condición |
|---|---|
| `d0_solo_lectura_reposo.csv` | Solo lectura, antes de mover nada (pulgar sin objetivo, ANGLE_SET −1). |
| `d1_solo_lectura_rot0_flex0.csv` | Solo lectura con los comandos que dejó el usuario (rot 0, flex 0): flex trabada en POS 962 con +488 g. |
| `t1_flex_rot0.csv` | Rot 0: flex 1000 → 0 → 1000, v=100, FORCE_SET 600. |
| `t2_flex_rot1000.csv` | Flex 750, rot 0 → 1000, luego flex 1000 → 0 → 1000 (v=100, FORCE_SET 600). |
| `t3_reposo.csv` | Rot 1000: flex 500 → 750, postura de reposo sin carga (+6 g). |
| `t4_flex_lenta_820_rot1000.csv` | Rot 1000: flex lenta (v=50) de POS 501 a 821, borde del tope. |
| `t5_reposo_final.csv` | Vuelta a la postura de reposo (flex 500 → 750, rot 1000): −1 g. |
| `tactil_pulgar_20261207_214555*.csv` | Barrido táctil 1, sin control: pulgar 0/210. |
| `tactil_pulgar_control_antes*.csv` | Con control: índice 9/9 (subida 2652), pulgar 0/210. |
| `tactil_pulgar_control_tras_reinicio*.csv` | Igual, tras apagar y encender la mano: índice 8/9, pulgar 0/210. |
| `izq_d0_solo_lectura.csv` | **Mano izquierda sana** (192.168.124.211), solo lectura inicial. |
| `izq_t1_flex_rot0.csv` | Izquierda: flex 750, giro 1000 → 0, flex 1000 → 0 → 1000 (v=100, FORCE_SET 600). |
| `izq_t2_flex_rot1000.csv` | Izquierda: flex 750, giro 0 → 1000, flex 1000 → 0 → 1000 → 0 (deja la mano como estaba). |

## Resultado en una línea

Actuadores y sensores de posición y fuerza sanos. Los daños son mecánicos y hay dos: la base de la
falange proximal roza la palma al extender con rotación 0 (−820 g y el doble de corriente que la izquierda
sana; con rotación 1000 la extensión es normal) y hay un tope duro de
flexión en POS ≈ 820 (antes llegaba a 1103) que no depende de la rotación ni carga el eje de
rotación, así que está en la articulación de la base del pulgar. Además, **los táctiles del pulgar no dan
señal** (las 4 zonas leen 0 aun presionadas, también tras reiniciar; el índice de control sí responde).

## Repetir tras la reparación

```bash
cd Caracterizacion/diagnostico_pulgar_20261207
python3 prueba_pulgar.py --steps 4:1000,4:0,4:1000 --tag post_rot0            # con la rotación en 0
python3 prueba_pulgar.py --steps 4:750,5:1000,4:1000,4:0,4:1000 --tag post_rot1000
```

Criterios de aceptación, de las dos referencias sanas (la derecha en sept. 2026: Exp 1 TCP y `pose_check`;
la izquierda, hoy, con este mismo protocolo):
- flexión libre hasta POS ≈ 1100–1130 con ANGLE_SET 0 (derecha sept. 1103, izquierda 1129), sin subida brusca;
- a media carrera (POS 400–700), fuerza casi plana y semiancho de histéresis ~45–70 g (izquierda);
- con rotación 0, extremo extendido de −340 g o menos (izquierda; la derecha daba −62 g en sept.) y
  corriente de extensión ~110–150 mA a media carrera (izquierda);
- variación de FORCE_ACT(5) al mover la flexión de 100–150 g o menos (≤ 12 g en la derecha en sept.);
- rotación POS 51 ↔ 1556; giro 0 → 1000 a v=100 en ~5.6 s con ~90 mA de mediana;
- táctil (`python3 tactil_pulgar_barrido.py --tag post`), con el índice respondiendo: el pulgar debe dar como
  en julio 9/9 (punta), ≥ 92/96 (distal), ≥ 2/9 (medio) y ≥ 94/96 (proximal).

Ojo: una mano sana de este modelo **también** marca −340 a −600 g en el extremo extendido y acopla 100–150 g
con la rotación (izquierda). Las diferencias claras de la derecha dañada son el tope en POS ≈ 820, la carga y la
fricción a media carrera con rotación 0 (doble de corriente al extender) y los táctiles sin señal.
