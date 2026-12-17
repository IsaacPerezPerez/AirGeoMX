"""Evaluate validation-locked artifacts once against the frozen 2023 cohort."""
from __future__ import annotations

import json
from pathlib import Path

import joblib
import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

from model_utils import (
    FEATURE_SETS, GASES, TARGETS, add_calendar_features,
    metrics, predict_reference, sha256,
)


DEV = Path(__file__).resolve().parents[1]
DATA = DEV / "datos"
CONFIG = DEV / "config"
RESULTS = DEV / "resultados"
FIGURES = DEV / "graficas"
MODELS = DEV / "modelos"
LOCK_FILE = CONFIG / "preseleccion_congelada.json"
LOCK_HASH_FILE = CONFIG / "hash_preseleccion_congelada.json"
SELECTED_FILE = RESULTS / "seleccion_validacion_2022.json"
PRED_COLUMNS = [
    "target", "candidate_id", "role", "model", "feature_set", "selected_by_2022_validation",
    "station_id", "station_code", "fecha", "hora_original", "month", "observed", "estimated",
    "residual_estimate_minus_observed", "threshold_high_train_p90", "is_high_concentration",
]


def summarize(preds: pd.DataFrame, group_cols: list[str]) -> pd.DataFrame:
    rows = []
    for key, group in preds.groupby(group_cols, dropna=False, observed=True, sort=True):
        if not isinstance(key, tuple):
            key = (key,)
        row = dict(zip(group_cols, key))
        row.update(metrics(group["observed"], group["estimated"]))
        row["threshold_high_train_p90"] = float(group["threshold_high_train_p90"].iloc[0])
        rows.append(row)
    return pd.DataFrame(rows)


def append_bundle_predictions(rows: list[pd.DataFrame], bundle: dict, data: pd.DataFrame,
                              target: str, candidate_id: str, role: str, selected_flag: bool) -> None:
    if bundle["model_name"] in ("constant_train_median", "station_hour_train_median"):
        pred = predict_reference(bundle["baseline_tables_fit_on_2022_train_only"], data, bundle["model_name"])
    else:
        pred = bundle["estimator"].predict(data)
    target_column = TARGETS[target]
    threshold = float(bundle["high_threshold_train_p90"])
    frame = data[["station_id", "station_code", "fecha", "hora_original", "month", target_column]].copy()
    frame.rename(columns={target_column: "observed"}, inplace=True)
    frame["target"] = target
    frame["candidate_id"] = candidate_id
    frame["role"] = role
    frame["model"] = bundle["model_name"]
    frame["feature_set"] = bundle["feature_set"]
    frame["selected_by_2022_validation"] = bool(selected_flag)
    frame["estimated"] = np.asarray(pred, dtype=float)
    frame["residual_estimate_minus_observed"] = frame["estimated"] - frame["observed"]
    frame["threshold_high_train_p90"] = threshold
    frame["is_high_concentration"] = frame["observed"].ge(threshold)
    rows.append(frame[PRED_COLUMNS])


