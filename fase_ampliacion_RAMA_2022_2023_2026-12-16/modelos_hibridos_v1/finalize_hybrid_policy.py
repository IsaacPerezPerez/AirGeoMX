"""Freeze and score the no-meteorology hybrid from RAMA 2022 only.

The final policy is selected from 2022 only. Preliminary metrics for weather
candidates on 2023 were already seen in this phase, so final 2023 diagnostics
are not blind or independent acceptance. Negative outputs are rejected without
clipping; the next admitted predeclared method may be tried.
"""
from __future__ import annotations

import json
from pathlib import Path

import numpy as np
import pandas as pd
from sklearn.metrics import mean_absolute_error, mean_squared_error, r2_score

HERE = Path(__file__).resolve().parent
OUT = HERE / "resultados"
VAL = OUT / "predicciones_validacion_2022.csv.gz"
EXT = OUT / "predicciones_candidatas_hibridas_2023.csv.gz"
FROZEN_PAIR = OUT / "comparacion_2023_pareada_modelo_congelado.csv.gz"
COVERAGE = OUT / "cobertura_y_huecos_2023.csv"
PANEL_2022 = OUT / "panel_RAMA_REDMet_2022_32_estaciones.csv.gz"
PANEL_2023 = OUT / "panel_RAMA_REDMet_2023_32_estaciones.csv.gz"
KEYS = ["station_code", "fecha", "hora_original"]
GAS4 = ["O3_ppm", "CO_ppm", "NO2_ppm", "SO2_ppm"]
BASE = ["gas4_other_particle", "idw_pm_direct_p2_k5", "gas4"]
ORDERS = {
    "peer_IDW_gas4": ["gas4_other_particle", "idw_pm_direct_p2_k5", "gas4"],
    "IDW_peer_gas4": ["idw_pm_direct_p2_k5", "gas4_other_particle", "gas4"],
}
TARGET_COLUMNS = {"PM2.5": "PM25_ug_m3", "PM10": "PM10_ug_m3"}
HOLDOUT = {"ACO", "AJM", "ATI", "BJU", "FAC", "MON", "SAG", "TLI"}


def metrics(frame: pd.DataFrame) -> dict:
    if frame.empty:
        return {"n": 0, "mae": None, "rmse": None, "r2": None, "bias": None}
    obs = frame.observed.to_numpy(float)
    pred = frame.prediction.to_numpy(float)
    return {"n": len(frame), "mae": float(mean_absolute_error(obs, pred)),
            "rmse": float(mean_squared_error(obs, pred) ** .5),
            "r2": float(r2_score(obs, pred)) if len(frame) > 1 else None,
            "bias": float(np.mean(pred - obs))}


def compose(frame: pd.DataFrame, target: str, methods: list[str], *, scope_col: str | None = None,
            scope: str | None = None, observed_only: bool = True,
            missing_only: bool = False,
            allowed_by_method: dict[str, set[str]] | None = None) -> tuple[pd.DataFrame, int]:
    data = frame.loc[frame.target.eq(target)].copy()
    if scope_col:
        data = data.loc[data[scope_col].eq(scope)]
    if observed_only:
        data = data.loc[data.observed.notna()]
    if missing_only:
        data = data.loc[data.target_missing.astype(bool)]
    data = data.loc[data.method.isin(methods)]
    # The frozen v3 gas model's simultaneous nonnegative-input rule is retained
    # for gas regressions. Direct IDW has no gas inputs and is evaluated on its
    # own same-hour spatial support, so a negative unrelated gas cannot gate it.
    gas_models = {"gas4", "gas4_other_particle", "gas4_NO", "gas4_NOX", "gas4_weather"}
    data = data.loc[~data.method.isin(gas_models) | data.gases_valid.fillna(False)]
    if allowed_by_method is not None:
        permitted = data.apply(lambda row: str(row.station_code) in allowed_by_method.get(str(row.method), set()), axis=1)
        data = data.loc[permitted]
    keys = [*KEYS]
    if data.duplicated([*keys, "method"]).any():
        raise ValueError(f"Duplicate candidate key for {target}/{scope}")
    pivot = data.pivot(index=keys, columns="method", values="prediction")
    observations = data.drop_duplicates(keys).set_index(keys).observed
    out = pd.DataFrame({"observed": observations}).reindex(pivot.index)
    out["prediction"] = np.nan
    out["chosen_method"] = ""
    rejected_negative = 0
    for method in methods:
        if method not in pivot:
            continue
        candidate = pd.to_numeric(pivot[method], errors="coerce")
        rejected_negative += int((candidate < 0).sum())
        accept = out.prediction.isna() & candidate.ge(0) & np.isfinite(candidate)
        out.loc[accept, "prediction"] = candidate.loc[accept]
        out.loc[accept, "chosen_method"] = method
    return out.loc[out.prediction.notna()].reset_index(), rejected_negative


