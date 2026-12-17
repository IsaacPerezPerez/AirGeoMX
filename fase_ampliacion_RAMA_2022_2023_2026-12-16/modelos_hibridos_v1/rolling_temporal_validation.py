"""Rolling-origin temporal robustness check, kept separate from selection."""
from __future__ import annotations

import json
import sys
import types
from pathlib import Path

import numpy as np
import pandas as pd
from sklearn.linear_model import LinearRegression
from sklearn.metrics import mean_absolute_error, mean_squared_error, r2_score
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler

HERE = Path(__file__).resolve().parent
PHASE = HERE.parent
ROOT = PHASE.parent
sys.path.insert(0, str(PHASE))
# This check consumes an already prepared panel and never opens an .xls file.
if "xlrd" not in sys.modules:
    sys.modules["xlrd"] = types.ModuleType("xlrd")
import audit_rama_ampliada as audit  # noqa: E402
from run_hybrid_experiment import spatial_predictions  # noqa: E402

RESULTS = HERE / "resultados"
PANEL_PATH = RESULTS / "panel_RAMA_REDMet_2022_32_estaciones.csv.gz"
STATIONS_PATH = ROOT / "desarrollo_modelo_particulas_2022_2023_2026-12-10" / "datos" / "estaciones_rama_incluidas.csv"
POLICY_PATH = RESULTS / "seleccion_hibrido_sin_meteo_2022.json"
KEYS = ["station_code", "fecha", "hora_original"]
GAS4 = ["O3_ppm", "CO_ppm", "NO2_ppm", "SO2_ppm"]
FEATURE_SETS = {
    "gas4": GAS4,
    "gas4_NO": ["O3_ppm", "CO_ppm", "NO_ppm", "SO2_ppm"],
    "gas4_NOX": ["O3_ppm", "CO_ppm", "NOX_ppm", "SO2_ppm"],
    "gas4_weather": GAS4 + ["TMP_C", "RH_pct", "WSP_m_s", "WDR_sin", "WDR_cos"],
}
CONTEXT = ["hour_sin", "hour_cos", "month_sin", "month_cos", "lat", "lon"]
NONNEGATIVE_FEATURES = set(GAS4 + ["NO_ppm", "NOX_ppm", "PM25_ug_m3", "PM10_ug_m3", "RH_pct", "WSP_m_s"])
FOLDS = [
    ("rolling_1_train_jan_mar_validate_apr_may", "2022-03-31", "2022-04-01", "2022-05-31"),
    ("rolling_2_train_jan_may_validate_jun_jul", "2022-05-31", "2022-06-01", "2022-07-31"),
    ("rolling_3_train_jan_aug07_validate_aug08_oct19", "2022-08-07", "2022-08-08", "2022-10-19"),
]
TARGETS = {"PM2.5": "PM25_ug_m3", "PM10": "PM10_ug_m3"}


def score(obs: np.ndarray, pred: np.ndarray, denominator: int, negative: int = 0) -> dict:
    mask = np.isfinite(obs) & np.isfinite(pred)
    obs, pred = obs[mask], pred[mask]
    if not len(obs):
        return {"n": 0, "coverage_pct": 0, "mae": None, "rmse": None, "r2": None,
                "bias": None, "negative_predictions": negative}
    return {"n": int(len(obs)), "coverage_pct": 100 * len(obs) / denominator if denominator else None,
            "mae": float(mean_absolute_error(obs, pred)),
            "rmse": float(mean_squared_error(obs, pred) ** .5),
            "r2": float(r2_score(obs, pred)) if len(obs) > 1 else None,
            "bias": float(np.mean(pred - obs)), "negative_predictions": int(negative)}


def compose(candidates: dict[str, pd.DataFrame], order: list[str]) -> tuple[pd.DataFrame, int]:
    index = sorted(set().union(*(set(frame.index) for frame in candidates.values())))
    if not index:
        return pd.DataFrame(columns=["observed", "prediction", "chosen_method"]), 0
    out = pd.DataFrame(index=pd.MultiIndex.from_tuples(index, names=KEYS))
    out["observed"] = np.nan
    out["prediction"] = np.nan
    out["chosen_method"] = ""
    for frame in candidates.values():
        out.loc[frame.index, "observed"] = frame.observed
    negative_rejected = 0
    for method in order:
        frame = candidates.get(method)
        if frame is None or frame.empty:
            continue
        values = frame.prediction
        negative_rejected += int(values.lt(0).sum())
        valid = values.ge(0) & np.isfinite(values)
        eligible = out.prediction.isna() & out.index.isin(frame.index[valid])
        keys = out.index[eligible]
        if len(keys):
            out.loc[keys, "prediction"] = frame.loc[keys, "prediction"].to_numpy(float)
            out.loc[keys, "chosen_method"] = method
    return out.loc[out.prediction.notna()].copy(), negative_rejected


