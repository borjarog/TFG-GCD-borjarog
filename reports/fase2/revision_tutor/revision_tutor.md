# Revisión tutor — Fase 2

Respuesta a los tres puntos del correo (antes de cerrar el modelado).
Ejecutado con `run_fase2_revision_tutor.py` (~2 min; hiperparámetros fijos del LightGBM ganador).

## 1. Variables de la definición de subempleo

Definición INE/OIT (AOI=03): ocupado que desea trabajar más horas, está disponible,
y cuyas horas efectivas son inferiores a las de jornada completa en su rama.

Ya se excluían variables de deseo/disponibilidad (MASHOR, DISMAS, HORDES, BUSOTR).
Las **horas** y el **tipo de jornada** sí estaban en el modelo completo; están
cerca de la definición. Aquí se cuantifica el efecto de quitarlas.

| Modelo | Vars | PR-AUC | ROC-AUC | F1@umbral | Precision | Recall |
|--------|-----:|-------:|--------:|----------:|----------:|-------:|
| Baseline (prevalencia) | 0 | 0,069 | 0,500 | — | — | — |
| Solo demografía | 14 | 0,163 | 0,714 | 0,235 | 0,173 | 0,368 |
| Sin def. (horas+jornada) | 24 | 0,259 | 0,792 | 0,320 | 0,249 | 0,446 |
| Sin horas (sí jornada) | 26 | 0,435 | 0,862 | 0,497 | 0,461 | 0,539 |
| Completo | 28 | 0,479 | 0,896 | 0,516 | 0,473 | 0,567 |

- «Sin def.» quita: HORAS_HABITUALES, HORAS_EFECTIVAS, TIPO_JORNADA, HIZO_HORAS_EXTRA.
- «Sin horas» quita solo las dos de horas (deja jornada).

**Lectura (importante para la memoria):**

1. Quitar **solo horas** deja PR-AUC 0,43: la jornada parcial sigue aportando mucho.
2. Quitar **horas + jornada** baja a 0,26: aún por encima de demografía (0,16), pero
   el salto del modelo completo (0,48) depende en buena parte de variables cercanas
   a la definición. Eso es el matiz “casi tautológico” que pedía el tutor.
3. La señal que queda sin horas/jornada (ocupación, sector, contrato, antigüedad…)
   es real pero modesta.

Figuras: `reports/figures/fase2/revision_tutor/ablacion_definicion_subempleo.png`

## 2. Longitudinal EPA y FACTOREL

Los microdatos EPA de este proyecto **no incluyen un identificador longitudinal
estable** de persona/hogar entre trimestres. En el interim aparecen CICLO, NPERS y
FACTOREL; el dataset de modelado Fase 2 no arrastra FACTOREL ni IDs.

El split train/test es por **trimestre de referencia** (train ≤2024T4, test ≥2025T1):
independiza el futuro del pasado a nivel de observación-trimestre, pero **no puede
garantizar** que el mismo hogar de la muestra rotatoria no reaparezca en otro
trimestre. Queda como limitación explícita; no se reentrenó con split por hogar
porque no hay ID usable en el parquet de modelado.

**FACTOREL:** se usa en la validación descriptiva del pipeline (población estimada
por trimestre). Los modelos ML se entrenan y evalúan **sin pesos de elevación**
(sobre la muestra, no sobre población expandida). Las tasas del EDA/modelado son
por tanto muestrales salvo donde se indique lo contrario.

## 3. Desbalance, PR-AUC, precision/recall, jornada parcial y calibración

Ya estaban: PR-AUC (criterio de selección), precision/recall/F1 con umbral F1 en
train, y análisis por jornada parcial (~33 % real vs ~58 % predicho en parcial).

**Calibración del LightGBM completo (test temporal):**

| Métrica | Valor |
|---------|------:|
| Brier | 0,1205 |
| ECE (10 bins quantile) | 0,2205 |

Con `class_weight=balanced` las probabilidades **no están bien calibradas** (ECE alto):
el ranking (PR-AUC/ROC) es usable; la probabilidad cruda no debe leerse como
frecuencia real sin recalibrar. Queda documentado.

Figura: `reports/figures/fase2/revision_tutor/calibracion_fase2.png`

Completo @ umbral 0,825: precision 0,473 · recall 0,567 · F1 0,516 · PR-AUC 0,479.

## Artefactos

- `reports/fase2/revision_tutor/revision_tutor.md` (este archivo)
- `reports/fase2/revision_tutor/revision_tutor.json`
- `models/fase2/subempleo_sin_horas_lightgbm.joblib`
- `models/fase2/subempleo_sin_definicion_lightgbm.joblib`
- Figuras en `reports/figures/fase2/revision_tutor/`
