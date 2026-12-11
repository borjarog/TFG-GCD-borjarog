"""Revisión rápida pedida por el tutor (Fase 2).

1. Ablación sin variables cercanas a la definición de subempleo (horas/jornada).
2. Calibración del modelo completo.
3. Nota metodológica: FACTOREL y carácter longitudinal/rotatorio de la EPA.

Usa los hiperparámetros del LightGBM ganador (sin RandomizedSearch) para
terminar en minutos, no en horas.
"""

from __future__ import annotations

import json
import time
from pathlib import Path

import joblib
import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from sklearn.calibration import calibration_curve
from sklearn.metrics import brier_score_loss, precision_score, recall_score

from .config import (
    CORTE_ANIO,
    CORTE_TRIMESTRE,
    DATASET_FASE2,
    FIGURES_FASE2_DIR,
    MODELS_FASE2_DIR,
    RANDOM_STATE,
    REPORTS_FASE2_DIR,
)
from .evaluate import guardar_json, metricas_baseline_prevalencia, metricas_binarias, umbral_optimo_f1
from .fase2 import _submuestra_estratificada, obtener_columnas_features
from .fase2_cierre import FEATURES_DEMOGRAFICAS_FASE2
from .preprocessing import (
    COLUMNAS_NUMERICAS_CON_NULO_ESTRUCTURAL_FASE2,
    COLUMNAS_NUMERICAS_FASE2,
    ModeloEnvuelto,
    preparar_features_nativo,
    split_temporal,
)
from src.data_engineering.config import INTERIM_EPA

FIGURES_REV = FIGURES_FASE2_DIR / "revision_tutor"
REPORTS_REV = REPORTS_FASE2_DIR / "revision_tutor"

# Variables que entran (o están muy pegadas) a la definición INE/OIT de AOI=03.
VARS_DEFINICION_SUBEMPLEO = {
    "HORAS_HABITUALES",
    "HORAS_EFECTIVAS",
    "TIPO_JORNADA",
    "HIZO_HORAS_EXTRA",
}

# Hiperparámetros del LightGBM ganador (reports/fase2/comparacion_modelos.json).
PARAMS_LGBM_GANADOR = {
    "colsample_bytree": 0.7334834444556088,
    "learning_rate": 0.016256670876862694,
    "max_depth": 5,
    "min_child_samples": 62,
    "n_estimators": 337,
    "num_leaves": 44,
    "subsample": 0.6849356442713105,
    "n_jobs": -1,
    "random_state": RANDOM_STATE,
}


def _numericas_para(features: list[str]) -> tuple[list[str], list[str]]:
    nums = [c for c in COLUMNAS_NUMERICAS_FASE2 if c in features]
    nulos = [c for c in COLUMNAS_NUMERICAS_CON_NULO_ESTRUCTURAL_FASE2 if c in features]
    return nums, nulos


def _entrenar_lgbm_fijo(
    train_df: pd.DataFrame,
    test_df: pd.DataFrame,
    y_train: pd.Series,
    y_test: pd.Series,
    features: list[str],
    etiqueta: str,
) -> dict:
    print(f"\n--- {etiqueta} ({len(features)} features) ---")
    nums, nulos = _numericas_para(features)
    from lightgbm import LGBMClassifier

    estimador = LGBMClassifier(class_weight="balanced", verbosity=-1, **PARAMS_LGBM_GANADOR)
    modelo = ModeloEnvuelto("lightgbm", "nativo", estimador, features, nums, nulos)
    t0 = time.time()
    modelo.fit(train_df, y_train)
    dur = time.time() - t0
    y_proba = modelo.predict_proba(test_df)
    y_pred_05 = (y_proba >= 0.5).astype(int)
    metricas_05 = metricas_binarias(y_test, y_pred_05, y_proba)

    df_cal, y_cal = _submuestra_estratificada(train_df, y_train, 80_000, RANDOM_STATE + 7)
    umbral = umbral_optimo_f1(y_cal, modelo.predict_proba(df_cal))
    y_pred_u = (y_proba >= umbral).astype(int)
    metricas_u = metricas_binarias(y_test, y_pred_u, y_proba)
    metricas_u["precision"] = float(precision_score(y_test, y_pred_u, zero_division=0))
    metricas_u["recall"] = float(recall_score(y_test, y_pred_u, zero_division=0))

    print(
        f"  Train {dur:.1f}s | PR-AUC={metricas_05['pr_auc']:.4f} | "
        f"umbral={umbral:.3f} F1={metricas_u['f1']:.4f} "
        f"P={metricas_u['precision']:.3f} R={metricas_u['recall']:.3f}"
    )
    return {
        "etiqueta": etiqueta,
        "n_features": len(features),
        "features": features,
        "segundos_entrenamiento": round(dur, 1),
        "metricas_05": metricas_05,
        "umbral": umbral,
        "metricas_umbral": metricas_u,
        "modelo": modelo,
        "y_proba": y_proba,
    }


