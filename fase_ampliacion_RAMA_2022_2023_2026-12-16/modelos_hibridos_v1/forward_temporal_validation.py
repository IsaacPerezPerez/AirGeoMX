"""Two forward temporal checks with policy choice isolated from its test block.

Regressions are refit using only dates before each selection/test window. The
method order and per-method station admission are selected on the preceding
window; reported test metrics use the next later window.
"""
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
if "xlrd" not in sys.modules:
    sys.modules["xlrd"] = types.ModuleType("xlrd")
import audit_rama_ampliada as audit  # noqa: E402
from run_hybrid_experiment import spatial_predictions  # noqa: E402

RESULTS = HERE / "resultados"
PANEL_PATH = RESULTS / "panel_RAMA_REDMet_2022_32_estaciones.csv.gz"
STATIONS_PATH = ROOT / "desarrollo_modelo_particulas_2022_2023_2026-12-10" / "datos" / "estaciones_rama_incluidas.csv"
KEYS = ["station_code", "fecha", "hora_original"]
GAS4 = ["O3_ppm", "CO_ppm", "NO2_ppm", "SO2_ppm"]
CONTEXT = ["hour_sin", "hour_cos", "month_sin", "month_cos", "lat", "lon"]
TARGETS = {"PM2.5": "PM25_ug_m3", "PM10": "PM10_ug_m3"}
ORDERS = {
    "peer_IDW_gas4": ["gas4_other_particle", "idw_pm_direct_p2_k5", "gas4"],
    "IDW_peer_gas4": ["idw_pm_direct_p2_k5", "gas4_other_particle", "gas4"],
}
FOLDS = [
    {"name": "forward_apr_may_to_jun_jul", "select_train_end": "2022-03-31",
     "select_start": "2022-04-01", "select_end": "2022-05-31", "test_end": "2022-07-31"},
    {"name": "forward_jun_jul_to_aug_oct", "select_train_end": "2022-05-31",
     "select_start": "2022-06-01", "select_end": "2022-07-31", "test_end": "2022-10-19"},
]
MIN_STATION_ROWS = 500


def score(frame: pd.DataFrame, denominator: int) -> dict:
    if frame.empty:
        return {"n": 0, "coverage_pct": 0.0, "mae": None, "rmse": None, "r2": None, "bias": None}
    observed = frame.observed.to_numpy(float)
    prediction = frame.prediction.to_numpy(float)
    return {"n": int(len(frame)), "coverage_pct": 100.0 * len(frame) / denominator if denominator else None,
            "mae": float(mean_absolute_error(observed, prediction)),
            "rmse": float(mean_squared_error(observed, prediction) ** .5),
            "r2": float(r2_score(observed, prediction)) if len(frame) > 1 else None,
            "bias": float(np.mean(prediction - observed))}


def fit_candidates(panel: pd.DataFrame, target_col: str, train_end: str, valid_start: str,
                   valid_end: str, idw_values: np.ndarray, idw_support: np.ndarray) -> tuple[dict[str, pd.DataFrame], int]:
    non_holdout = ~panel.station_code.isin(audit.HOLDOUT)
    target_observed = panel[target_col].notna()
    period = panel.fecha.between(valid_start, valid_end)
    denominator = int((period & non_holdout & target_observed).sum())
    complement = "PM10_ug_m3" if target_col == "PM25_ug_m3" else "PM25_ug_m3"
    methods = {"gas4_other_particle": [*GAS4, complement], "gas4": GAS4}
    candidates: dict[str, pd.DataFrame] = {}
    for method, inputs in methods.items():
        train_valid = panel[inputs].notna().all(axis=1) & panel[inputs].ge(0).all(axis=1)
        train_mask = panel.fecha.le(train_end) & non_holdout & target_observed & train_valid
        eval_mask = period & non_holdout & target_observed & train_valid
        train, valid = panel.loc[train_mask], panel.loc[eval_mask]
        if len(train) < 500 or train.station_code.nunique() < 3 or valid.empty:
            candidates[method] = pd.DataFrame(columns=[*KEYS, "observed", "prediction"])
            continue
        model = make_pipeline(StandardScaler(), LinearRegression())
        model.fit(train[[*inputs, *CONTEXT]].to_numpy(float), train[target_col].to_numpy(float))
        output = valid[KEYS + [target_col]].copy().rename(columns={target_col: "observed"})
        output["prediction"] = model.predict(valid[[*inputs, *CONTEXT]].to_numpy(float))
        candidates[method] = output
    idw_mask = period.to_numpy() & non_holdout.to_numpy() & target_observed.to_numpy() & idw_support & np.isfinite(idw_values)
    idw = panel.loc[idw_mask, [*KEYS, target_col]].copy().rename(columns={target_col: "observed"})
    idw["prediction"] = idw_values[idw_mask]
    candidates["idw_pm_direct_p2_k5"] = idw
    return candidates, denominator


