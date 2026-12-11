# Notas Fase 2 (subempleo)

Complementa `01_hilo_cientifico.md`. Informes y figuras: `reports/fase2/`, `reports/fase2/cierre/`, notebook `02_resultados_fase2.ipynb`.

Train hasta 2024T4, test desde 2025T1.

## Qué se pretende enseñar aquí

En Fase 1 la demografía valía para activo/inactivo y no para parado/ocupado. En Fase 2, ya solo con ocupados, la pregunta es si el subempleo (AOI=03) se ve con el perfil personal o hace falta el puesto. La ablación dice que hace falta el puesto: +0,32 de PR-AUC al añadir horas, jornada, ocupación, contrato, etc.

## Diseño

Universo: ocupados, ~1,08 M filas (~244 k en test).  
Target: 1 si AOI=03. Tasa global ~7,59 %. Con esa rareza no tiene sentido pelear la accuracy.  
Unas 28 predictoras (demografía + laborales).  
No entran MASHOR, DISMAS, RZNDISH, HORDES, BUSOTR. Las horas habituales y efectivas sí: son del puesto, no el código con el que el INE etiqueta el AOI=03.

Misma receta que Fase 1: logística / RF / LightGBM, PR-AUC, `class_weight=balanced`, umbral F1 en train.

| | |
|---|---|
| Ganador | LightGBM |
| PR-AUC | 0,479 |
| ROC-AUC | 0,896 |
| Umbral F1 (train) | 0,825 |
| F1 test con ese umbral | 0,516 |
| Accuracy con ese umbral | 0,93 |

El ROC ~0,90 quiere decir que ordena bien el riesgo. El umbral alto (0,825) es a propósito: a 0,5 el F1 del subempleo se queda en 0,42 y se etiqueta de más.

## Ablación

Mismo LightGBM, mismo corte temporal. Una vez solo con 14 variables demográficas, otra con las 28.

| Modelo | Vars | PR-AUC | ROC-AUC | F1 @ umbral |
|---|---:|---:|---:|---:|
| Baseline prevalencia | 0 | 0,069 | 0,500 | 0 |
| Solo demografía | 14 | 0,163 | 0,714 | 0,235 |
| Completo | 28 | 0,479 | 0,896 | 0,516 |
| Salto | | +0,316 | +0,182 | +0,281 |

0,16 es el mismo orden de magnitud que la etapa B de Fase 1. 0,48 ya es otra cosa. Si en la defensa preguntan “¿Fase 2 aporta algo o es más de lo mismo?”, esta tabla es la respuesta.

## SHAP

En global mandan horas, tipo de jornada, antigüedad, ocupación y sector. Encaja con la definición de insuficiencia de horas; no aparece un artefacto raro.

Tres casos (waterfalls):

- Acierto subempleo: parcial, pocas horas, poca antigüedad, ocupación elemental. P ≈ 0,97.
- Acierto no subempleo: jornada completa, muchas horas, profesional, mucha antigüedad, público. P ≈ 0,003.
- Fallo (FN): también parcial y pocas horas, pero antigüedad alta y sector público tiran hacia abajo. P ≈ 0,825, justo en el corte.

## Dónde se equivoca

| Corte | Qué pasa |
|---|---|
| Jornada parcial | Real ~33 %, predicho ~58 %. Se pasa. |
| Jornada completa | Real ~2,8 %, predicho ~0,6 %. Casi no etiqueta. |
| Ocupaciones elementales / servicios | Predice de más, que es donde el subempleo ya es alto. |
| Industria / construcción / oficios | Se queda corto (perfiles menos “de libro”). |
| CCAA | Extremadura arriba; Cataluña y Aragón razonables. En varias comunidades predice de más. |

No es que ignore la parcialidad: la usa y la hincha al pasar de probabilidad a sí/no con el umbral 0,825.

## Decisiones propias de esta fase

- Solo ocupados. AOI=03 no está definido para parados ni inactivos.
- Target oficial, no una receta casera con MASHOR.
- Horas sí, variables de “quiero trabajar más” no.
- REGION_TRABAJO fuera: casi todo nulo.
- Ablación y errores por jornada/sector/ocupación/CCAA, no solo la matriz global.
- No me puse a exprimir RF una noche más por décimas: LightGBM ya ganaba.

