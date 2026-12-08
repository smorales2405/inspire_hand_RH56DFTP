# Diagnóstico del pulgar derecho tras el golpe (2026-12-07)

Mano RH56DFTP **derecha**, Modbus TCP `192.168.124.210:6000`. El informe completo de estado
(con fotos) está fuera del repo, en `~/Documents/Inspire RH56DFTP/`.

## Archivos

| Archivo | Qué hace |
|---|---|
| `diag_readonly.py` | Foto de todos los registros + serie temporal. **Solo lectura.** `python3 diag_readonly.py [ip] [s] [csv]` |
| `diag_tactil_readonly.py` | Resumen por zona de los 17 táctiles. **Solo lectura.** |
| `prueba_pulgar.py` | Movimiento controlado de los DOF 4/5: un DOF a la vez, `--speed`, `--force-set`, aborto por ERROR o fuerza; restaura SPEED/FORCE al salir. CSV en `data/`. |
| `figura_fuerza_posicion.py` | `figuras/fuerza_vs_pos_pulgar.png`: FORCE_ACT(4) contra POS_ACT(4), sano (Exp 1 TCP, sept.) frente a dañado. |

| Datos (`data/`) | Condición |
|---|---|
| `d0_solo_lectura_reposo.csv` | Solo lectura, antes de mover nada (pulgar sin objetivo, ANGLE_SET −1). |
| `d1_solo_lectura_rot0_flex0.csv` | Solo lectura con los comandos que dejó el usuario (rot 0, flex 0): flex trabada en POS 962 con +488 g. |
| `t1_flex_rot0.csv` | Rot 0: flex 1000 → 0 → 1000, v=100, FORCE_SET 600. |
| `t2_flex_rot1000.csv` | Flex 750, rot 0 → 1000, luego flex 1000 → 0 → 1000 (v=100, FORCE_SET 600). |
| `t3_reposo.csv` | Rot 1000: flex 500 → 750, postura de reposo sin carga (+6 g). |
| `t4_flex_lenta_820_rot1000.csv` | Rot 1000: flex lenta (v=50) de POS 501 a 821, borde del tope. |
| `t5_reposo_final.csv` | Vuelta a la postura de reposo (flex 500 → 750, rot 1000): −1 g. |

## Resultado en una línea

Actuadores y sensores sanos. Los daños son mecánicos y hay dos: la base de la falange proximal roza
la palma al extender (carga elástica de hasta −870 g, depende de la rotación) y hay un tope duro de
flexión en POS ≈ 820 (antes llegaba a 1103) que no depende de la rotación ni carga el eje de
rotación, así que está en la articulación de la base del pulgar.

## Repetir tras la reparación

```bash
cd Caracterizacion/diagnostico_pulgar_20261207
python3 prueba_pulgar.py --steps 4:1000,4:0,4:1000 --tag post_rot0            # con la rotación en 0
python3 prueba_pulgar.py --steps 4:750,5:1000,4:1000,4:0,4:1000 --tag post_rot1000
```

Criterios de la referencia sana (Exp 1 TCP y `pose_check`, sept. 2026): flexión hasta POS ≈ 1103 con
ANGLE_SET 0; FORCE_ACT(4) entre −62 y 0 g en todo el recorrido libre; FORCE_ACT(5) ≤ 12 g de desvío
mientras se mueve la flexión (36 g en el extremo extendido); rotación POS 51 ↔ 1556.
