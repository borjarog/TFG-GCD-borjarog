# Notas para memoria — revisión tutor (sep 2026)

Pegar (adaptado) en metodología / Fase 2 / limitaciones.

## Ablación definición subempleo

Además de la ablación demografía vs completo, se entrenó LightGBM con los mismos
hiperparámetros del ganador sin variables cercanas a AOI=03:

| Configuración | PR-AUC test |
|---------------|------------:|
| Solo demografía | 0,163 |
| Sin horas ni jornada | 0,259 |
| Sin horas (con jornada) | 0,435 |
| Completo | 0,479 |

Conclusión: parte del rendimiento del modelo completo es casi tautológica
(horas/jornada); sigue habiendo señal adicional del puesto, pero más modesta.

## FACTOREL y rotación

Modelos sin FACTOREL (muestra). FACTOREL solo en chequeos de población del
pipeline. Sin ID longitudinal público: split temporal por trimestre; riesgo
residual de solapamiento de hogares en la rotación EPA.

## Calibración

Brier 0,12; ECE ≈ 0,22. Con pesos balanced el ranking es útil; las
probabilidades no están bien calibradas. El umbral F1 (0,825) y el análisis por
jornada parcial ya estaban documentados.
