"""Select RAMA-only candidates on 2022 validation and freeze final 2023 models."""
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
    FEATURE_SETS, GASES, MODEL_NAMES, MODEL_PARAMS, TARGETS,
    add_calendar_features, fit_reference_tables, make_estimator,
    metrics, predict_reference, sha256,
)


DEV = Path(__file__).resolve().parents[1]
DATA = DEV / "datos"
CONFIG_DIR = DEV / "config"
RESULTS = DEV / "resultados"
FIGURES = DEV / "graficas"
MODELS = DEV / "modelos"
LOCK_FILE = CONFIG_DIR / "preseleccion_congelada.json"
LOCK_HASH_FILE = CONFIG_DIR / "hash_preseleccion_congelada.json"
TRAIN_FILE = DATA / "rama_2022_desarrollo.csv"
EXTERNAL_FILE = DATA / "rama_2023_externo.csv"
PREDICTION_COLUMNS = [
    "target", "model", "feature_set", "candidate_id", "evaluation_scope",
    "station_id", "station_code", "fecha", "hora_original", "month",
    "observed", "estimated", "residual_estimate_minus_observed",
    "threshold_high_train_p90", "is_high_concentration",
]


def add_predictions(rows: list[pd.DataFrame], data: pd.DataFrame, target: str, model: str,
                    feature_set: str, candidate_id: str, scope: str, estimated,
                    threshold: float) -> None:
    frame = data[["station_id", "station_code", "fecha", "hora_original", "month", TARGETS[target]]].copy()
    frame.rename(columns={TARGETS[target]: "observed"}, inplace=True)
    frame["target"] = target
    frame["model"] = model
    frame["feature_set"] = feature_set
    frame["candidate_id"] = candidate_id
    frame["evaluation_scope"] = scope
    frame["estimated"] = np.asarray(estimated, dtype=float)
    frame["residual_estimate_minus_observed"] = frame["estimated"] - frame["observed"]
    frame["threshold_high_train_p90"] = threshold
    frame["is_high_concentration"] = frame["observed"].ge(threshold)
    rows.append(frame[PREDICTION_COLUMNS])


def summarize(preds: pd.DataFrame, groups: list[str]) -> pd.DataFrame:
    rows = []
    for key, group in preds.groupby(groups, dropna=False, observed=True, sort=True):
        if not isinstance(key, tuple):
            key = (key,)
        record = dict(zip(groups, key))
        record.update(metrics(group["observed"], group["estimated"]))
        if "threshold_high_train_p90" in group:
            record["threshold_high_train_p90"] = float(group["threshold_high_train_p90"].iloc[0])
        rows.append(record)
    return pd.DataFrame(rows)


def fit_bundle(model_name: str, feature_set: str, training: pd.DataFrame, target: str,
               target_threshold: float, reference_tables: dict, role: str,
               selection: dict, lock_hash: str) -> dict:
    if model_name in ("constant_train_median", "station_hour_train_median"):
        estimator = None
    else:
        estimator = make_estimator(model_name, feature_set)
        estimator.fit(training, training[TARGETS[target]].to_numpy(dtype=float))
    return {
        "target": target,
        "target_column": TARGETS[target],
        "target_unit": "ug/m3",
        "model_name": model_name,
        "feature_set": feature_set,
        "role": role,
        "estimator": estimator,
        "baseline_tables_fit_on_2022_train_only": reference_tables,
        "high_threshold_train_p90": target_threshold,
        "selection_record": selection,
        "frozen_preselection_sha256": lock_hash,
        "training_dates": ["2022-01-01", "2022-10-19"],
        "training_network": "RAMA only",
        "training_rows": int(len(training)),
        "training_data_sha256": sha256(TRAIN_FILE),
        "feature_set_specification": FEATURE_SETS.get(feature_set, {}),
        "cyclic_encoding": {
            "hour": "sin/cos(2*pi*(HORA-1)/24), HORA preserved as original RAMA 1-24 source label; no date shift.",
            "month": "sin/cos(2*pi*(month-1)/12).",
        },
    }


def predict_bundle(bundle: dict, data: pd.DataFrame) -> np.ndarray:
    model_name = bundle["model_name"]
    if model_name in ("constant_train_median", "station_hour_train_median"):
        return predict_reference(bundle["baseline_tables_fit_on_2022_train_only"], data, model_name)
    return bundle["estimator"].predict(data)


