"""Shared features, estimators, train-only references and metrics."""
from __future__ import annotations

import hashlib
import math
from pathlib import Path

import numpy as np
import pandas as pd
from sklearn.compose import ColumnTransformer
from sklearn.ensemble import GradientBoostingRegressor, RandomForestRegressor
from sklearn.linear_model import LinearRegression
from sklearn.metrics import mean_absolute_error, mean_squared_error, r2_score
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import OneHotEncoder, StandardScaler


GASES = ["O3_ppm", "CO_ppm", "NO2_ppm", "SO2_ppm"]
TARGETS = {"PM2.5": "PM25_ug_m3", "PM10": "PM10_ug_m3"}
FEATURE_SETS = {
    "A_gases": {"numeric": GASES, "categorical": []},
    "B_time_space_station": {
        "numeric": ["hour_sin", "hour_cos", "month_sin", "month_cos", "lat", "lon"],
        "categorical": ["station_code"],
    },
    "C_gases_time_space_station": {
        "numeric": GASES + ["hour_sin", "hour_cos", "month_sin", "month_cos", "lat", "lon"],
        "categorical": ["station_code"],
    },
}
MODEL_NAMES = ("linear", "random_forest", "gradient_boosting")
MODEL_PARAMS = {
    "linear": {"scaler": "StandardScaler on numeric columns", "regressor": "LinearRegression"},
    "random_forest": {
        "n_estimators": 80, "max_depth": 10, "min_samples_leaf": 8,
        "max_features": 1.0, "n_jobs": -1, "random_state": 42,
    },
    "gradient_boosting": {
        "n_estimators": 80, "learning_rate": 0.05, "max_depth": 2,
        "min_samples_leaf": 8, "loss": "huber", "random_state": 42,
    },
}


def add_calendar_features(frame: pd.DataFrame) -> pd.DataFrame:
    out = frame.copy()
    source_hour = pd.to_numeric(out["hora_original"], errors="raise").astype(int)
    source_month = pd.to_datetime(out["fecha"], errors="raise").dt.month
    hour_angle = 2 * np.pi * (source_hour - 1) / 24.0
    month_angle = 2 * np.pi * (source_month - 1) / 12.0
    out["hour_sin"] = np.sin(hour_angle)
    out["hour_cos"] = np.cos(hour_angle)
    out["month_sin"] = np.sin(month_angle)
    out["month_cos"] = np.cos(month_angle)
    out["month"] = source_month.astype(int)
    return out


def make_estimator(model_name: str, feature_set: str):
    if model_name not in MODEL_NAMES or feature_set not in FEATURE_SETS:
        raise ValueError(f"Unknown candidate: {model_name}, {feature_set}")
    spec = FEATURE_SETS[feature_set]
    transformers = []
    if spec["numeric"]:
        transformers.append(("numeric", StandardScaler(), spec["numeric"]))
    if spec["categorical"]:
        transformers.append((
            "station",
            OneHotEncoder(handle_unknown="ignore", sparse_output=False),
            spec["categorical"],
        ))
    prep = ColumnTransformer(transformers, remainder="drop", verbose_feature_names_out=False)
    if model_name == "linear":
        regressor = LinearRegression()
    elif model_name == "random_forest":
        regressor = RandomForestRegressor(**MODEL_PARAMS[model_name])
    else:
        regressor = GradientBoostingRegressor(**MODEL_PARAMS[model_name])
    return Pipeline([("features", prep), ("regressor", regressor)])


def fit_reference_tables(train: pd.DataFrame, target_column: str) -> dict:
    if train.empty:
        raise ValueError("Cannot fit reference baselines on empty training data")
    values = train[target_column].astype(float)
    station_hour = train.groupby(["station_code", "hora_original"], observed=True)[target_column].median()
    station = train.groupby("station_code", observed=True)[target_column].median()
    hour = train.groupby("hora_original", observed=True)[target_column].median()
    return {
        "global_median": float(values.median()),
        "station_hour_medians": {(str(k1), int(k2)): float(v) for (k1, k2), v in station_hour.items()},
        "station_medians": {str(k): float(v) for k, v in station.items()},
        "hour_medians": {int(k): float(v) for k, v in hour.items()},
        "training_rows": int(len(train)),
    }


def predict_reference(table: dict, frame: pd.DataFrame, strategy: str) -> np.ndarray:
    if strategy == "constant_train_median":
        return np.full(len(frame), table["global_median"], dtype=float)
    if strategy != "station_hour_train_median":
        raise ValueError(strategy)
    station_codes = frame["station_code"].astype(str).to_numpy()
    hours = pd.to_numeric(frame["hora_original"], errors="raise").astype(int).to_numpy()
    exact = table["station_hour_medians"]
    station_values = table["station_medians"]
    hour_values = table["hour_medians"]
    result = np.empty(len(frame), dtype=float)
    global_median = float(table["global_median"])
    for i, (code, hour) in enumerate(zip(station_codes, hours)):
        result[i] = exact.get((code, int(hour)), station_values.get(code, hour_values.get(int(hour), global_median)))
    return result


def metrics(y, pred) -> dict:
    observed = np.asarray(y, dtype=float)
    estimated = np.asarray(pred, dtype=float)
    if len(observed) == 0:
        return {"n": 0, "mae": float("nan"), "rmse": float("nan"), "r2": float("nan"), "bias_estimate_minus_observed": float("nan")}
    return {
        "n": int(len(observed)),
        "mae": float(mean_absolute_error(observed, estimated)),
        "rmse": float(math.sqrt(mean_squared_error(observed, estimated))),
        "r2": float(r2_score(observed, estimated)) if len(observed) > 1 else float("nan"),
        "bias_estimate_minus_observed": float(np.mean(estimated - observed)),
    }


def sha256(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()