## Tablas

### Candidatos (test)

| Modelo | PR-AUC | ROC-AUC | F1 @0,50 | Umbral F1 | F1 @umbral |
|---|---:|---:|---:|---:|---:|
| Baseline | 0,069 | 0,500 | 0,000 | — | — |
| Logística | 0,422 | 0,868 | 0,420 | — | — |
| Random Forest | 0,468 | 0,892 | 0,425 | — | — |
| LightGBM completo | 0,479 | 0,896 | 0,422 | 0,825 | 0,516 |
| LightGBM solo demografía | 0,163 | 0,714 | 0,214 | 0,625 | 0,235 |

### Informe @ 0,825

| Clase | Precision | Recall | F1 | n |
|---|---:|---:|---:|---:|
| No subempleo | 0,97 | 0,95 | 0,96 | 227.097 |
| Subempleo | 0,47 | 0,57 | 0,52 | 16.821 |
| Accuracy | | | 0,93 | 243.918 |

Recall 0,57: se deja fuera casi la mitad de los subempleos reales. Es el precio del umbral alto.

### Jornada (test, modelo completo)

| Jornada | n | % real | % predicho | Accuracy |
|---|---:|---:|---:|---:|
| Parcial | 32.746 | 33,3 | 58,1 | 64,1 |
| Completa | 211.172 | 2,8 | 0,6 | 97,1 |

Para una diapositiva de esta fase: tasa 7,6 %; PR-AUC 0,48; ROC 0,90; ablación 0,16 → 0,48; parcial 33 vs 58.

## Variables

Demografía / hogar / tiempo (14): ANIO_REF, TRIMESTRE_REF, CCAA, PROV, SEXO, TRAMO_EDAD, NIVEL_EDUC, ESTADO_CIVIL, NACIONALIDAD, ROL_HOGAR, ESTUDIANDO_AHORA, TAM_HOGAR, CARGA_FAMILIAR, VULNERABILIDAD_JOVEN.

Laborales (las otras 14): TIPO_CONTRATO, TIPO_JORNADA, SITUACION_PROF, SECTOR_ACTIVIDAD, SEGUNDO_EMPLEO, HORAS_HABITUALES, HORAS_EFECTIVAS, ANTIGUEDAD_MESES, OCUPACION, TIPO_ADMINISTRACION, CONTRATO_PERMANENTE_DISCONTINUO, TIPO_CONTRATO_TEMPORAL, PROVINCIA_TRABAJO, HIZO_HORAS_EXTRA.

Fuera: MASHOR, DISMAS, RZNDISH, HORDES, BUSOTR, REGION_TRABAJO, CCAA_NOMBRE, PROV_NOMBRE.

## Desbalance

Un modelo que diga “nadie está subempleado” acierta ~92 % de las veces y F1 de subempleo 0. Por eso no optimicé accuracy. Pesos balanced, PR-AUC para elegir, umbral 0,825. SMOTE no: a esta escala y con tantas categóricas no me pareció defendible, y la ablación ya enseña que el problema de la demografía sola no es de muestreo.

## Limitaciones

El F1 0,52 deja recall ~57 %. Se puede bajar el umbral si se prefiere pillar más casos.

La sobrepredicción en parcial hay que contarla. Igual la infraestimación en industria y oficios.

Las horas están cerca conceptualmente del subempleo. La frontera (horas sí, MASHOR no) hay que explicarla en la memoria con calma.

La ablación es LightGBM contra LightGBM, no un factorial de todos los modelos por todos los subsets.

SHAP no es causalidad. Los waterfalls son ejemplos.

Las tasas por CCAA en el análisis de errores son del test del modelo, no las tablas oficiales del INE.

El modelo completo se entrenó antes que el cierre (ablación y errores). Las cifras de comparación de candidatos son las del entrenamiento original.

## Rutas

`reports/fase2/` — informe y JSON.  
`reports/figures/fase2/` — curva PR, matrices, SHAP.  
`reports/figures/fase2/cierre/` y `reports/fase2/cierre/` — ablación, errores, waterfalls.  
`run_fase2_cierre.py` — script que regenera el cierre.