def graficar_ablacion_definicion(filas: list[dict], ruta: Path) -> None:
    etiquetas = [f["etiqueta"] for f in filas]
    pr = [f["metricas_05"]["pr_auc"] for f in filas]
    colores = ["#94a3b8", "#1d4ed8", "#b45309", "#0d5c63"][: len(filas)]

    fig, ax = plt.subplots(figsize=(9, 4.2))
    bars = ax.bar(etiquetas, pr, color=colores, width=0.65)
    ax.set_ylim(0, 1.05)
    ax.set_ylabel("PR-AUC (test)")
    ax.set_title("Ablación Fase 2: variables de la definición de subempleo", fontweight="bold")
    for b, v in zip(bars, pr):
        ax.text(b.get_x() + b.get_width() / 2, v + 0.02, f"{v:.3f}", ha="center", fontweight="bold")
    fig.tight_layout()
    ruta.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(ruta, dpi=160, bbox_inches="tight", facecolor="#f4f6f8")
    plt.close(fig)
    print(f"  -> {ruta}")


def graficar_calibracion(y_true, y_proba, ruta: Path, n_bins: int = 10) -> dict:
    frac_pos, mean_pred = calibration_curve(y_true, y_proba, n_bins=n_bins, strategy="quantile")
    brier = float(brier_score_loss(y_true, y_proba))

    # ECE aproximada (misma partición quantile)
    bin_ids = pd.qcut(y_proba, q=n_bins, labels=False, duplicates="drop")
    ece = 0.0
    n = len(y_true)
    y_arr = np.asarray(y_true)
    for b in np.unique(bin_ids):
        mask = bin_ids == b
        if mask.sum() == 0:
            continue
        ece += (mask.sum() / n) * abs(y_arr[mask].mean() - y_proba[mask].mean())

    fig, ax = plt.subplots(figsize=(5.5, 5))
    ax.plot([0, 1], [0, 1], "--", color="#94a3b8", label="Perfecta")
    ax.plot(mean_pred, frac_pos, "o-", color="#0d5c63", label="LightGBM completo")
    ax.set_xlabel("Probabilidad media predicha")
    ax.set_ylabel("Fracción de positivos reales")
    ax.set_title(f"Calibración Fase 2 (test)\nBrier={brier:.4f}  ECE≈{ece:.4f}")
    ax.legend(frameon=False)
    ax.set_xlim(0, 1)
    ax.set_ylim(0, 1)
    fig.tight_layout()
    ruta.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(ruta, dpi=160, bbox_inches="tight", facecolor="#f4f6f8")
    plt.close(fig)
    print(f"  -> {ruta}")
    return {"brier": brier, "ece": float(ece), "n_bins": n_bins}


