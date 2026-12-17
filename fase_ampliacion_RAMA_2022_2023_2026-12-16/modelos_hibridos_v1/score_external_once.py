from __future__ import annotations

import json
from pathlib import Path

import joblib
import numpy as np
import pandas as pd

from run_hybrid_experiment import (
    CONTEXT, GAS4, HOLDOUT, KEYS, METEO, MODELS, OUT, RESULTS, ROOT, STATIONS_PATH,
    TARGETS, compose_hybrid, load_panel, metrics, spatial_predictions,
)

EXP = ROOT / "desarrollo_modelo_particulas_2022_2023_2026-12-10"
OLD_PREDS = EXP / "resultados" / "predicciones_externas_2023.csv"
OLD_MODEL_ID = "linear__C_gases_time_space_station"
METHODS = ("gas4", "gas4_NO", "gas4_NOX", "gas4_weather", "gas4_other_particle", "idw_pm_direct_p2_k5")


def main() -> None:
    all_preds = []
    external_metrics = []
    paired_rows = []
    stations = pd.read_csv(STATIONS_PATH, encoding="utf-8-sig")
    stations = stations.loc[stations.source_system.eq("RAMA")].copy()
    stations.station_code = stations.station_code.astype(str)
    codes = sorted(stations.station_code.unique())
    predictions_by_target = {}
    thresholds = {r["target"]: float(r["threshold_p90"]) for r in pd.read_csv(RESULTS / "entrenamiento_candidatos_2022.csv").drop_duplicates("target").to_dict("records")}
    policies = {r["target"]: r["selected_policy"] for r in json.loads((RESULTS / "seleccion_hibrido_2022.json").read_text(encoding="utf-8"))}
    for target, target_col in TARGETS.items():
        panel = load_panel(2023, codes, stations)
        complement = "PM10_ug_m3" if target == "PM2.5" else "PM25_ug_m3"
        candidate_preds = {}
        for method in METHODS:
            if method == "idw_pm_direct_p2_k5":
                values, supported_site = spatial_predictions(panel, stations, target_col, codes)
                available = supported_site & np.isfinite(values)
                test = panel.loc[available]
                frame = pd.DataFrame({"station_code": test.station_code.to_numpy(), "fecha": test.fecha.to_numpy(),
                                      "hora_original": test.hora_original.to_numpy(int), "observed": test[target_col].to_numpy(float),
                                      "prediction": values[available]})
            else:
                artifact_name = f"{target.replace('.', '')}_{method}_train2022jan_oct19.joblib"
                artifact = joblib.load(MODELS / artifact_name)
                model, input_cols = artifact["model"], artifact["features"]
                available = panel[input_cols].notna().all(axis=1)
                test = panel.loc[available]
                prediction = model.predict(test[input_cols].to_numpy(float)) if len(test) else np.array([])
                frame = pd.DataFrame({"station_code": test.station_code.to_numpy(), "fecha": test.fecha.to_numpy(),
                                      "hora_original": test.hora_original.to_numpy(int), "observed": test[target_col].to_numpy(float),
                                      "prediction": prediction})
            candidate_preds[method] = frame
            output = frame.copy()
            output["target"] = target
            output["method"] = method
            output["target_missing"] = output.observed.isna()
            all_preds.append(output)
            scored = frame.loc[frame.observed.notna()]
            denominator = int(panel[target_col].notna().sum())
            external_metrics.append({"target": target, "method": method, "scope": "RAMA2023_suplementario_una_vez",
                                     "target_observed_denominator": denominator, "support_n": len(scored),
                                     "stations": int(scored.station_code.nunique()),
                                     "coverage_pct": (100 * len(scored) / denominator) if denominator else None,
                                     **metrics(scored.observed.to_numpy(float), scored.prediction.to_numpy(float), thresholds[target])})
        selected = policies[target]
        order = {
            "peer_IDW_weather_gas4": ["gas4_other_particle", "idw_pm_direct_p2_k5", "gas4_weather", "gas4"],
            "IDW_peer_weather_gas4": ["idw_pm_direct_p2_k5", "gas4_other_particle", "gas4_weather", "gas4"],
            "weather_peer_IDW_gas4": ["gas4_weather", "gas4_other_particle", "idw_pm_direct_p2_k5", "gas4"],
        }[selected]
        hybrid = compose_hybrid(candidate_preds, order).reset_index()
        hybrid["target"] = target
        hybrid["method"] = f"hybrid_{selected}"
        hybrid["target_missing"] = hybrid.observed.isna()
        all_preds.append(hybrid)
        scored = hybrid.loc[hybrid.observed.notna()]
        denominator = int(panel[target_col].notna().sum())
        external_metrics.append({"target": target, "method": f"hybrid_{selected}", "scope": "RAMA2023_suplementario_una_vez",
                                 "target_observed_denominator": denominator, "support_n": len(scored),
                                 "stations": int(scored.station_code.nunique()),
                                 "coverage_pct": (100 * len(scored) / denominator) if denominator else None,
                                 **metrics(scored.observed.to_numpy(float), scored.prediction.to_numpy(float), thresholds[target])})
        predictions_by_target[target] = hybrid
    if not OLD_PREDS.is_file():
        raise FileNotFoundError(OLD_PREDS)
    old = pd.read_csv(OLD_PREDS)
    old = old.loc[old.candidate_id.eq(OLD_MODEL_ID)].copy()
    old["fecha"] = pd.to_datetime(old.fecha).dt.strftime("%Y-%m-%d")
    for target in TARGETS:
        new = predictions_by_target[target].copy()
        new["fecha"] = pd.to_datetime(new.fecha).dt.strftime("%Y-%m-%d")
        subset_old = old.loc[old.target.eq(target), [*KEYS, "observed", "estimated"]]
        paired = subset_old.merge(new[[*KEYS, "prediction", "chosen_method"]], on=KEYS, how="inner", validate="one_to_one")
        if not paired.empty:
            old_actual = paired["observed_x"].to_numpy(float) if "observed_x" in paired else paired.observed.to_numpy(float)
            new_actual = paired["observed_y"].to_numpy(float) if "observed_y" in paired else old_actual
            if not np.allclose(old_actual, new_actual, rtol=0, atol=1e-12):
                raise ValueError("Old and new observed values disagree")
            # The older row is authoritative for the stored original prediction; the current panel is checked by key.
            actual = old_actual
            old_est = paired.estimated.to_numpy(float)
            new_est = paired.prediction.to_numpy(float)
            threshold = thresholds[target]
            for model, vals in (("v4_frozen_C", old_est), ("hybrid_2022_selected", new_est)):
                external_metrics.append({"target": target, "method": model, "scope": "paired_with_frozen_C_same_keys",
                                         "target_observed_denominator": len(subset_old), "support_n": len(paired),
                                         "stations": int(paired.station_code.nunique()),
                                         "coverage_pct": 100 * len(paired) / len(subset_old) if len(subset_old) else None,
                                         **metrics(actual, vals, threshold)})
            paired["target"] = target
            paired_rows.append(paired)
    RESULTS2 = OUT / "resultados"
    pred_path = RESULTS2 / "predicciones_candidatas_hibridas_2023.csv.gz"
    if pred_path.exists():
        raise SystemExit(f"Refusing to overwrite {pred_path}")
    pd.concat(all_preds, ignore_index=True).to_csv(pred_path, index=False, compression="gzip")
    metric_path = RESULTS2 / "metricas_candidatas_2023_una_vez.csv"
    if metric_path.exists():
        raise SystemExit(f"Refusing to overwrite {metric_path}")
    pd.DataFrame(external_metrics).to_csv(metric_path, index=False, encoding="utf-8-sig")
    paired_path = RESULTS2 / "comparacion_2023_pareada_modelo_congelado.csv.gz"
    if paired_path.exists():
        raise SystemExit(f"Refusing to overwrite {paired_path}")
    pd.concat(paired_rows, ignore_index=True).to_csv(paired_path, index=False, compression="gzip")
    print(json.dumps({"predictions": str(pred_path), "metrics": str(metric_path), "paired": str(paired_path),
                      "predicted_rows": sum(len(frame) for frame in all_preds),
                      "paired_rows": sum(len(frame) for frame in paired_rows),
                      "selection_2023_used": False}, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