def admissible_by_method(candidates: dict[str, pd.DataFrame]) -> dict[str, set[str]]:
    admitted = {}
    for method, frame in candidates.items():
        valid = frame.loc[np.isfinite(pd.to_numeric(frame.prediction, errors="coerce")) & frame.prediction.ge(0)]
        counts = valid.groupby("station_code").size()
        admitted[method] = set(counts.loc[counts.ge(MIN_STATION_ROWS)].index.astype(str))
    return admitted


def compose(candidates: dict[str, pd.DataFrame], order: list[str], admitted: dict[str, set[str]]) -> pd.DataFrame:
    result = None
    for method in order:
        frame = candidates.get(method, pd.DataFrame())
        if frame.empty:
            continue
        frame = frame.loc[frame.station_code.astype(str).isin(admitted.get(method, set()))
                          & np.isfinite(pd.to_numeric(frame.prediction, errors="coerce"))
                          & frame.prediction.ge(0), [*KEYS, "observed", "prediction"]]
        frame = frame.drop_duplicates(KEYS)
        if result is None:
            result = frame.copy()
            result["chosen_method"] = method
        else:
            new = frame.merge(result[KEYS], on=KEYS, how="left", indicator=True)
            new = new.loc[new._merge.eq("left_only")].drop(columns="_merge")
            if not new.empty:
                new["chosen_method"] = method
                result = pd.concat([result, new], ignore_index=True)
    return result if result is not None else pd.DataFrame(columns=[*KEYS, "observed", "prediction", "chosen_method"])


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
    rows = []
    for target, target_col in TARGETS.items():
        clean_for_idw = panel.copy()
        clean_for_idw.loc[pd.to_numeric(clean_for_idw[target_col], errors="coerce").lt(0), target_col] = np.nan
        idw_values, idw_support = spatial_predictions(clean_for_idw, stations, target_col, codes)
        complement = "PM10_ug_m3" if target == "PM2.5" else "PM25_ug_m3"
        for fold in FOLDS:
            select_candidates, select_denominator = fit_candidates(
                panel, target_col, fold["select_train_end"], fold["select_start"], fold["select_end"], idw_values, idw_support)
            allowed = admissible_by_method(select_candidates)
            order_scores = []
            for policy, order in ORDERS.items():
                selected_predictions = compose(select_candidates, order, allowed)
                selected_metrics = score(selected_predictions, select_denominator)
                order_scores.append((selected_metrics["mae"] if selected_metrics["mae"] is not None else float("inf"),
                                     selected_metrics["rmse"] if selected_metrics["rmse"] is not None else float("inf"),
                                     policy, selected_metrics, order))
            winner = min(order_scores, key=lambda item: (item[0], item[1], item[2]))
            _, _, selected_policy, select_metrics, selected_order = winner
            train_for_test_end = fold["select_end"]
            test_start = (pd.Timestamp(fold["select_end"]) + pd.Timedelta(days=1)).strftime("%Y-%m-%d")
            test_candidates, test_denominator = fit_candidates(
                panel, target_col, train_for_test_end, test_start, fold["test_end"], idw_values, idw_support)
            test_predictions = compose(test_candidates, selected_order, allowed)
            test_metrics = score(test_predictions, test_denominator)
            common = {"target": target, "fold": fold["name"], "selected_policy": selected_policy,
                      "selected_order": " > ".join(selected_order),
                      "minimum_selection_rows_per_method_station": MIN_STATION_ROWS,
                      "station_admission_counts": json.dumps({m: len(sites) for m, sites in allowed.items()}, sort_keys=True),
                      "selection_train_end": fold["select_train_end"],
                      "selection_start": fold["select_start"], "selection_end": fold["select_end"],
                      "forward_test_start": test_start, "forward_test_end": fold["test_end"]}
            rows.append({**common, "stage": "policy_selection_window", "denominator_observed": select_denominator,
                         **select_metrics, "not_used_for_fold_selection": False, "project_wide_blind": False})
            rows.append({**common, "stage": "forward_test_after_selection", "denominator_observed": test_denominator,
                         **test_metrics, "not_used_for_fold_selection": True, "project_wide_blind": False})
    out = pd.DataFrame(rows)
    out_path = RESULTS / "validacion_temporal_forward_2022.csv"
    out.to_csv(out_path, index=False, encoding="utf-8-sig")
    print(out.to_string(index=False))
    print(f"\nSaved: {out_path}")


if __name__ == "__main__":
    main()
