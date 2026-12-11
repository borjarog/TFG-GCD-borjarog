# Notas para la memoria (visión general)

Fuente: microdatos EPA (INE), 2021T1–2026T1.  
Train: hasta 2024T4. Test: desde 2025T1.

Los informes crudos (classification report, JSON, figuras) están en `reports/fase1/` y `reports/fase2/`. Esto es el hilo para redactar, no un capítulo cerrado.

## Idea principal

Con edad, sexo, educación, CCAA, etc. se puede estimar bastante bien si alguien está en el mercado de trabajo (activo o inactivo). Distinguir parado de ocupado con esas mismas variables ya no. Cuando, en ocupados, se meten cosas del puesto (horas, jornada, ocupación, contrato), el modelo sí dice algo útil sobre el subempleo por falta de horas.

Eso es lo que hay que sostener de punta a cabo: no es que “el ML funcione” o “no funcione”. Depende de qué se le deja ver.

## Datos (Fase 0)

La EPA unificada son 2.627.372 registros. De ahí salen dos tablas de modelado:

| Dataset | Filas | Para qué |
|---|---:|---|
| Interim | 2.627.372 | EPA limpia, antes de ML |
| Fase 1 (16–64) | 1.626.199 | Ocupado / Parado / Inactivo |
| Fase 2 (ocupados) | 1.079.939 | Subempleo AOI=03 (~7,59 %) |

No es un problema de muestra pequeña. El cuello de botella es qué variables se pueden usar sin hacer trampas.

En Fase 1 quité a los de 65 y más. Si los dejas, el modelo aprende a detectar jubilados y las métricas suben de forma tonta.

## Fase 1

Solo demografía. Dos etapas, porque ocupado y parado son subconjuntos de activo:

1. Activo vs inactivo: Random Forest, PR-AUC ≈ 0,938.
2. Ocupado vs parado (solo activos): LightGBM, PR-AUC ≈ 0,273.
3. Encadenadas, con umbrales F1 (A=0,275, B=0,625): accuracy ≈ 0,72 en tres clases.

La etapa A sale bien. La B no. Los tres algoritmos en B quedan parecidos, así que no es que LightGBM “falle”: con este tipo de variables el paro y la ocupación se parecen demasiado. El 72 % combinado es el techo de este diseño, no un recorte mal hecho.

## Fase 2

Solo ocupados. Target: AOI=03 (definición INE/OIT). Demografía más variables del puesto. Fuera MASHOR, DISMAS, HORDES, BUSOTR: eso es casi copiar el target.

LightGBM: PR-AUC ≈ 0,479, ROC-AUC ≈ 0,896. Umbral F1 = 0,825 (en train). F1 en test ≈ 0,52.

Lo más útil para argumentar es la ablación: mismo algoritmo, mismo split, con y sin laborales.

| Modelo | PR-AUC test |
|---|---:|
| Baseline (prevalencia) | 0,069 |
| Solo demografía (14 vars) | 0,163 |
| Completo (28 vars) | 0,479 |
| Diferencia | +0,316 |

Sin el puesto, Fase 2 se parece a la etapa B de Fase 1. Con el puesto, cambia. Más detalle en `02_hilo_fase2.md`.

El modelo se apoya sobre todo en horas y jornada parcial, y se pasa de frenada: en parcial predice ~58 % de subempleo y en el test hay ~33 %. Hay que decirlo, no esconderlo.

## Dónde está cada afirmación

| Qué se afirma | Dónde se ve |
|---|---|
| Pipeline reproducible, volúmenes 2021–2026 | `reports/memoria/eda/` |
| 16–64, no 65+ | `features.py` |
| Fase 1 sin ocupación/horas/BUSCA | `features.py`, `preprocessing.py` |
| Participación predecible | Etapa A, `reports/fase1/` (PR-AUC 0,938) |
| Paro no, con demografía | Etapa B (PR-AUC ~0,27) |
| Cascada A→B | `informe_final.txt` Fase 1 (accuracy 0,72) |
| Desbalance sin SMOTE | `class_weight=balanced`, PR-AUC, umbral F1 |
| Laborales aportan en subempleo | Ablación, `reports/fase2/cierre/` |
| Horas/jornada en SHAP | `reports/figures/fase2/` |
| Sobrepredicción en parcial | `errores_por_jornada.*` |
| Target Fase 2 = AOI=03, sin MASHOR | `fase2.py`, `features.py` |

## Por qué se hizo así (y qué no)

- EPA y punto. Cambiar de fuente a mitad no tenía sentido.
- Split por tiempo, no aleatorio. Si mezclas trimestres, te comes información del futuro.
- Fase 1 solo demografía: si metes la ocupación, estás filtrando el estado laboral.
- Dos etapas en vez de un multiclase a secas: encaja con que ocupado y parado son tipos de activo, y se puede mirar el umbral de cada corte.
- Elegir modelo por PR-AUC. El parado es ~9 % y el subempleo ~7,6 %; la accuracy miente.
- `class_weight=balanced` en los tres. SMOTE con categóricas EPA a esta escala inventa gente.
- Umbral F1 en train, no 0,5. El 0,5 en Fase 2 dispara falsos positivos.
- AOI=03 oficial. No reconstruí el subempleo con MASHOR.
- Tres familias (logística, RF, LightGBM) para no apostar a un solo algoritmo.
- SHAP global y, en Fase 2, waterfalls de casos.