def main() -> None:
    RESULTS.mkdir(parents=True, exist_ok=True)
    FIGURES.mkdir(parents=True, exist_ok=True)
    locked = json.loads(LOCK_FILE.read_text(encoding="utf-8"))
    lock_hash = sha256(LOCK_FILE)
    if lock_hash != json.loads(LOCK_HASH_FILE.read_text(encoding="utf-8"))["sha256"]:
        raise ValueError("Preselection lock changed after 2022 model selection.")
    if not locked.get("frozen_before_external_metric_evaluation"):
        raise ValueError("The 2023 cohort was not frozen before external metric evaluation.")
    external_file = DATA / "rama_2023_externo.csv"
    external_hash = sha256(external_file)
    if external_hash != locked["prepared_2023_external_sha256"]:
        raise ValueError("Prepared 2023 source differs from the frozen external data hash.")
    if sha256(DATA / "rama_2022_desarrollo.csv") != locked["prepared_2022_development_sha256"]:
        raise ValueError("2022 development data changed after model selection.")

    external = add_calendar_features(pd.read_csv(external_file, low_memory=False))
    selection = json.loads(SELECTED_FILE.read_text(encoding="utf-8"))
    prediction_rows: list[pd.DataFrame] = []
    used_artifacts: dict[str, str] = {}
    selected_artifacts = {}

    for target, target_column in TARGETS.items():
        common = external.dropna(subset=[*GASES, target_column]).copy()
        common.sort_values(["station_id", "fecha", "hora_original"], inplace=True)
        key_file = DATA / locked["external_2023"]["test_cohorts"][target]["row_key_file"]
        actual_key_frame = common[["station_id", "station_code", "fecha", "hora_original"]]
        key_check_path = DATA / f"_external_key_check_{target.replace('.', '')}.csv"
        actual_key_frame.to_csv(key_check_path, index=False, encoding="utf-8-sig")
        if sha256(key_check_path) != locked["external_2023"]["test_cohorts"][target]["row_key_sha256"]:
            raise ValueError(f"External complete-case key set changed for {target}")
        expected_keys = pd.read_csv(key_file)
        actual_keys = pd.read_csv(key_check_path)
        if not actual_keys.equals(expected_keys):
            raise ValueError(f"External row-key manifest mismatch for {target}")
        key_check_path.unlink()

        target_selection = selection["targets"][target]
        selected_path = MODELS / f"modelo_seleccionado_{target.replace('.', '')}_2022_2023.joblib"
        selected_bundle = joblib.load(selected_path)
        used_artifacts[selected_path.name] = sha256(selected_path)
        if selected_bundle["frozen_preselection_sha256"] != lock_hash:
            raise ValueError(f"Selected artifact has a different preselection lock: {selected_path.name}")
        selected_artifacts[target] = selected_path.name

        selected_id = target_selection["selected_candidate"]
        append_bundle_predictions(prediction_rows, selected_bundle, common, target, selected_id, "selected_by_2022_validation", True)

        paired_family = target_selection["paired_ablation_algorithm_selected_by_2022_validation"]
        for feature_set in FEATURE_SETS:
            paired_path = MODELS / f"ablacion_{target.replace('.', '')}_{paired_family}_{feature_set}.joblib"
            paired_bundle = joblib.load(paired_path)
            used_artifacts[paired_path.name] = sha256(paired_path)
            if paired_bundle["frozen_preselection_sha256"] != lock_hash:
                raise ValueError(f"Paired ablation artifact has a different lock: {paired_path.name}")
            candidate_id = f"{paired_family}__{feature_set}"
            if candidate_id == selected_id:
                continue  # Selected prediction is already present for this paired variant.
            append_bundle_predictions(prediction_rows, paired_bundle, common, target, candidate_id, "preselected_external_A_B_C_ablation", False)

        # Keep the two train-only references visible even when one won selection.
        ref_table = selected_bundle["baseline_tables_fit_on_2022_train_only"]
        for baseline_name in ("constant_train_median", "station_hour_train_median"):
            if selected_id == baseline_name:
                continue
            ref_bundle = {
                "model_name": baseline_name,
                "feature_set": "baseline",
                "estimator": None,
                "baseline_tables_fit_on_2022_train_only": ref_table,
                "high_threshold_train_p90": selected_bundle["high_threshold_train_p90"],
            }
            append_bundle_predictions(prediction_rows, ref_bundle, common, target, baseline_name, "training_only_reference", False)

    predictions = pd.concat(prediction_rows, ignore_index=True)
    predictions.to_csv(RESULTS / "predicciones_externas_2023.csv", index=False, encoding="utf-8-sig", float_format="%.8g")
    selected_predictions = predictions.loc[predictions["selected_by_2022_validation"]]
    negative_predictions = selected_predictions.loc[selected_predictions["estimated"].lt(0)].copy()
    negative_predictions.to_csv(RESULTS / "estimaciones_negativas_externas_2023.csv", index=False, encoding="utf-8-sig", float_format="%.8g")
    negative_summary = []
    for target, group in selected_predictions.groupby("target", sort=True):
        bad = group.loc[group["estimated"].lt(0)]
        negative_summary.append({
            "target": target,
            "n_selected_predictions": int(len(group)),
            "n_negative_estimates": int(len(bad)),
            "fraction_negative": float(len(bad) / len(group)),
            "minimum_estimate_ug_m3": float(group["estimated"].min()),
            "maximum_estimate_ug_m3": float(group["estimated"].max()),
            "negative_high_concentration_rows": int(bad["is_high_concentration"].sum()),
            "evaluation_use": "Raw metrics retain these predictions; integration adapter abstains on negative outputs instead of clipping.",
        })
    pd.DataFrame(negative_summary).to_csv(RESULTS / "resumen_estimaciones_negativas_externas_2023.csv", index=False, encoding="utf-8-sig", float_format="%.8g")
    overall = summarize(predictions, ["target", "candidate_id", "role", "model", "feature_set", "selected_by_2022_validation"])
    per_station = summarize(predictions, ["target", "candidate_id", "role", "model", "feature_set", "selected_by_2022_validation", "station_id", "station_code"])
    per_month = summarize(predictions, ["target", "candidate_id", "role", "model", "feature_set", "selected_by_2022_validation", "month"])
    high_rows = predictions.loc[predictions["is_high_concentration"]]
    high_metrics = summarize(high_rows, ["target", "candidate_id", "role", "model", "feature_set", "selected_by_2022_validation"])
    overall.to_csv(RESULTS / "metricas_externas_2023_globales.csv", index=False, encoding="utf-8-sig", float_format="%.8g")
    per_station.to_csv(RESULTS / "metricas_externas_2023_por_estacion.csv", index=False, encoding="utf-8-sig", float_format="%.8g")
    per_month.to_csv(RESULTS / "metricas_externas_2023_por_mes.csv", index=False, encoding="utf-8-sig", float_format="%.8g")
    high_metrics.to_csv(RESULTS / "metricas_externas_2023_concentraciones_altas.csv", index=False, encoding="utf-8-sig", float_format="%.8g")

    paired_rows = []
    for target, target_selection in selection["targets"].items():
        family = target_selection["paired_ablation_algorithm_selected_by_2022_validation"]
        sub = overall.loc[overall["target"].eq(target) & overall["model"].eq(family) & overall["feature_set"].isin(FEATURE_SETS)].copy()
        by_set = {row.feature_set: row for row in sub.itertuples(index=False)}
        a, b, c = (by_set.get(key) for key in ("A_gases", "B_time_space_station", "C_gases_time_space_station"))
        if a is None or b is None or c is None:
            continue
        paired_rows.append({
            "target": target,
            "model_family_selected_on_2022_validation": family,
            "n_common_2023": int(b.n),
            "mae_A_gases": float(a.mae), "rmse_A_gases": float(a.rmse), "r2_A_gases": float(a.r2),
            "mae_B_time_space_station": float(b.mae), "rmse_B_time_space_station": float(b.rmse), "r2_B_time_space_station": float(b.r2),
            "mae_C_gases_time_space_station": float(c.mae), "rmse_C_gases_time_space_station": float(c.rmse), "r2_C_gases_time_space_station": float(c.r2),
            "mae_improvement_C_vs_B_positive_is_better": float(b.mae - c.mae),
            "rmse_improvement_C_vs_B_positive_is_better": float(b.rmse - c.rmse),
            "mae_relative_improvement_C_vs_B": float((b.mae - c.mae) / b.mae),
            "rmse_relative_improvement_C_vs_B": float((b.rmse - c.rmse) / b.rmse),
            "selection_use": "Evaluation only; does not change the 2022-selected champion.",
        })
    paired = pd.DataFrame(paired_rows)
    paired.to_csv(RESULTS / "comparacion_AB_C_externa_2023.csv", index=False, encoding="utf-8-sig", float_format="%.8g")
    support_by_target = {}
    for target, target_selection in selection["targets"].items():
        eligible = per_station.loc[
            per_station["target"].eq(target)
            & per_station["candidate_id"].eq(target_selection["selected_candidate"])
        ]
        support_by_target[target] = [
            {"station_code": str(row.station_code), "station_id": str(row.station_id), "complete_case_rows_2023": int(row.n)}
            for row in eligible.itertuples(index=False)
        ]
    support_doc = {
        "source": "Frozen external 2023 RAMA complete-case rows; selected model fixed in 2022.",
        "preselection_sha256": lock_hash,
        "prepared_2023_sha256": external_hash,
        "no_new_station_inference_claim": "Only listed station codes have a station-specific external evaluation record; other sites require further validation.",
        "station_support_by_target": support_by_target,
    }
    (CONFIG / "soporte_estaciones_externas_2023.json").write_text(
        json.dumps(support_doc, ensure_ascii=False, indent=2), encoding="utf-8"
    )

    # Plots are descriptive; they do not feed back into selection or fitting.
    for target in TARGETS:
        selected_rows = predictions.loc[predictions["target"].eq(target) & predictions["selected_by_2022_validation"]]
        selected_id = selection["targets"][target]["selected_candidate"]
        selected_rows = selected_rows.loc[selected_rows["candidate_id"].eq(selected_id)]
        fig, ax = plt.subplots(figsize=(8, 5))
        for feature_set, label in (("A_gases", "A: gases"), ("B_time_space_station", "B: tiempo+espacio+estación"), ("C_gases_time_space_station", "C: gases+tiempo+espacio+estación")):
            candidate = predictions.loc[
                predictions["target"].eq(target)
                & predictions["model"].eq(selection["targets"][target]["paired_ablation_algorithm_selected_by_2022_validation"])
                & predictions["feature_set"].eq(feature_set)
            ]
            if candidate.empty:
                continue
            monthly = [
                (int(month), float(np.mean(np.abs(group["estimated"] - group["observed"]))))
                for month, group in candidate.groupby("month", sort=True)
            ]
            ax.plot([x[0] for x in monthly], [x[1] for x in monthly], marker="o", label=label)
        if not selected_rows.empty:
            monthly_selected = [
                (int(month), float(np.mean(np.abs(group["estimated"] - group["observed"]))))
                for month, group in selected_rows.groupby("month", sort=True)
            ]
            ax.plot([x[0] for x in monthly_selected], [x[1] for x in monthly_selected], marker="s", linestyle="--", color="#111827", label="Seleccionado 2022")
        ax.set_xticks(range(1, 13))
        ax.set_xlabel("Mes 2023")
        ax.set_ylabel("MAE (µg/m³)")
        ax.set_title(f"MAE externo mensual en modelos fijados antes de ver el test | {target}")
        ax.legend(fontsize=8)
        fig.tight_layout()
        fig.savefig(FIGURES / f"mae_mensual_externo_2023_{target.replace('.', '')}.png", dpi=170)
        plt.close(fig)

        if not selected_rows.empty:
            plot = selected_rows
            if len(plot) > 20000:
                plot = plot.iloc[np.sort(np.random.default_rng(20261210).choice(len(plot), 20000, replace=False))]
            fig, ax = plt.subplots(figsize=(7, 6))
            ax.scatter(plot["observed"], plot["estimated"], s=6, alpha=0.18, color="#1d4ed8", rasterized=True)
            low = min(float(selected_rows["observed"].min()), float(selected_rows["estimated"].min()))
            high = max(float(selected_rows["observed"].max()), float(selected_rows["estimated"].max()))
            ax.plot([low, high], [low, high], linestyle="--", color="#111827")
            ax.set_xlabel("Observado (µg/m³)")
            ax.set_ylabel("Estimado (µg/m³)")
            ax.set_title(f"Estimación externa 2023 seleccionada en 2022\n{target} | muestra gráfica n={len(plot):,}")
            fig.tight_layout()
            fig.savefig(FIGURES / f"observado_estimado_externo_2023_{target.replace('.', '')}.png", dpi=170)
            plt.close(fig)

    manifest = {
        "evaluation_date": "2026-12-10",
        "external_source_sha256": external_hash,
        "frozen_external_cohort_sha256_by_target": {target: locked["external_2023"]["test_cohorts"][target]["row_key_sha256"] for target in TARGETS},
        "frozen_preselection_sha256": lock_hash,
        "selection_file_sha256": sha256(SELECTED_FILE),
        "external_station_support_file_sha256": sha256(CONFIG / "soporte_estaciones_externas_2023.json"),
        "model_artifacts_sha256": used_artifacts,
        "selected_model_artifacts": selected_artifacts,
        "external_values_used_for_model_or_feature_selection": False,
        "external_values_used_to_refit_or_modify_models": False,
        "2022_prior_test_used": False,
        "external_metrics_file": "metricas_externas_2023_globales.csv",
        "predictions_file_sha256": sha256(RESULTS / "predicciones_externas_2023.csv"),
        "row_count_by_target": {target: int(locked["external_2023"]["test_cohorts"][target]["eligible_complete_case_rows"]) for target in TARGETS},
        "negative_prediction_review": {
            "summary_file": "resumen_estimaciones_negativas_externas_2023.csv",
            "rows_file": "estimaciones_negativas_externas_2023.csv",
            "rows_sha256": sha256(RESULTS / "estimaciones_negativas_externas_2023.csv"),
        },
    }
    (RESULTS / "manifiesto_evaluacion_externa_2023.json").write_text(json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8")
    print(overall.sort_values(["target", "role", "candidate_id"]).to_string(index=False))
    print("\nPAIRED A/B/C EXTERNAL COMPARISON")
    print(paired.to_string(index=False))


if __name__ == "__main__":
    main()