def main() -> None:
    panel = pd.read_csv(PANEL_PATH, parse_dates=["fecha"])
    panel["station_code"] = panel.station_code.astype(str)
    panel["fecha"] = panel.fecha.dt.strftime("%Y-%m-%d")
    stations = pd.read_csv(STATIONS_PATH, encoding="utf-8-sig")
    stations = stations.loc[stations.source_system.eq("RAMA")].copy()
    stations.station_code = stations.station_code.astype(str)
    codes = sorted(stations.station_code.unique())
    if panel.duplicated(KEYS).any() or len(panel) != 32 * 8760 or len(codes) != 32:
        raise ValueError("RAMA 2022 panel failed key/roster validation")
    policies = {item["target"]: item for item in json.loads(POLICY_PATH.read_text(encoding="utf-8"))}
    non_holdout = ~panel.station_code.isin(audit.HOLDOUT)
    panel_dates = panel.fecha
    rows = []
    for target, target_col in TARGETS.items():
        complement = "PM10_ug_m3" if target == "PM2.5" else "PM25_ug_m3"
        features = {**FEATURE_SETS, "gas4_other_particle": GAS4 + [complement]}
        idw_values, idw_support = spatial_predictions(panel, stations, target_col, codes)
        policy_order = policies[target]["candidate_order"]
        for fold_name, train_end, valid_start, valid_end in FOLDS:
            train_period = panel_dates.le(train_end) & non_holdout & panel[target_col].notna()
            valid_period = panel_dates.between(valid_start, valid_end) & non_holdout & panel[target_col].notna()
            candidates: dict[str, pd.DataFrame] = {}
            denominator = int(valid_period.sum())
            for method, input_cols in features.items():
                required_nonnegative = [column for column in input_cols if column in NONNEGATIVE_FEATURES]
                valid_inputs = panel[input_cols].notna().all(axis=1) & panel[required_nonnegative].ge(0).all(axis=1)
                train_mask = train_period & valid_inputs
                valid_mask = valid_period & valid_inputs
                train, valid = panel.loc[train_mask], panel.loc[valid_mask]
                if len(train) < 500 or train.station_code.nunique() < 3 or valid.empty:
                    continue
                cols = [*input_cols, *CONTEXT]
                model = make_pipeline(StandardScaler(), LinearRegression())
                model.fit(train[cols].to_numpy(float), train[target_col].to_numpy(float))
                prediction = model.predict(valid[cols].to_numpy(float))
                output = valid[[*KEYS, target_col]].copy().rename(columns={target_col: "observed"})
                output["prediction"] = prediction
                candidates[method] = output.set_index(KEYS).sort_index()
                negative = int((prediction < 0).sum())
                rows.append({"target": target, "fold": fold_name, "method": method,
                             "training_start": "2022-01-01", "training_end": train_end,
                             "training_rows": len(train), "training_stations": int(train.station_code.nunique()),
                             "validation_start": valid_start, "validation_end": valid_end,
                             **score(valid[target_col].to_numpy(float), prediction, denominator, negative)})

            valid_idw = valid_period.to_numpy() & idw_support & np.isfinite(idw_values)
            idw_frame = panel.loc[valid_idw, [*KEYS, target_col]].copy().rename(columns={target_col: "observed"})
            idw_frame["prediction"] = idw_values[valid_idw]
            candidates["idw_pm_direct_p2_k5"] = idw_frame.set_index(KEYS).sort_index()
            rows.append({"target": target, "fold": fold_name, "method": "idw_pm_direct_p2_k5",
                         "training_start": "same-hour observations from other stations",
                         "training_end": "no target-station values used", "training_rows": None,
                         "training_stations": None, "validation_start": valid_start,
                         "validation_end": valid_end,
                         **score(idw_frame.observed.to_numpy(float), idw_frame.prediction.to_numpy(float), denominator)})
            hybrid, rejected = compose(candidates, policy_order)
            hybrid_scores = score(hybrid.observed.to_numpy(float), hybrid.prediction.to_numpy(float), denominator)
            rows.append({"target": target, "fold": fold_name,
                         "method": "hybrid_2022_selected_order_nonnegative_fallback",
                         "selected_order": " > ".join(policy_order),
                         "training_start": "candidate models follow rolling fold; IDW same-hour donors",
                         "training_end": train_end, "training_rows": None, "training_stations": None,
                         "validation_start": valid_start, "validation_end": valid_end,
                         **hybrid_scores, "rejected_negative_candidate_predictions": rejected})
    result = pd.DataFrame(rows)
    result.to_csv(RESULTS / "validacion_temporal_origen_movil_2022.csv", index=False, encoding="utf-8-sig")
    print(result.to_string(index=False))


if __name__ == "__main__":
    main()