## Tablas de métricas (test temporal)

Ganador binario: PR-AUC. Umbrales: máximo F1 de la clase positiva en train.

### Fase 1, por etapa

| Bloque | Modelo | PR-AUC | ROC-AUC | F1 @0,50 | Umbral F1 | F1 @umbral |
|---|---|---:|---:|---:|---:|---:|
| A Activo/Inactivo | Baseline | 0,749 | 0,500 | — | — | — |
| A | Logística | 0,926 | 0,836 | 0,853 | — | — |
| A | Random Forest (ganador) | 0,938 | 0,858 | 0,857 | 0,275 | 0,896 |
| A | LightGBM | 0,938 | 0,857 | 0,853 | — | — |
| B Ocupado/Parado | Baseline | 0,102 | 0,500 | 0,000 | — | — |
| B | Logística | 0,242 | 0,734 | 0,313 | — | — |
| B | Random Forest | 0,272 | 0,751 | 0,323 | — | — |
| B | LightGBM (ganador) | 0,273 | 0,753 | 0,314 | 0,625 | 0,334 |

En A, RF y LightGBM están empatados a efectos prácticos. Me quedé con RF porque ganó el PR-AUC por un pelo.

### Fase 1 combinada (umbrales calibrados)

| Clase | Precision | Recall | F1 | n test |
|---|---:|---:|---:|---:|
| Inactivo | 0,76 | 0,50 | 0,61 | 88.825 |
| Ocupado | 0,81 | 0,84 | 0,83 | 238.460 |
| Parado | 0,19 | 0,34 | 0,25 | 27.023 |
| Accuracy | | | 0,72 | 354.308 |
| Macro F1 | | | ~0,56 | |

El paro es la clase que se resiste. Precision 0,19: de los que el sistema llama parados, la mayoría no lo son.

### Fase 2

| Modelo | PR-AUC | ROC-AUC | F1 @0,50 | Umbral F1 | F1 @umbral |
|---|---:|---:|---:|---:|---:|
| Baseline | 0,069 | 0,500 | 0,000 | — | — |
| Logística | 0,422 | 0,868 | 0,420 | — | — |
| Random Forest | 0,468 | 0,892 | 0,425 | — | — |
| LightGBM completo | 0,479 | 0,896 | 0,422 | 0,825 | 0,516 |
| LightGBM solo demografía | 0,163 | 0,714 | 0,214 | 0,625 | 0,235 |

Cinco cifras si hay que ir corto en una diapositiva: A 0,94 / B 0,27 / combinado 0,72 / ablación +0,32 / F1 subempleo 0,52.

## Desbalance

Parado ~9 %, subempleo ~7,6 %. No usé SMOTE. Con millones de filas y un montón de categóricas, fabricar perfiles sintéticos no se sostiene. Tres cosas: pesos `balanced` al entrenar, elegir modelo por PR-AUC, y el umbral F1 en train. También reporto balanced accuracy y precision/recall por clase, más el baseline de prevalencia.

## Limitaciones

La EPA es una encuesta. Estos modelos no son un scoring para decidir sobre una persona concreta.

En Fase 1-B el PR-AUC bajo no se arregla eligiendo otro árbol: logística, RF y LightGBM dicen más o menos lo mismo.

Si A se equivoca y manda un parado a inactivo, B ni lo ve. Las métricas de B (sobre activos reales) quedan un poco más altas que el sistema entero.

El umbral F1 es una elección. Si se quisiera pillar más parados o más subempleo, se baja el umbral; cambia precision/recall, no el PR-AUC.

`ANIO_REF` y `TRIMESTRE_REF` pueden colar coyuntura. Las dejé porque el dataset es longitudinal; en SHAP no mandan tanto como edad o horas.

Fase 2 se pasa con la jornada parcial (33 % real vs 58 % predicho) y se queda corto en industria / oficios cualificados.

SHAP explica el modelo, no causa económica. Un waterfall es un caso, no la media de España.

Los `.joblib` de RF no caben en git. Para repetir hay que reentrenar o tener los archivos locales.

## Dónde va cada trozo en la memoria

Introducción: idea principal y el recuento por fases.  
Metodología: la tabla de decisiones y el párrafo del desbalance.  
Resultados F1 / F2: las tablas de métricas.  
Discusión: limitaciones y el sesgo de jornada parcial.  
Conclusiones: las cinco cifras.

## Rutas

| Qué | Dónde |
|---|---|
| EDA | `reports/memoria/eda/` |
| Fase 1 | `reports/fase1/`, `reports/figures/fase1/` |
| Fase 2 | `reports/fase2/`, `reports/figures/fase2/` |
| Ablación y waterfalls | `reports/fase2/cierre/`, `reports/figures/fase2/cierre/` |
| Notebooks | `notebooks/ingenieria_datos/01_eda.ipynb`, `notebooks/modelado/` |

Cifras tomadas de los informes de Fase 1 (agosto 2026) y Fase 2.