def source_count(frame: pd.DataFrame, target: str, missing: bool) -> int:
    target_rows = frame.loc[frame.target.eq(target)]
    if missing:
        target_rows = target_rows.loc[target_rows.target_missing.astype(bool)]
    return int(target_rows[[*KEYS]].drop_duplicates().shape[0])


def main() -> None:
    val = pd.read_csv(VAL)
    ext = pd.read_csv(EXT)
    gap_source = pd.read_csv(COVERAGE)
    panel_2022 = pd.read_csv(PANEL_2022, parse_dates=["fecha"])
    panel_2023 = pd.read_csv(PANEL_2023, parse_dates=["fecha"])
    for panel in (panel_2022, panel_2023):
        panel["station_code"] = panel.station_code.astype(str)
        panel["fecha"] = panel.fecha.dt.strftime("%Y-%m-%d")
        panel["gases_valid"] = panel[GAS4].notna().all(axis=1) & panel[GAS4].ge(0).all(axis=1)
    val = val.merge(panel_2022[[*KEYS, "gases_valid"]], on=KEYS, how="left", validate="many_to_one")
    ext = ext.merge(panel_2023[[*KEYS, "gases_valid"]], on=KEYS, how="left", validate="many_to_one")
    station_scores = pd.read_csv(OUT / "metricas_por_estacion_2022.csv")
    coverage_2022 = pd.read_csv(OUT / "cobertura_candidatos_2022.csv")
    method_names = [*BASE]
    min_validation_rows_per_method_station = 500
    allowed_by_target: dict[str, dict[str, set[str]]] = {}
    for target in ("PM2.5", "PM10"):
        allowed_by_target[target] = {}
        for method in method_names:
            scored = station_scores.loc[
                station_scores.target.eq(target) & station_scores.method.eq(method)
                & station_scores.support_n.ge(min_validation_rows_per_method_station), "station_code"
            ]
            allowed_by_target[target][method] = set(scored.astype(str))
    selected = []
    val_rows = []
    all_orders_val: dict[tuple[str, str], pd.DataFrame] = {}
    for target in ("PM2.5", "PM10"):
        order_scores = []
        for label, order in ORDERS.items():
            scores = {}
            rejected = {}
            for scope in ("temporal_seen_station", "spatial_same_period", "spatiotemporal_holdout"):
                permitted = allowed_by_target[target]
                scored, n_rej = compose(val, target, order, scope_col="scope", scope=scope,
                                        allowed_by_method=permitted)
                denominator = int(coverage_2022.loc[
                    coverage_2022.target.eq(target) & coverage_2022.scope.eq(scope)
                    & coverage_2022.method.eq("gas4"), "target_observed_denominator"].iloc[0])
                validation_mask = {
                    "temporal_seen_station": ~panel_2022.station_code.isin(HOLDOUT)
                        & panel_2022.fecha.between("2022-08-08", "2022-10-19"),
                    "spatial_same_period": panel_2022.station_code.isin(HOLDOUT)
                        & panel_2022.fecha.between("2022-01-01", "2022-08-07"),
                    "spatiotemporal_holdout": panel_2022.station_code.isin(HOLDOUT)
                        & panel_2022.fecha.between("2022-08-08", "2022-10-19"),
                }[scope]
                joint_valid_denominator = int((validation_mask & panel_2022[TARGET_COLUMNS[target]].notna()
                                                & panel_2022.gases_valid).sum())
                scores[scope] = metrics(scored)
                rejected[scope] = n_rej
                if scope == "temporal_seen_station":
                    all_orders_val[(target, label)] = scored
                val_rows.append({"target": target, "policy": label, "scope": scope,
                                 "observed_denominator": denominator,
                                 "joint_gas_valid_denominator": joint_valid_denominator,
                                 "coverage_pct": 100 * len(scored) / denominator if denominator else None,
                                 "rejected_negative_candidates": n_rej,
                                 **scores[scope]})
            order_scores.append((scores["temporal_seen_station"]["mae"],
                                 scores["temporal_seen_station"]["rmse"], label,
                                 scores, rejected))
        winner = min(order_scores, key=lambda row: (row[0], row[1], row[2]))
        selected.append({"target": target, "selected_policy": winner[2],
                         "selection_scope": "RAMA 2022 temporal_seen_station only",
                         "selection_rule": "method-specific admissible inputs; lowest MAE then RMSE on 2022 temporal validation; negative model outputs rejected without clipping",
                         "validation": winner[3], "rejected_negative_candidates": winner[4],
                         "min_validation_rows_per_method_station": min_validation_rows_per_method_station,
                         "method_admission_station_codes": {method: sorted(codes) for method, codes in allowed_by_target[target].items()},
                         "external_2023_used_for_selection": False,
                         "external_2023_blind_independence": False,
                         "external_2023_note": "Preliminary candidate metrics for this year were viewed earlier in the phase; final-policy results are descriptive, not blind independent acceptance.",
                         "candidate_order": ORDERS[winner[2]]})

    # External evaluation is a one-time diagnostic after policy and order are frozen.
    external_rows, gap_rows, hybrid_rows = [], [], []
    frozen = pd.read_csv(FROZEN_PAIR)
    frozen["fecha"] = frozen.fecha.astype(str)
    for item in selected:
        target = item["target"]
        order = ORDERS[item["selected_policy"]]
        target_ext = ext.loc[ext.target.eq(target)].copy()
        target_ext["fecha"] = target_ext.fecha.astype(str)
        missing_total = int(gap_source.loc[
            gap_source.target.eq(target) & gap_source.condition.eq("target_missing"), "rows"].iloc[0])
        observed_total = 32 * 8760 - missing_total
        joint_gas_observed = int((panel_2023[TARGET_COLUMNS[target]].notna() & panel_2023.gases_valid).sum())
        joint_gas_missing = int((panel_2023[TARGET_COLUMNS[target]].isna() & panel_2023.gases_valid).sum())
        permitted = allowed_by_target[target]
        ext_obs, rejected_obs = compose(target_ext, target, order, observed_only=True,
                                        allowed_by_method=permitted)
        ext_missing, rejected_missing = compose(target_ext, target, order, observed_only=False,
                                                missing_only=True, allowed_by_method=permitted)
        ext_missing_count = len(ext_missing)
        # Include every station/date/HORA prediction generated for the frozen policy.
        chosen = compose(target_ext, target, order, observed_only=False,
                         allowed_by_method=permitted)[0]
        chosen["target"] = target
        hybrid_rows.append(chosen)
        external_rows.append({"target": target, "policy": item["selected_policy"],
                              "scope": "RAMA 2023 one-time external diagnostic",
                              "observed_denominator": observed_total,
                              "joint_gas_valid_denominator": joint_gas_observed,
                              "coverage_pct": 100 * len(ext_obs) / observed_total if observed_total else None,
                              "rejected_negative_candidates": rejected_obs,
                              **metrics(ext_obs)})
        gap_rows.append({"target": target, "policy": item["selected_policy"],
                         "scope": "RAMA 2023 availability only; not an accuracy estimate",
                         "target_missing_denominator": missing_total,
                         "joint_gas_valid_missing_rows": joint_gas_missing,
                         "hybrid_supported_missing": ext_missing_count,
                         "coverage_pct": 100 * ext_missing_count / missing_total if missing_total else None,
                         "rejected_negative_candidates": rejected_missing,
                         "chosen_methods": json.dumps(chosen.loc[chosen.observed.isna(), "chosen_method"].value_counts().to_dict(),
                                                      ensure_ascii=False, sort_keys=True)})

        # Paired comparison on the original frozen-C keys, without selecting on this year.
        frozen_target = frozen.loc[frozen.target.eq(target), [*KEYS, "observed", "estimated"]].copy()
        new_target = ext_obs[[*KEYS, "observed", "prediction", "chosen_method"]].copy()
        paired = frozen_target.merge(new_target, on=KEYS, how="inner", suffixes=("_frozen", "_hybrid"), validate="one_to_one")
        paired = paired.loc[paired.estimated.notna() & paired.prediction.notna()]
        for model_name, column in (("frozen_C", "estimated"), ("hybrid_no_weather", "prediction")):
            part = pd.DataFrame({"observed": paired["observed_frozen"],
                                 "prediction": paired[column]})
            external_rows.append({"target": target, "policy": item["selected_policy"],
                                  "scope": f"same {len(paired)} frozen-C evaluated keys",
                                  "model": model_name, "observed_denominator": len(paired),
                                  "coverage_pct": 100.0, **metrics(part)})

    policy_path = OUT / "seleccion_hibrido_sin_meteo_2022.json"
    policy_path.write_text(json.dumps(selected, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    pd.DataFrame(val_rows).to_csv(OUT / "metricas_hibrido_sin_meteo_2022.csv", index=False, encoding="utf-8-sig")
    pd.DataFrame(external_rows).to_csv(OUT / "metricas_hibrido_sin_meteo_2023_una_vez.csv", index=False, encoding="utf-8-sig")
    pd.DataFrame(gap_rows).to_csv(OUT / "cobertura_hibrido_sin_meteo_2023.csv", index=False, encoding="utf-8-sig")
    hybrid = pd.concat(hybrid_rows, ignore_index=True)
    hybrid.to_csv(OUT / "predicciones_hibridas_sin_meteo_2023.csv.gz", index=False, compression="gzip")
    print(json.dumps({"selected": selected, "validation_rows": val_rows,
                      "external_rows": external_rows, "missing_support": gap_rows,
                      "policy_file": str(policy_path)}, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