def main() -> None:
    RESULTS.mkdir(parents=True, exist_ok=True)
    FIGURES.mkdir(parents=True, exist_ok=True)
    MODELS.mkdir(parents=True, exist_ok=True)
    if not LOCK_FILE.exists() or not LOCK_HASH_FILE.exists():
        raise FileNotFoundError("Run prepare_rama_experiment.py and freeze_experiment.py first.")
    locked = json.loads(LOCK_FILE.read_text(encoding="utf-8"))
    lock_hash = sha256(LOCK_FILE)
    expected_lock_hash = json.loads(LOCK_HASH_FILE.read_text(encoding="utf-8"))["sha256"]
    if lock_hash != expected_lock_hash or not locked.get("frozen_before_model_fitting"):
        raise ValueError("The preselection lock is missing, changed, or not frozen before fitting.")
    if sha256(TRAIN_FILE) != locked["prepared_2022_development_sha256"]:
        raise ValueError("The 2022 development data differ from the frozen preselection.")
    if sha256(EXTERNAL_FILE) != locked["prepared_2023_external_sha256"]:
        raise ValueError("The 2023 external data differ from the frozen preselection.")

    all_data = add_calendar_features(pd.read_csv(TRAIN_FILE, low_memory=False))
    train_bounds = locked["2022_dates"]["train"]
    validation_bounds = locked["2022_dates"]["validation"]
    seen_codes = set(locked["station_holdout"]["station_codes_seen_for_fit_and_temporal_selection"])
    heldout_codes = set(locked["station_holdout"]["station_codes_held_out"])
    validation_predictions: list[pd.DataFrame] = []
    selection_rows: list[dict] = []
    per_target_cache: dict[str, dict] = {}

    for target, target_column in TARGETS.items():
        common = all_data.dropna(subset=[*GASES, target_column]).copy()
        train_all = common.loc[common["fecha"].between(*train_bounds)].copy()
        validation_all = common.loc[common["fecha"].between(*validation_bounds)].copy()
        train_development = train_all.loc[train_all["station_code"].isin(seen_codes)].copy()
        validation_seen = validation_all.loc[validation_all["station_code"].isin(seen_codes)].copy()
        validation_holdout = validation_all.loc[validation_all["station_code"].isin(heldout_codes)].copy()
        if train_development.empty or validation_seen.empty:
            raise ValueError(f"Insufficient development train/validation cases for {target}.")
        threshold = float(train_development[target_column].quantile(0.90))
        train_only_all_stations = train_all.copy()
        reference_for_validation = fit_reference_tables(train_development, target_column)

        for model_name in MODEL_NAMES:
            for feature_set in FEATURE_SETS:
                estimator = make_estimator(model_name, feature_set)
                estimator.fit(train_development, train_development[target_column].to_numpy(dtype=float))
                candidate_id = f"{model_name}__{feature_set}"
                for segment_name, segment in (("temporal_validation_seen", validation_seen), ("station_holdout_validation", validation_holdout)):
                    if segment.empty:
                        continue
                    prediction = estimator.predict(segment)
                    add_predictions(validation_predictions, segment, target, model_name, feature_set, candidate_id, segment_name, prediction, threshold)

        # The two references use the same train-only records as the fitted candidates.
        for baseline_name in ("constant_train_median", "station_hour_train_median"):
            predictions = predict_reference(reference_for_validation, validation_seen, baseline_name)
            add_predictions(validation_predictions, validation_seen, target, baseline_name, "baseline", baseline_name, "temporal_validation_seen", predictions, threshold)
            if not validation_holdout.empty:
                predictions = predict_reference(reference_for_validation, validation_holdout, baseline_name)
                add_predictions(validation_predictions, validation_holdout, target, baseline_name, "baseline", baseline_name, "station_holdout_validation", predictions, threshold)

        per_target_cache[target] = {
            "common": common,
            "train_all": train_all,
            "validation_all": validation_all,
            "train_development": train_development,
            "validation_seen": validation_seen,
            "validation_holdout": validation_holdout,
            "threshold": threshold,
            "train_only_all_stations": train_only_all_stations,
            "reference_for_final": fit_reference_tables(train_only_all_stations, target_column),
        }

    predictions_df = pd.concat(validation_predictions, ignore_index=True)
    predictions_df.to_csv(RESULTS / "predicciones_validacion_2022.csv", index=False, encoding="utf-8-sig", float_format="%.8g")
    global_metrics = summarize(predictions_df.loc[predictions_df["evaluation_scope"].isin(["temporal_validation_seen", "station_holdout_validation"])],
                               ["target", "evaluation_scope", "model", "feature_set", "candidate_id"])
    station_metrics = summarize(predictions_df.loc[predictions_df["evaluation_scope"].isin(["temporal_validation_seen", "station_holdout_validation"])],
                                ["target", "evaluation_scope", "station_id", "station_code", "model", "feature_set", "candidate_id"])
    month_metrics = summarize(predictions_df.loc[predictions_df["evaluation_scope"].isin(["temporal_validation_seen", "station_holdout_validation"])],
                              ["target", "evaluation_scope", "month", "model", "feature_set", "candidate_id"])
    high_data = predictions_df.loc[
        predictions_df["evaluation_scope"].isin(["temporal_validation_seen", "station_holdout_validation"])
        & predictions_df["is_high_concentration"]
    ]
    high_metrics = summarize(high_data, ["target", "evaluation_scope", "model", "feature_set", "candidate_id"])
    global_metrics.to_csv(RESULTS / "metricas_validacion_2022_globales.csv", index=False, encoding="utf-8-sig", float_format="%.8g")
    station_metrics.to_csv(RESULTS / "metricas_validacion_2022_por_estacion.csv", index=False, encoding="utf-8-sig", float_format="%.8g")
    month_metrics.to_csv(RESULTS / "metricas_validacion_2022_por_mes.csv", index=False, encoding="utf-8-sig", float_format="%.8g")
    high_metrics.to_csv(RESULTS / "metricas_validacion_2022_concentraciones_altas.csv", index=False, encoding="utf-8-sig", float_format="%.8g")

    seen_global = global_metrics.loc[global_metrics["evaluation_scope"].eq("temporal_validation_seen")].copy()
    selections: dict[str, dict] = {}
    ablation_rows = []
    for target in TARGETS:
        target_rows = seen_global.loc[seen_global["target"].eq(target)].copy()
        target_rows.sort_values(["mae", "rmse", "candidate_id"], inplace=True)
        winner = target_rows.iloc[0].to_dict()
        supervised = target_rows.loc[target_rows["model"].isin(MODEL_NAMES)].copy()
        supervised.sort_values(["mae", "rmse", "candidate_id"], inplace=True)
        paired_family = str(supervised.iloc[0]["model"]) if not supervised.empty else None
        selections[target] = {
            "selected_candidate": str(winner["candidate_id"]),
            "selected_model": str(winner["model"]),
            "selected_feature_set": str(winner["feature_set"]),
            "validation_metrics": {k: float(winner[k]) if isinstance(winner[k], (np.floating, float, int, np.integer)) else winner[k] for k in ("n", "mae", "rmse", "r2", "bias_estimate_minus_observed")},
            "selection_rule": "Lowest 2022 temporal-validation MAE then RMSE on development stations; 2023 labels and prior 2022 test were excluded.",
            "paired_ablation_algorithm_selected_by_2022_validation": paired_family,
            "paired_ablation_rule": "For the winning supervised model family, refit A/B/C variants on all 2022 training+validation rows and compare them on the frozen 2023 cohort; external metrics will not change selection.",
            "threshold_high_train_p90_ug_m3": float(per_target_cache[target]["threshold"]),
            "station_holdout_validation_rows": int(len(per_target_cache[target]["validation_holdout"])),
            "temporal_validation_seen_rows": int(len(per_target_cache[target]["validation_seen"])),
        }
        family_rows = target_rows.loc[target_rows["model"].eq(paired_family) & target_rows["feature_set"].isin(FEATURE_SETS)]
        metrics_by_set = {str(row.feature_set): row for row in family_rows.itertuples(index=False)}
        for feature_set in FEATURE_SETS:
            row = metrics_by_set.get(feature_set)
            if row is not None:
                ablation_rows.append({
                    "target": target, "model_family_selected_by_2022_validation": paired_family,
                    "feature_set": feature_set, "candidate_id": row.candidate_id,
                    "n": int(row.n), "mae": float(row.mae), "rmse": float(row.rmse),
                    "r2": float(row.r2), "bias_estimate_minus_observed": float(row.bias_estimate_minus_observed),
                })

    ablation = pd.DataFrame(ablation_rows)
    ablation_pivot = ablation.pivot(index=["target", "model_family_selected_by_2022_validation"], columns="feature_set", values=["mae", "rmse"])
    ablation_paired = ablation_pivot.reset_index()
    ablation_paired.columns = ["_".join(str(x) for x in c if str(x)) if isinstance(c, tuple) else str(c) for c in ablation_paired.columns]
    for metric in ("mae", "rmse"):
        b_col, c_col = f"{metric}_B_time_space_station", f"{metric}_C_gases_time_space_station"
        if b_col in ablation_paired and c_col in ablation_paired:
            ablation_paired[f"{metric}_improvement_C_vs_B_positive_is_better"] = ablation_paired[b_col] - ablation_paired[c_col]
            ablation_paired[f"{metric}_relative_improvement_C_vs_B"] = (ablation_paired[b_col] - ablation_paired[c_col]) / ablation_paired[b_col]
    ablation.to_csv(RESULTS / "comparacion_AB_C_validacion_2022.csv", index=False, encoding="utf-8-sig", float_format="%.8g")
    ablation_paired.to_csv(RESULTS / "mejora_incremental_gases_validacion_2022.csv", index=False, encoding="utf-8-sig", float_format="%.8g")

    (RESULTS / "seleccion_validacion_2022.json").write_text(json.dumps({
        "primary_target": "PM2.5",
        "selection_method": "Validation 2022 only: minimum MAE then RMSE, development stations only.",
        "station_holdout_group_not_used_for_selection": locked["station_holdout"]["station_codes_held_out"],
        "2022_prior_test_used": False,
        "2023_external_labels_used_for_selection": False,
        "targets": selections,
        "candidate_summary_rows": int(len(global_metrics)),
    }, ensure_ascii=False, indent=2), encoding="utf-8")

    # Refit only validation-locked choices on all trusted 2022 training+validation rows.
    output_model_hashes: dict[str, str] = {}
    for target, chosen in selections.items():
        cache = per_target_cache[target]
        target_column = TARGETS[target]
        final_rows = cache["common"].loc[cache["common"]["fecha"].between("2022-01-01", "2022-10-19")].copy()
        train_only_reference = cache["reference_for_final"]
        model_name = chosen["selected_model"]
        feature_set = chosen["selected_feature_set"]
        selected_bundle = fit_bundle(
            model_name, feature_set, final_rows, target, cache["threshold"],
            train_only_reference, "selected_by_2022_validation", chosen, lock_hash,
        )
        bundle_path = MODELS / f"modelo_seleccionado_{target.replace('.', '')}_2022_2023.joblib"
        joblib.dump(selected_bundle, bundle_path, compress=3)
        output_model_hashes[bundle_path.name] = sha256(bundle_path)

        model_config = {
            "experiment_id": locked["experiment_id"],
            "target": target,
            "target_column": target_column,
            "target_unit": "ug/m3",
            "selected_model": model_name,
            "selected_feature_set": feature_set,
            "selected_features": FEATURE_SETS.get(feature_set, {}),
            "model_parameters": MODEL_PARAMS.get(model_name, {"strategy": model_name}),
            "selection_source": "2022 validation; no use of prior 2022 test or 2023 labels",
            "validation_metrics": chosen["validation_metrics"],
            "final_refit_dates": ["2022-01-01", "2022-10-19"],
            "final_refit_rows": int(len(final_rows)),
            "final_refit_station_count": int(final_rows["station_id"].nunique()),
            "baseline_fit_rows_2022_training_only": train_only_reference["training_rows"],
            "baseline_history": "station+source HORA median; fallback station median, then global HORA median, then global median; fitted on training block only.",
            "high_concentration_threshold_train_p90_ug_m3": cache["threshold"],
            "cyclic_feature_definition": locked["cyclic_encoding"],
            "common_case_rule": locked["common_case_rule"],
            "preselection_file_sha256": lock_hash,
            "training_data_sha256": locked["prepared_2022_development_sha256"],
            "external_2023_sha256": locked["prepared_2023_external_sha256"],
            "artifact": bundle_path.name,
            "prediction_scope": "Same-hour RAMA-only estimate; not a future forecast.",
            "imputation": "None; exact-hour cases with target and four gases complete.",
        }
        (MODELS / f"configuracion_seleccionada_{target.replace('.', '')}.json").write_text(
            json.dumps(model_config, ensure_ascii=False, indent=2), encoding="utf-8"
        )

        # Fixed paired ablation of the validation-selected supervised family.
        paired_family = chosen["paired_ablation_algorithm_selected_by_2022_validation"]
        if paired_family:
            for paired_set in FEATURE_SETS:
                paired_bundle = fit_bundle(
                    paired_family, paired_set, final_rows, target, cache["threshold"],
                    train_only_reference, "preselected_paired_external_ablation", chosen, lock_hash,
                )
                paired_path = MODELS / f"ablacion_{target.replace('.', '')}_{paired_family}_{paired_set}.joblib"
                joblib.dump(paired_bundle, paired_path, compress=3)
                output_model_hashes[paired_path.name] = sha256(paired_path)

    (MODELS / "hashes_modelos_congelados.json").write_text(json.dumps({
        "frozen_preselection_sha256": lock_hash,
        "artifacts_sha256": output_model_hashes,
        "note": "All artifacts were fit using only RAMA 2022 train+validation; external 2023 metrics were not computed by this script.",
    }, ensure_ascii=False, indent=2), encoding="utf-8")

    # Validation plots only; no 2022 prior-test predictions/metrics are created.
    for target in TARGETS:
        subset = global_metrics.loc[
            global_metrics["target"].eq(target)
            & global_metrics["evaluation_scope"].eq("temporal_validation_seen")
        ].sort_values("mae")
        fig, ax = plt.subplots(figsize=(12, 6))
        labels = subset["candidate_id"].astype(str)
        colors = ["#475569" if "__baseline" in label else "#1d4ed8" if "A_gases" in label else "#0f766e" if "B_time_space_station" in label else "#7c3aed" for label in labels]
        ax.barh(labels, subset["mae"], color=colors)
        ax.invert_yaxis()
        ax.set_xlabel("MAE de validación (µg/m³)")
        ax.set_title(f"Candidatos elegidos sólo con validación 2022 | {target} | estaciones de desarrollo")
        fig.tight_layout()
        fig.savefig(FIGURES / f"seleccion_validacion_{target.replace('.', '')}.png", dpi=170)
        plt.close(fig)

        target_preds = predictions_df.loc[
            predictions_df["target"].eq(target)
            & predictions_df["evaluation_scope"].eq("temporal_validation_seen")
        ]
        chosen = selections[target]
        selected_pred = target_preds.loc[target_preds["candidate_id"].eq(chosen["selected_candidate"])]
        if not selected_pred.empty:
            monthly_rows = []
            for month, group in selected_pred.groupby("month", sort=True):
                monthly_rows.append({
                    "month": int(month),
                    "n": int(len(group)),
                    "mae": float(np.mean(np.abs(group["estimated"] - group["observed"]))),
                    "rmse": float(np.sqrt(np.mean((group["estimated"] - group["observed"]) ** 2))),
                })
            monthly = pd.DataFrame(monthly_rows)
            fig, ax = plt.subplots(figsize=(8, 4.8))
            ax.plot(monthly["month"], monthly["mae"], marker="o", label="MAE")
            ax.plot(monthly["month"], monthly["rmse"], marker="s", label="RMSE")
            ax.set_xticks(range(1, 13))
            ax.set_xlabel("Mes de validación 2022")
            ax.set_ylabel("Error (µg/m³)")
            ax.set_title(f"Error mensual del candidato seleccionado | {target}")
            ax.legend()
            fig.tight_layout()
            fig.savefig(FIGURES / f"error_mensual_validacion_{target.replace('.', '')}.png", dpi=170)
            plt.close(fig)
    print(json.dumps(selections, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()