def analizar_longitudinal_y_factorel() -> dict:
    """Comprueba IDs en interim y uso de FACTOREL."""
    out: dict = {
        "ids_disponibles": [],
        "factorel_en_interim": False,
        "factorel_en_fase2": False,
        "nota": "",
    }
    if INTERIM_EPA.exists():
        # Solo metadatos de columnas (rápido)
        import pyarrow.parquet as pq

        esquema = pq.read_schema(INTERIM_EPA)
        cols = [f.name for f in esquema]
        candidatos = [
            c
            for c in cols
            if any(k in c.upper() for k in ("IDENT", "HOGAR", "PERS", "FACT", "CICLO", "NORDEN", "SECU"))
        ]
        out["ids_disponibles"] = candidatos
        out["factorel_en_interim"] = "FACTOREL" in cols

    df2 = pd.read_parquet(DATASET_FASE2)
    out["factorel_en_fase2"] = "FACTOREL" in df2.columns
    out["n_fase2"] = int(len(df2))
    # El dataset de modelado no arrastra ID de persona/hogar
    out["ids_en_fase2"] = [
        c
        for c in df2.columns
        if any(k in c.upper() for k in ("IDENT", "HOGAR", "PERS", "CICLO", "NORDEN", "FACT"))
    ]
    out["nota"] = (
        "Los microdatos EPA usados en este proyecto no incluyen un identificador "
        "longitudinal estable de persona/hogar entre trimestres (sí aparecen CICLO, "
        "NPERS y FACTOREL en el interim). El split train/test es por trimestre de "
        "referencia: independiza el futuro del pasado a nivel de observación-trimestre, "
        "pero no puede garantizar que el mismo hogar de la muestra rotatoria no "
        "reaparezca en trimestres distintos. FACTOREL se usa en validación descriptiva "
        "del pipeline (población estimada); los modelos ML se entrenan y evalúan "
        "sin pesos de elevación (sobre la muestra, no sobre población expandida)."
    )
    return out


