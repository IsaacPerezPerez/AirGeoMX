"""Freeze station split, model candidates, time splits and the 2023 cohort."""
from __future__ import annotations

import hashlib
import json
from pathlib import Path

import numpy as np
import pandas as pd


DEV = Path(__file__).resolve().parents[1]
DATA = DEV / "datos"
CONFIG = DEV / "config"
MANIFEST = json.loads((DATA / "manifest_preparacion.json").read_text(encoding="utf-8"))
TRAIN_FILE = DATA / "rama_2022_desarrollo.csv"
EXTERNAL_FILE = DATA / "rama_2023_externo.csv"
TARGETS = {"PM2.5": "PM25_ug_m3", "PM10": "PM10_ug_m3"}
GASES = ["O3_ppm", "CO_ppm", "NO2_ppm", "SO2_ppm"]


def sha256(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def main() -> None:
    CONFIG.mkdir(parents=True, exist_ok=True)
    train_data = pd.read_csv(TRAIN_FILE, usecols=["station_code", "fecha"], low_memory=False)
    station_codes = sorted(train_data["station_code"].dropna().astype(str).unique().tolist())
    external = pd.read_csv(EXTERNAL_FILE, low_memory=False)
    external_keys: dict[str, dict] = {}
    for target, column in TARGETS.items():
        cohort = external.dropna(subset=[*GASES, column])[["station_id", "station_code", "fecha", "hora_original"]]
        keys_path = DATA / f"conjunto_externo_2023_claves_{target.replace('.', '')}.csv"
        cohort.sort_values(["station_id", "fecha", "hora_original"]).to_csv(keys_path, index=False, encoding="utf-8-sig")
        external_keys[target] = {
            "eligible_complete_case_rows": int(len(cohort)),
            "stations_with_complete_cases": int(cohort["station_id"].nunique()),
            "row_key_file": keys_path.name,
            "row_key_sha256": sha256(keys_path),
        }
    rng = np.random.default_rng(20261210)
    holdout_count = max(1, int(round(0.25 * len(station_codes))))
    held_out = sorted(rng.choice(station_codes, size=holdout_count, replace=False).astype(str).tolist())
    seen = sorted(set(station_codes) - set(held_out))

    config = {
        "experiment_id": "rama_pm25_pm10_2022_validation_2023_external",
        "frozen_before_model_fitting": True,
        "frozen_before_external_metric_evaluation": True,
        "prepared_2022_development_sha256": sha256(TRAIN_FILE),
        "prepared_2023_external_sha256": sha256(EXTERNAL_FILE),
        "source_archive_sha256": MANIFEST["2023_source"]["sha256"],
        "2022_dates": {
            "train": ["2022-01-01", "2022-08-07"],
            "validation": ["2022-08-08", "2022-10-19"],
            "excluded_prior_2022_test": ["2022-10-20", "2022-12-31"],
        },
        "2022_test_policy": "Never used in this follow-up; prior experiment examined it, so it is not an independent test here.",
        "station_holdout": {
            "purpose": "Separate spatial generalization audit, not used for candidate selection.",
            "random_seed": 20261210,
            "holdout_fraction_rounded": holdout_count / len(station_codes),
            "station_codes_held_out": held_out,
            "station_codes_seen_for_fit_and_temporal_selection": seen,
            "evaluation_dates": ["2022-08-08", "2022-10-19"],
            "fit_dates": ["2022-01-01", "2022-08-07"],
        },
        "common_case_rule": "For each target, include only rows with the target and all four gases present, within trusted in-scope RAMA stations; every model/configuration and its two baselines are scored on the same rows.",
        "feature_sets": {
            "A_gases": {"numeric": GASES, "categorical": []},
            "B_time_space_station": {
                "numeric": ["hour_sin", "hour_cos", "month_sin", "month_cos", "lat", "lon"],
                "categorical": ["station_code"],
            },
            "C_gases_time_space_station": {
                "numeric": GASES + ["hour_sin", "hour_cos", "month_sin", "month_cos", "lat", "lon"],
                "categorical": ["station_code"],
            },
        },
        "cyclic_encoding": {
            "hour_source_labels": "RAMA HORA 1-24, preserved unchanged. The workbook specification provides labels but does not state interval boundaries.",
            "hour_formula": "hour_sin=sin(2*pi*(HORA-1)/24), hour_cos=cos(2*pi*(HORA-1)/24); treats labels as 24 ordered source slots, no date/timezone shift.",
            "month_formula": "month_sin=sin(2*pi*(month-1)/12), month_cos=cos(2*pi*(month-1)/12).",
        },
        "station_processing": "OneHotEncoder(handle_unknown='ignore') for station code; numeric latitude/longitude included in B/C; linear estimators scale numeric variables with StandardScaler.",
        "model_candidates": {
            "baselines": {
                "constant_train_median": "Median of the fit partition only.",
                "station_hour_train_median": "Median by station_code+HORA from fit partition only; fallback to station median, then global HORA median, then global median. Unknown stations use global HORA fallback.",
            },
            "supervised_models": ["linear", "random_forest", "gradient_boosting"],
            "linear": {"scaler": "StandardScaler on numeric columns", "regressor": "LinearRegression"},
            "random_forest": {"n_estimators": 80, "max_depth": 10, "min_samples_leaf": 8, "max_features": 1.0, "n_jobs": -1, "random_state": 42},
            "gradient_boosting": {"n_estimators": 80, "learning_rate": 0.05, "max_depth": 2, "min_samples_leaf": 8, "loss": "huber", "random_state": 42},
            "hyperparameter_search": "None; use first experiment values where applicable.",
        },
        "selection": {
            "scope": "Development stations only; 2022 validation dates; all candidate models/configurations/baselines evaluated on identical target-specific complete cases.",
            "rule": "Lowest validation MAE, then validation RMSE; deterministic tie-break by model and feature-set name.",
            "gases_incremental_comparison": "Paired A/B/C model-family comparison on identical validation rows, with B vs C measuring incremental gas value.",
            "final_refit_for_2023": "Refit validation-selected model/configuration on all trusted RAMA stations using 2022 training+validation dates only. Baselines and high-concentration thresholds use the 2022 training block only.",
        },
        "high_concentration": {
            "definition": "Target value >= target-specific 90th percentile.",
            "threshold_fit_scope": "Only 2022 training rows from development stations (held-out stations excluded); no validation or 2023 target values used.",
        },
        "external_2023": {
            "date_range": ["2023-01-01", "2023-12-31"],
            "network": "RAMA only.",
            "hour_labels": [1, 24],
            "test_cohorts": external_keys,
            "evaluation_policy": "Evaluate the frozen validation-selected model per target and training-only references. Do not select, tune or refit from external results.",
        },
    }
    out = CONFIG / "preseleccion_congelada.json"
    out.write_text(json.dumps(config, ensure_ascii=False, indent=2), encoding="utf-8")
    lock_hash = sha256(out)
    (CONFIG / "hash_preseleccion_congelada.json").write_text(
        json.dumps({"file": out.name, "sha256": lock_hash}, indent=2), encoding="utf-8"
    )
    print(json.dumps({
        "preselection_sha256": lock_hash,
        "station_count": len(station_codes),
        "development_station_count": len(seen),
        "heldout_station_codes": held_out,
        "external_cohorts": external_keys,
        "external_dataset_sha256": config["prepared_2023_external_sha256"],
    }, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()