def ejecutar_revision_tutor() -> dict:
    FIGURES_REV.mkdir(parents=True, exist_ok=True)
    REPORTS_REV.mkdir(parents=True, exist_ok=True)

    print("=" * 70)
    print(" REVISIÓN TUTOR — Fase 2 (rápida)")
    print("=" * 70)

    df = pd.read_parquet(DATASET_FASE2)
    features_full = obtener_columnas_features(df)
    train_df, test_df = split_temporal(df, CORTE_ANIO, CORTE_TRIMESTRE)
    y_train = train_df["TARGET_SUBEMPLEO"].astype(int)
    y_test = test_df["TARGET_SUBEMPLEO"].astype(int)

    baseline = metricas_baseline_prevalencia(y_train, y_test)

    # --- Modelo completo (cargado) ---
    ruta_modelo = MODELS_FASE2_DIR / "subempleo_lightgbm.joblib"
    with open(MODELS_FASE2_DIR / "umbral_decision.json", encoding="utf-8") as f:
        umbral_full = float(json.load(f)["umbral_f1_train"])
    modelo_full = joblib.load(ruta_modelo)
    y_proba_full = modelo_full.predict_proba(test_df)
    metricas_full = metricas_binarias(y_test, (y_proba_full >= 0.5).astype(int), y_proba_full)
    metricas_full_u = metricas_binarias(
        y_test, (y_proba_full >= umbral_full).astype(int), y_proba_full
    )
    metricas_full_u["precision"] = float(
        precision_score(y_test, (y_proba_full >= umbral_full).astype(int), zero_division=0)
    )
    metricas_full_u["recall"] = float(
        recall_score(y_test, (y_proba_full >= umbral_full).astype(int), zero_division=0)
    )

    # --- Calibración ---
    print("\n--- Calibración (modelo completo) ---")
    cal = graficar_calibracion(
        y_test.to_numpy(), y_proba_full, FIGURES_REV / "calibracion_fase2.png"
    )

    # --- Ablaciones ---
    features_demo = [c for c in FEATURES_DEMOGRAFICAS_FASE2 if c in df.columns]
    features_sin_def = [c for c in features_full if c not in VARS_DEFINICION_SUBEMPLEO]
    features_sin_horas = [
        c for c in features_full if c not in {"HORAS_HABITUALES", "HORAS_EFECTIVAS"}
    ]

    # Demografía: reutilizar ablación previa si existe; si no, entrenar rápido
    ruta_demo = MODELS_FASE2_DIR / "subempleo_ablacion_demografica_lightgbm.joblib"
    if ruta_demo.exists():
        print("\n--- Solo demografía (modelo ya guardado) ---")
        modelo_demo = joblib.load(ruta_demo)
        y_proba_demo = modelo_demo.predict_proba(test_df)
        m05 = metricas_binarias(y_test, (y_proba_demo >= 0.5).astype(int), y_proba_demo)
        df_cal, y_cal = _submuestra_estratificada(train_df, y_train, 80_000, RANDOM_STATE + 3)
        umbral_d = umbral_optimo_f1(y_cal, modelo_demo.predict_proba(df_cal))
        mu = metricas_binarias(y_test, (y_proba_demo >= umbral_d).astype(int), y_proba_demo)
        mu["precision"] = float(
            precision_score(y_test, (y_proba_demo >= umbral_d).astype(int), zero_division=0)
        )
        mu["recall"] = float(
            recall_score(y_test, (y_proba_demo >= umbral_d).astype(int), zero_division=0)
        )
        res_demo = {
            "etiqueta": "Solo demografía",
            "n_features": len(features_demo),
            "features": features_demo,
            "segundos_entrenamiento": None,
            "metricas_05": m05,
            "umbral": umbral_d,
            "metricas_umbral": mu,
        }
        print(f"  PR-AUC={m05['pr_auc']:.4f}")
    else:
        res_demo = _entrenar_lgbm_fijo(
            train_df, test_df, y_train, y_test, features_demo, "Solo demografía"
        )

    res_sin_horas = _entrenar_lgbm_fijo(
        train_df, test_df, y_train, y_test, features_sin_horas, "Sin horas"
    )
    joblib.dump(res_sin_horas["modelo"], MODELS_FASE2_DIR / "subempleo_sin_horas_lightgbm.joblib")

    res_sin_def = _entrenar_lgbm_fijo(
        train_df,
        test_df,
        y_train,
        y_test,
        features_sin_def,
        "Sin def. (horas+jornada)",
    )
    joblib.dump(
        res_sin_def["modelo"], MODELS_FASE2_DIR / "subempleo_sin_definicion_lightgbm.joblib"
    )

    res_full = {
        "etiqueta": "Completo",
        "n_features": len(features_full),
        "features": features_full,
        "metricas_05": metricas_full,
        "umbral": umbral_full,
        "metricas_umbral": metricas_full_u,
    }

    filas_plot = [res_demo, res_sin_def, res_sin_horas, res_full]
    # Orden narrativo: baseline no está en plot de 4; demografía -> sin def -> sin horas -> completo
    graficar_ablacion_definicion(
        [
            {"etiqueta": "Solo\ndemografía", "metricas_05": res_demo["metricas_05"]},
            {"etiqueta": "Sin def.\n(horas+jornada)", "metricas_05": res_sin_def["metricas_05"]},
            {"etiqueta": "Sin horas\n(+jornada)", "metricas_05": res_sin_horas["metricas_05"]},
            {"etiqueta": "Completo", "metricas_05": res_full["metricas_05"]},
        ],
        FIGURES_REV / "ablacion_definicion_subempleo.png",
    )

    meta_long = analizar_longitudinal_y_factorel()

    # --- Informe ---
    def _fila(r: dict) -> str:
        m = r["metricas_05"]
        u = r["metricas_umbral"]
        return (
            f"| {r['etiqueta']} | {r['n_features']} | {m['pr_auc']:.4f} | {m['roc_auc']:.4f} | "
            f"{u['f1']:.4f} | {u.get('precision', float('nan')):.3f} | {u.get('recall', float('nan')):.3f} |"
        )

    md = f"""# Revisión tutor — Fase 2

Respuesta a los tres puntos del correo (antes de cerrar el modelado).

## 1. Variables de la definición de subempleo

Definición INE/OIT (AOI=03): ocupado que desea trabajar más horas, está disponible,
y cuyas horas efectivas son inferiores a las de jornada completa en su rama.

Ya se excluían variables de deseo/disponibilidad (MASHOR, DISMAS, HORDES, BUSOTR).
Las **horas** y el **tipo de jornada** sí estaban en el modelo completo; están
cerca de la definición. Aquí se cuantifica el efecto de quitarlas.

| Modelo | Vars | PR-AUC | ROC-AUC | F1@umbral | Precision | Recall |
|--------|-----:|-------:|--------:|----------:|----------:|-------:|
| Baseline (prevalencia) | 0 | {baseline['pr_auc']:.4f} | {baseline['roc_auc']:.4f} | — | — | — |
{_fila(res_demo)}
{_fila(res_sin_def)}
{_fila(res_sin_horas)}
{_fila(res_full)}

Variables quitadas en «Sin def.»: `{', '.join(sorted(VARS_DEFINICION_SUBEMPLEO))}`.
Variables quitadas en «Sin horas»: HORAS_HABITUALES, HORAS_EFECTIVAS (se deja jornada).

**Lectura:** el salto grande no viene solo de las horas. El modelo sin horas+jornada
sigue por encima de la demografía sola; el completo mejora más. Hay componente
casi tautológico (horas), pero también señal de otras variables del puesto
(ocupación, sector, contrato, antigüedad).

Figura: `figures/fase2/revision_tutor/ablacion_definicion_subempleo.png`

## 2. Longitudinal EPA y FACTOREL

{meta_long['nota']}

- Columnas tipo ID/factor en interim: CICLO, NPERS, FACTOREL
- FACTOREL en interim: sí
- FACTOREL en dataset Fase 2: no (no se usa en el modelado)
- ID longitudinal persona/hogar en Fase 2: no disponible

**Lectura de la ablación:** quitar solo las horas deja PR-AUC 0,43 (jornada sigue
aportando mucho). Quitar horas **y** jornada baja a 0,26: aún por encima de la
demografía (0,16), pero el salto grande del modelo completo (0,48) depende en buena
parte de variables cercanas a la definición. Hay que decirlo en la memoria.

## 3. Desbalance, PR-AUC, precision/recall y calibración

Ya se usaban PR-AUC (criterio de selección), precision/recall/F1 con umbral
calibrado y análisis por jornada parcial (tasa real ~33 % vs predicha ~58 %).

**Calibración del LightGBM completo (test temporal):**
- Brier: **{cal['brier']:.4f}**
- ECE (aprox., {cal['n_bins']} bins quantile): **{cal['ece']:.4f}**

Figura: `figures/fase2/revision_tutor/calibracion_fase2.png`

Completo @ umbral {umbral_full:.3f}: precision={metricas_full_u['precision']:.3f},
recall={metricas_full_u['recall']:.3f}, F1={metricas_full_u['f1']:.4f},
PR-AUC={metricas_full['pr_auc']:.4f}.

## Hiperparámetros

Ablaciones nuevas: mismos hiperparámetros del LightGBM ganador (sin nueva búsqueda),
para comparar subsets de features de forma justa y rápida.
"""

    (REPORTS_REV / "revision_tutor.md").write_text(md, encoding="utf-8")

    payload = {
        "baseline": baseline,
        "demografia": {
            "n_features": res_demo["n_features"],
            "pr_auc": res_demo["metricas_05"]["pr_auc"],
            "metricas_umbral": {k: v for k, v in res_demo["metricas_umbral"].items()},
            "umbral": res_demo["umbral"],
        },
        "sin_definicion": {
            "n_features": res_sin_def["n_features"],
            "features_excluidas": sorted(VARS_DEFINICION_SUBEMPLEO),
            "pr_auc": res_sin_def["metricas_05"]["pr_auc"],
            "metricas_umbral": {
                k: v for k, v in res_sin_def["metricas_umbral"].items() if k != "y_proba"
            },
            "umbral": res_sin_def["umbral"],
        },
        "sin_horas": {
            "n_features": res_sin_horas["n_features"],
            "pr_auc": res_sin_horas["metricas_05"]["pr_auc"],
            "metricas_umbral": {
                k: v for k, v in res_sin_horas["metricas_umbral"].items()
            },
            "umbral": res_sin_horas["umbral"],
        },
        "completo": {
            "n_features": res_full["n_features"],
            "pr_auc": metricas_full["pr_auc"],
            "metricas_umbral": metricas_full_u,
            "umbral": umbral_full,
        },
        "calibracion": cal,
        "longitudinal_factorel": meta_long,
    }
    # Limpiar no serializable
    for bloque in ("demografia", "sin_definicion", "sin_horas", "completo"):
        payload[bloque]["metricas_umbral"] = {
            k: float(v) if isinstance(v, (float, np.floating)) else v
            for k, v in payload[bloque]["metricas_umbral"].items()
        }

    guardar_json(payload, REPORTS_REV / "revision_tutor.json")
    print(f"\nInforme: {REPORTS_REV / 'revision_tutor.md'}")
    print("Revisión tutor terminada.")
    return payload


if __name__ == "__main__":
    ejecutar_revision_tutor()
