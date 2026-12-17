from __future__ import annotations

import hashlib
import json
import math
import sys
import zipfile
from pathlib import Path

import joblib
import numpy as np
import pandas as pd
import xlrd
from sklearn.linear_model import LinearRegression
from sklearn.metrics import mean_absolute_error, mean_squared_error, r2_score
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler

ROOT = Path(__file__).resolve().parents[2]
PHASE = Path(__file__).resolve().parents[1]
OUT = Path(__file__).resolve().parent
sys.path.insert(0, str(PHASE))
from audit_rama_ampliada import (  # noqa: E402
    HOLDOUT, SPATIAL_K, SPATIAL_MIN_DONORS, SPATIAL_MAX_KTH_KM,
    haversine_km, inside_hull, interpolate_matrix,
)
RESULTS = OUT / "resultados"
MODELS = OUT / "modelos"
EXP = ROOT / "desarrollo_modelo_particulas_2022_2023_2026-12-10"
STATIONS_PATH = EXP / "datos" / "estaciones_rama_incluidas.csv"
RAMAPANEL = PHASE / "resultados"
RAMA_SOURCE = ROOT / "evaluacion_espaciotemporal_viabilidad_2026-12-16_v1" / "originales"
RAMAZIPS = {y: RAMA_SOURCE / f"{str(y)[-2:]}RAMA.zip" for y in (2022, 2023)}
REDZIPS = {y: PHASE / "originales_REDMet" / f"{str(y)[-2:]}REDMET.zip" for y in (2022, 2023)}
TARGETS = {"PM2.5": "PM25_ug_m3", "PM10": "PM10_ug_m3"}
GAS4 = ["O3_ppm", "CO_ppm", "NO2_ppm", "SO2_ppm"]
GAS_NO = ["O3_ppm", "CO_ppm", "NO_ppm", "SO2_ppm"]
GAS_NOX = ["O3_ppm", "CO_ppm", "NOX_ppm", "SO2_ppm"]
METEO = ["TMP_C", "RH_pct", "WSP_m_s", "WDR_sin", "WDR_cos"]
CONTEXT = ["hour_sin", "hour_cos", "month_sin", "month_cos", "lat", "lon"]
TRAIN_START, TRAIN_END = "2022-01-01", "2022-08-07"
VAL_START, VAL_END = "2022-08-08", "2022-10-19"
FIT_END, Q4_EXCLUSION_START = VAL_END, "2022-10-20"
DATE_KEY = "fecha"
KEYS = ["station_code", "fecha", "hora_original"]


def digest(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(1 << 20), b""):
            h.update(block)
    return h.hexdigest()


def read_redmet(year: int, path: Path, station_codes: list[str]) -> tuple[pd.DataFrame, list[dict]]:
    if not path.is_file():
        raise FileNotFoundError(path)
    with zipfile.ZipFile(path) as source_zip:
        if source_zip.testzip() is not None:
            raise ValueError(f"REDMET CRC failed: {path}")
    required = {"TMP": "TMP_C", "RH": "RH_pct", "WDR": "WDR_deg", "WSP": "WSP_m_s"}
    matrices = {}
    audit = []
    with zipfile.ZipFile(path) as archive:
        members = [n for n in archive.namelist() if n.lower().endswith(".xls")]
        found = {Path(n).stem[-3:] if Path(n).stem.endswith(("TMP", "WDR", "WSP")) else Path(n).stem[-2:] for n in members}
        if found != set(required):
            raise ValueError(f"REDMET {year} expected four meteorology sheets; found {sorted(found)}")
        for member in members:
            stem = Path(member).stem
            parameter = next((v for v in ("TMP", "WDR", "WSP", "RH") if stem.endswith(v)), None)
            if parameter not in required:
                raise ValueError(f"Unexpected REDMET member: {member}")
            book = xlrd.open_workbook(file_contents=archive.read(member), on_demand=True)
            if book.nsheets != 1:
                raise ValueError(f"{member} expected one sheet")
            sheet = book.sheet_by_index(0)
            if [str(sheet.cell_value(0, c)).strip() for c in range(2)] != ["FECHA", "HORA"]:
                raise ValueError(f"Unexpected key header in {member}")
            source_codes = [str(sheet.cell_value(0, c)).strip() for c in range(2, sheet.ncols)]
            if len(set(source_codes)) != len(source_codes):
                raise ValueError(f"Duplicate station columns in {member}")
            dates = [xlrd.xldate_as_datetime(sheet.cell_value(r, 0), book.datemode).date().isoformat()
                     for r in range(1, sheet.nrows)]
            hours = [int(sheet.cell_value(r, 1)) for r in range(1, sheet.nrows)]
            if len(dates) != 8760 or sorted(set(hours)) != list(range(1, 25)):
                raise ValueError(f"Unexpected annual row/hour grid in {member}")
            index = pd.MultiIndex.from_arrays([dates, hours], names=["fecha", "hora_original"])
            if index.has_duplicates or dates[0] != f"{year}-01-01" or dates[-1] != f"{year}-12-31":
                raise ValueError(f"Invalid date/hour keys in {member}")
            values = np.full((8760, len(source_codes)), np.nan, dtype=float)
            for r in range(1, sheet.nrows):
                for c in range(2, sheet.ncols):
                    cell = sheet.cell(r, c)
                    if cell.ctype in (xlrd.XL_CELL_NUMBER, xlrd.XL_CELL_DATE):
                        value = float(cell.value)
                        if value != -99:
                            values[r - 1, c - 2] = value
            matrix = pd.DataFrame(values, index=index, columns=source_codes)
            matrix.columns.name = "station_code"
            matrices[parameter] = matrix.reindex(columns=station_codes)
            numeric = values[np.isfinite(values)]
            audit.append({"year": year, "member": member, "parameter": parameter,
                          "rows": int(len(index)), "source_stations": len(source_codes),
                          "shared_RAMA_station_codes": int(len(set(source_codes) & set(station_codes))),
                          "valid_cells": int(np.isfinite(values).sum()),
                          "missing_cells": int(values.size - np.isfinite(values).sum()),
                          "negative_values_other_than_minus99": int((numeric < 0).sum()),
                          "minimum": float(numeric.min()) if len(numeric) else None,
                          "maximum": float(numeric.max()) if len(numeric) else None,
                          "unit": {"TMP": "degC", "RH": "%", "WDR": "degrees azimuth", "WSP": "m/s"}[parameter]})
    frames = []
    for parameter, matrix in matrices.items():
        frame = matrix.stack(future_stack=True).rename(required[parameter]).reset_index()
        frames.append(frame)
    met = frames[0]
    for frame in frames[1:]:
        met = met.merge(frame, on=KEYS, how="outer", validate="one_to_one")
    met["WDR_sin"] = np.sin(np.deg2rad(met["WDR_deg"]))
    met["WDR_cos"] = np.cos(np.deg2rad(met["WDR_deg"]))
    met.loc[met["WDR_deg"].isna(), ["WDR_sin", "WDR_cos"]] = np.nan
    return met, audit


def load_panel(year: int, station_codes: list[str], stations: pd.DataFrame) -> pd.DataFrame:
    path = RAMAPANEL / f"rama_{year}_32_estaciones_9_variables.csv.gz"
    panel = pd.read_csv(path, parse_dates=["fecha"])
    panel["fecha"] = panel.fecha.dt.strftime("%Y-%m-%d")
    panel["station_code"] = panel.station_code.astype(str)
    if panel.duplicated(KEYS).any() or len(panel) != 32 * 8760:
        raise ValueError(f"Invalid RAMA panel keys: {path}")
    met, _ = read_redmet(year, REDZIPS[year], station_codes)
    panel = panel.merge(met, on=KEYS, how="left", validate="one_to_one")
    geo = stations.set_index("station_code")
    panel["lat"] = panel.station_code.map(geo.lat).astype(float)
    panel["lon"] = panel.station_code.map(geo.lon).astype(float)
    dates = pd.to_datetime(panel.fecha)
    hours = panel.hora_original.astype(float)
    months = dates.dt.month.astype(float)
    panel["hour_sin"] = np.sin(2 * np.pi * (hours - 1) / 24)
    panel["hour_cos"] = np.cos(2 * np.pi * (hours - 1) / 24)
    panel["month_sin"] = np.sin(2 * np.pi * (months - 1) / 12)
    panel["month_cos"] = np.cos(2 * np.pi * (months - 1) / 12)
    return panel


def metrics(y: np.ndarray, pred: np.ndarray, threshold: float) -> dict:
    valid = np.isfinite(y) & np.isfinite(pred)
    y, pred = np.asarray(y, float)[valid], np.asarray(pred, float)[valid]
    high = y >= threshold
    return {
        "n": len(y),
        "mae": float(mean_absolute_error(y, pred)) if len(y) else None,
        "rmse": float(mean_squared_error(y, pred) ** .5) if len(y) else None,
        "r2": float(r2_score(y, pred)) if len(y) > 1 else None,
        "bias_est_minus_obs": float(np.mean(pred - y)) if len(y) else None,
        "n_high_train_p90": int(high.sum()),
        "mae_high": float(mean_absolute_error(y[high], pred[high])) if high.any() else None,
        "bias_high": float(np.mean(pred[high] - y[high])) if high.any() else None,
    }


def spatial_predictions(panel: pd.DataFrame, stations: pd.DataFrame, target_col: str, codes: list[str]) -> tuple[np.ndarray, np.ndarray]:
    times = pd.MultiIndex.from_product([pd.date_range(panel.fecha.min(), panel.fecha.max(), freq="D").strftime("%Y-%m-%d"), range(1, 25)],
                                       names=["fecha", "hora_original"])
    matrix = panel.pivot(index=KEYS[1:], columns="station_code", values=target_col).reindex(index=times, columns=codes).to_numpy(float)
    geo = stations.set_index("station_code").reindex(codes)
    xy = geo[["lon", "lat"]].to_numpy(float)
    avg_lat = float(np.mean(xy[:, 1]))
    projected = np.c_[xy[:, 0] * math.cos(math.radians(avg_lat)), xy[:, 1]]
    dev = [i for i, code in enumerate(codes) if code not in HOLDOUT]
    pred = np.full_like(matrix, np.nan)
    support = np.zeros(len(codes), dtype=bool)
    for j in range(len(codes)):
        donors = [i for i in dev if i != j]
        distance = np.sort(haversine_km(xy[j], xy[donors]))
        kth = float(distance[min(SPATIAL_K, len(distance)) - 1])
        support[j] = inside_hull(projected[donors], projected[j]) and kth <= SPATIAL_MAX_KTH_KM
        if support[j]:
            pred[:, j] = interpolate_matrix(matrix, j, donors, xy, SPATIAL_MAX_KTH_KM, SPATIAL_K, SPATIAL_MIN_DONORS)
    lookup = {key: i for i, key in enumerate(times.tolist())}
    tindex = np.fromiter((lookup[(date, int(hour))] for date, hour in zip(panel.fecha, panel.hora_original)), dtype=int, count=len(panel))
    sindex = panel.station_code.map({code: i for i, code in enumerate(codes)}).to_numpy(int)
    return pred[tindex, sindex], panel.station_code.map({code: bool(support[i]) for i, code in enumerate(codes)}).to_numpy(bool)


def model_predictions(panel: pd.DataFrame, target_col: str, target_name: str, codes: list[str], splits: dict,
                      save_final: bool = True) -> tuple[dict, list[dict], list[dict]]:
    dev_mask = ~panel.station_code.isin(HOLDOUT)
    train = panel.fecha.between(TRAIN_START, TRAIN_END) & dev_mask
    fit_until_val = panel.fecha.between(TRAIN_START, FIT_END) & dev_mask
    complement = "PM10_ug_m3" if target_name == "PM2.5" else "PM25_ug_m3"
    features = {
        "gas4": GAS4,
        "gas4_NO": GAS_NO,
        "gas4_NOX": GAS_NOX,
        "gas4_weather": GAS4 + METEO,
        "gas4_other_particle": GAS4 + [complement],
    }
    result, training_rows = {}, []
    threshold_mask = train & panel[target_col].notna()
    threshold = float(panel.loc[threshold_mask, target_col].quantile(.90))
    for name, inputs in features.items():
        fit_mask = train & panel[target_col].notna() & panel[inputs].notna().all(axis=1)
        train_frame = panel.loc[fit_mask]
        if len(train_frame) < 500 or train_frame.station_code.nunique() < 3:
            continue
        model = make_pipeline(StandardScaler(), LinearRegression())
        model.fit(train_frame[inputs + CONTEXT].to_numpy(float), train_frame[target_col].to_numpy(float))
        training_rows.append({"target": target_name, "model": name, "train_rows": len(train_frame),
                              "train_sites": int(train_frame.station_code.nunique()), "threshold_p90": threshold,
                              "features": "|".join(inputs + CONTEXT)})
        for split_name, split_mask in splits.items():
            support_mask = split_mask & panel[target_col].notna() & panel[inputs].notna().all(axis=1)
            test = panel.loc[support_mask]
            yhat = model.predict(test[inputs + CONTEXT].to_numpy(float)) if len(test) else np.array([])
            pred = pd.DataFrame({"station_code": test.station_code.to_numpy(), "fecha": test.fecha.to_numpy(),
                                 "hora_original": test.hora_original.to_numpy(int), "observed": test[target_col].to_numpy(float),
                                 "prediction": yhat})
            result[(split_name, name)] = pred
        if save_final:
            final_mask = fit_until_val & panel[target_col].notna() & panel[inputs].notna().all(axis=1)
            final_train = panel.loc[final_mask]
            final_model = make_pipeline(StandardScaler(), LinearRegression())
            final_model.fit(final_train[inputs + CONTEXT].to_numpy(float), final_train[target_col].to_numpy(float))
            model_path = MODELS / f"{target_name.replace('.', '')}_{name}_train2022jan_oct19.joblib"
            joblib.dump({"model": final_model, "features": inputs + CONTEXT, "target": target_name,
                         "training_start": TRAIN_START, "training_end": FIT_END,
                         "training_rows": len(final_train), "training_stations": int(final_train.station_code.nunique()),
                         "validation_selected_on": "2022 temporal validation only; keep external 2023 out of selection"}, model_path)
    return result, training_rows, [{"target": target_name, "threshold_p90": threshold}]


def keyed(frame: pd.DataFrame) -> pd.DataFrame:
    if frame.empty:
        return pd.DataFrame(columns=[*KEYS, "observed", "prediction"])
    return frame.set_index(KEYS).sort_index()


def score_frame(frame: pd.DataFrame, target: str, model: str, scope: str, group: str, threshold: float,
                denominator: int, support_info: dict) -> dict:
    m = metrics(frame.observed.to_numpy(float), frame.prediction.to_numpy(float), threshold)
    return {"target": target, "scope": scope, "comparison": group, "method": model,
            "target_observed_denominator": denominator,
            "support_n": len(frame), "coverage_pct": (100 * len(frame) / denominator) if denominator else None,
            **support_info, **m}


def compose_hybrid(preds: dict[str, pd.DataFrame], order: list[str]) -> pd.DataFrame:
    available = {name: keyed(frame) for name, frame in preds.items()}
    index = sorted(set().union(*(set(frame.index) for frame in available.values())))
    if not index:
        return pd.DataFrame(columns=["observed", "prediction", "chosen_method"])
    union = pd.MultiIndex.from_tuples(index, names=KEYS)
    out = pd.DataFrame(index=union)
    out["observed"] = np.nan
    for frame in available.values():
        if len(frame):
            out.loc[frame.index, "observed"] = frame.observed
    out["prediction"] = np.nan
    out["chosen_method"] = ""
    for method in order:
        frame = available[method]
        if not len(frame):
            continue
        add = out.prediction.isna() & out.index.isin(frame.index)
        chosen = out.index[add]
        if len(chosen):
            out.loc[chosen, "prediction"] = frame.loc[chosen, "prediction"].to_numpy(float)
            out.loc[chosen, "chosen_method"] = method
    return out.loc[out.prediction.notna()].copy()


def main() -> None:
    if RESULTS.exists() or MODELS.exists():
        raise SystemExit("Refusing to overwrite existing experiment output")
    inputs = [STATIONS_PATH, *RAMAZIPS.values(), *REDZIPS.values(),
              *(RAMAPANEL / f"rama_{year}_32_estaciones_9_variables.csv.gz" for year in (2022, 2023))]
    missing_inputs = [str(path) for path in inputs if not path.is_file()]
    if missing_inputs:
        raise FileNotFoundError("Missing experiment inputs: " + ", ".join(missing_inputs))
    RESULTS.mkdir(parents=True)
    MODELS.mkdir(parents=True)
    stations = pd.read_csv(STATIONS_PATH, encoding="utf-8-sig")
    stations = stations.loc[stations.source_system.eq("RAMA")].copy()
    stations.station_code = stations.station_code.astype(str)
    codes = sorted(stations.station_code.unique())
    if len(codes) != 32:
        raise ValueError("Expected the curated 32-site RAMA roster")
    panels, source_audit, weather_audit = {}, [], []
    for year in (2022, 2023):
        for source in (RAMAZIPS[year], REDZIPS[year]):
            with zipfile.ZipFile(source) as archive:
                if archive.testzip() is not None:
                    raise ValueError(f"Source archive CRC failed: {source}")
            source_audit.append({"year": year, "source": "RAMA" if "RAMA" in source.name else "REDMET",
                                 "path": source.relative_to(ROOT).as_posix(), "bytes": source.stat().st_size,
                                 "sha256": digest(source), "crc": "passed"})
        met, audit = read_redmet(year, REDZIPS[year], codes)
        weather_audit.extend(audit)
        panel = load_panel(year, codes, stations)
        panels[year] = panel
        panel.to_csv(RESULTS / f"panel_RAMA_REDMet_{year}_32_estaciones.csv.gz", index=False, compression="gzip")
    dev = ~panels[2022].station_code.isin(HOLDOUT)
    train_time = panels[2022].fecha.between(TRAIN_START, TRAIN_END)
    val_time = panels[2022].fecha.between(VAL_START, VAL_END)
    held = panels[2022].station_code.isin(HOLDOUT)
    splits = {
        "temporal_seen_station": dev & val_time,
        "spatial_same_period": held & train_time,
        "spatiotemporal_holdout": held & val_time,
    }
    metric_rows, coverage_rows, station_rows, prediction_rows, training_rows, thresholds = [], [], [], [], [], []
    methods_by_target_scope = {}
    hybrid_orders = {
        "peer_IDW_weather_gas4": ["gas4_other_particle", "idw_pm_direct_p2_k5", "gas4_weather", "gas4"],
        "IDW_peer_weather_gas4": ["idw_pm_direct_p2_k5", "gas4_other_particle", "gas4_weather", "gas4"],
        "weather_peer_IDW_gas4": ["gas4_weather", "gas4_other_particle", "idw_pm_direct_p2_k5", "gas4"],
    }
    groups = {
        "gas_alternatives_common": ["gas4", "gas4_NO", "gas4_NOX"],
        "meteorology_common": ["gas4", "gas4_weather"],
        "complementary_particle_common": ["gas4", "gas4_other_particle"],
        "all_methods_common": ["gas4", "gas4_NO", "gas4_NOX", "gas4_weather", "gas4_other_particle", "idw_pm_direct_p2_k5"],
    }
    for target, target_col in TARGETS.items():
        preds, train_info, threshold_info = model_predictions(panels[2022], target_col, target, codes, splits)
        training_rows.extend(train_info)
        thresholds.extend(threshold_info)
        panel = panels[2022]
        idw, idw_site_support = spatial_predictions(panel, stations, target_col, codes)
        for scope_name, scope_mask in splits.items():
            scored_den = int((scope_mask & panel[target_col].notna()).sum())
            scope_preds = {}
            for (_, method), frame in preds.items():
                if _ != scope_name:
                    continue
                scope_preds[method] = keyed(frame)
                row = score_frame(frame, target, method, scope_name, "individual_support",
                                  threshold_info[0]["threshold_p90"], scored_den,
                                  {"stations": int(frame.station_code.nunique()), "high_threshold": threshold_info[0]["threshold_p90"]})
                metric_rows.append(row)
                coverage_rows.append({k: row[k] for k in ("target", "scope", "method", "target_observed_denominator", "support_n", "coverage_pct", "stations")})
                if len(frame):
                    for station, group in frame.groupby("station_code"):
                        sm = metrics(group.observed.to_numpy(float), group.prediction.to_numpy(float), threshold_info[0]["threshold_p90"])
                        station_rows.append({"target": target, "scope": scope_name, "method": method,
                                             "station_code": station, "support_n": len(group), **sm})
                    temp = frame.copy(); temp["target"] = target; temp["scope"] = scope_name; temp["method"] = method
                    prediction_rows.append(temp)
            # Spatial IDW output uses a frozen hull/radius rule and only development stations as donors.
            test = panel.loc[scope_mask & panel[target_col].notna(), [*KEYS, target_col]].copy()
            pos = panel.index.get_indexer(test.index)
            available = idw_site_support[pos] & np.isfinite(idw[pos])
            idw_frame = test.loc[available].rename(columns={target_col: "observed"}).copy()
            idw_frame["prediction"] = idw[pos][available]
            scope_preds["idw_pm_direct_p2_k5"] = keyed(idw_frame)
            row = score_frame(idw_frame, target, "idw_pm_direct_p2_k5", scope_name, "individual_support",
                              threshold_info[0]["threshold_p90"], scored_den,
                              {"stations": int(idw_frame.station_code.nunique()), "high_threshold": threshold_info[0]["threshold_p90"]})
            metric_rows.append(row)
            coverage_rows.append({k: row[k] for k in ("target", "scope", "method", "target_observed_denominator", "support_n", "coverage_pct", "stations")})
            if len(idw_frame):
                for station, group in idw_frame.groupby("station_code"):
                    sm = metrics(group.observed.to_numpy(float), group.prediction.to_numpy(float), threshold_info[0]["threshold_p90"])
                    station_rows.append({"target": target, "scope": scope_name, "method": "idw_pm_direct_p2_k5",
                                         "station_code": station, "support_n": len(group), **sm})
                temp = idw_frame.copy(); temp["target"] = target; temp["scope"] = scope_name; temp["method"] = "idw_pm_direct_p2_k5"
                prediction_rows.append(temp)
            methods_by_target_scope[(target, scope_name)] = scope_preds
            # Each comparison group is a strict common-key evaluation.
            for group_name, names in groups.items():
                present = [name for name in names if name in scope_preds]
                if len(present) != len(names):
                    continue
                common = set.intersection(*(set(scope_preds[name].index) for name in names))
                if not common:
                    continue
                common_idx = pd.MultiIndex.from_tuples(sorted(common), names=KEYS)
                for name in names:
                    frame = scope_preds[name].loc[common_idx].reset_index()
                    info = {"stations": int(frame.station_code.nunique()), "high_threshold": threshold_info[0]["threshold_p90"]}
                    metric_rows.append(score_frame(frame, target, name, scope_name, group_name,
                                                   threshold_info[0]["threshold_p90"], scored_den, info))
            # Evaluate fixed availability precedence orders. Select order only on the temporal validation split.
            for order_name, order in hybrid_orders.items():
                candidate_names = [name for name in order if name in scope_preds]
                available = {name: scope_preds[name].reset_index() for name in candidate_names}
                hybrid = compose_hybrid(available, order)
                frame = hybrid.reset_index().rename(columns={"prediction": "prediction"})
                frame = frame.loc[frame.prediction.notna()]
                row = score_frame(frame, target, f"hybrid_{order_name}", scope_name, "availability_hybrid",
                                  threshold_info[0]["threshold_p90"], scored_den,
                                  {"stations": int(frame.station_code.nunique()), "high_threshold": threshold_info[0]["threshold_p90"]})
                metric_rows.append(row)
                if len(frame):
                    used = frame.chosen_method.value_counts().to_dict()
                    coverage_rows.append({"target": target, "scope": scope_name, "method": f"hybrid_{order_name}",
                                          "target_observed_denominator": scored_den, "support_n": len(frame),
                                          "coverage_pct": 100 * len(frame) / scored_den if scored_den else None,
                                          "stations": int(frame.station_code.nunique()),
                                          "source_methods": json.dumps(used, ensure_ascii=False, sort_keys=True)})
                    for station, part in frame.groupby("station_code"):
                        sm = metrics(part.observed.to_numpy(float), part.prediction.to_numpy(float), threshold_info[0]["threshold_p90"])
                        station_rows.append({"target": target, "scope": scope_name, "method": f"hybrid_{order_name}",
                                             "station_code": station, "support_n": len(part), **sm})
                    frame["target"] = target; frame["scope"] = scope_name; frame["method"] = f"hybrid_{order_name}"
                    prediction_rows.append(frame)

    metric_frame = pd.DataFrame(metric_rows)
    metric_frame.to_csv(RESULTS / "metricas_candidatos_2022.csv", index=False, encoding="utf-8-sig")
    pd.DataFrame(coverage_rows).to_csv(RESULTS / "cobertura_candidatos_2022.csv", index=False, encoding="utf-8-sig")
    pd.DataFrame(station_rows).to_csv(RESULTS / "metricas_por_estacion_2022.csv", index=False, encoding="utf-8-sig")
    if prediction_rows:
        pd.concat(prediction_rows, ignore_index=True).to_csv(RESULTS / "predicciones_validacion_2022.csv.gz", index=False, compression="gzip")
    pd.DataFrame(training_rows).to_csv(RESULTS / "entrenamiento_candidatos_2022.csv", index=False, encoding="utf-8-sig")
    # Freeze the availability policy selected solely from temporal 2022 validation, then inspect station-held-out results.
    selected = []
    for target in TARGETS:
        rows = metric_frame[(metric_frame.target == target) & (metric_frame.scope == "temporal_seen_station") &
                            (metric_frame.comparison == "availability_hybrid")]
        if rows.empty:
            raise ValueError(f"No temporal hybrid metrics for {target}")
        chosen = rows.sort_values(["mae", "rmse", "method"], na_position="last").iloc[0]
        selected.append({"target": target, "selection_scope": "temporal_seen_station 2022 only",
                         "selected_policy": str(chosen.method).removeprefix("hybrid_"),
                         "validation_mae": float(chosen.mae), "validation_rmse": float(chosen.rmse),
                         "validation_n": int(chosen.n), "external_2023_used_for_selection": False})
    # Coverage only in 2023; score candidates on the frozen external year without selecting or changing them.
    ext_rows = []
    coverage23_rows = []
    for target, target_col in TARGETS.items():
        panel = panels[2023]
        complement = "PM10_ug_m3" if target == "PM2.5" else "PM25_ug_m3"
        missing = panel[target_col].isna()
        peer = panel[complement].notna()
        gas4 = panel[GAS4].notna().all(axis=1)
        met = panel[METEO].notna().all(axis=1)
        train_base = panels[2022].fecha.between(TRAIN_START, TRAIN_END) & ~panels[2022].station_code.isin(HOLDOUT)
        t90 = float(panels[2022].loc[train_base & panels[2022][target_col].notna(), target_col].quantile(.90))
        # Fit deployment candidates on all development records through 19 Oct 2022, excluding held-out stations.
        final_models = {}
        dev = ~panels[2022].station_code.isin(HOLDOUT)
        fit = panels[2022].fecha.between(TRAIN_START, FIT_END) & dev & panels[2022][target_col].notna()
        spec = {"gas4": GAS4, "gas4_NO": GAS_NO, "gas4_NOX": GAS_NOX,
                "gas4_weather": GAS4 + METEO,
                "gas4_other_particle": GAS4 + [complement]}
        for name, inputs in spec.items():
            use = fit & panels[2022][inputs].notna().all(axis=1)
            mod = make_pipeline(StandardScaler(), LinearRegression())
            mod.fit(panels[2022].loc[use, inputs + CONTEXT].to_numpy(float), panels[2022].loc[use, target_col].to_numpy(float))
            final_models[name] = (mod, inputs)
        ext_predictions = {}
        for name, (mod, inputs) in final_models.items():
            available = panel[target_col].notna() & panel[inputs].notna().all(axis=1)
            test = panel.loc[available]
            pred = mod.predict(test[inputs + CONTEXT].to_numpy(float)) if len(test) else np.array([])
            frame = pd.DataFrame({"station_code": test.station_code.to_numpy(), "fecha": test.fecha.to_numpy(),
                                  "hora_original": test.hora_original.to_numpy(int), "observed": test[target_col].to_numpy(float),
                                  "prediction": pred})
            ext_predictions[name] = frame
        idw, idw_support = spatial_predictions(panel, stations, target_col, codes)
        test = panel.loc[panel[target_col].notna(), [*KEYS, target_col]].copy()
        pos = panel.index.get_indexer(test.index)
        ok = idw_support[pos] & np.isfinite(idw[pos])
        idw_frame = test.loc[ok].rename(columns={target_col: "observed"}).copy()
        idw_frame["prediction"] = idw[pos][ok]
        ext_predictions["idw_pm_direct_p2_k5"] = idw_frame
        for name, frame in ext_predictions.items():
            ext_rows.append({"target": target, "method": name, "scope": "RAMA2023_external_once",
                             "stations": int(frame.station_code.nunique()), "target_observed_denominator": int(panel[target_col].notna().sum()),
                             "support_n": len(frame), "coverage_pct": 100 * len(frame) / int(panel[target_col].notna().sum()),
                             **metrics(frame.observed.to_numpy(float), frame.prediction.to_numpy(float), t90)})
        policy = next(row["selected_policy"] for row in selected if row["target"] == target)
        policy_order = hybrid_orders[policy]
        ext_hybrid = compose_hybrid(ext_predictions, policy_order).reset_index()
        ext_rows.append({"target": target, "method": f"hybrid_{policy}", "scope": "RAMA2023_external_once",
                         "stations": int(ext_hybrid.station_code.nunique()), "target_observed_denominator": int(panel[target_col].notna().sum()),
                         "support_n": len(ext_hybrid), "coverage_pct": 100 * len(ext_hybrid) / int(panel[target_col].notna().sum()),
                         **metrics(ext_hybrid.observed.to_numpy(float), ext_hybrid.prediction.to_numpy(float), t90)})
        idw_values, idw_site_support = spatial_predictions(panel, stations, target_col, codes)
        spatial_fill = idw_site_support & np.isfinite(idw_values)
        gas_no = ["O3_ppm", "CO_ppm", "NO_ppm", "SO2_ppm"]
        gas_nox = ["O3_ppm", "CO_ppm", "NOX_ppm", "SO2_ppm"]
        gas4_no2_missing = panel["NO2_ppm"].isna()
        valid_gas_no = panel[gas_no].notna().all(axis=1)
        valid_gas_nox = panel[gas_nox].notna().all(axis=1)
        weather_support = panel[GAS4 + METEO].notna().all(axis=1)
        cross_support = panel[GAS4 + [complement]].notna().all(axis=1)
        idw_support = pd.Series(spatial_fill, index=panel.index)
        new_no_keys = missing & gas4_no2_missing & valid_gas_no
        new_nox_keys = missing & gas4_no2_missing & valid_gas_nox
        missing_diagnostics = [
            ("target_missing", missing),
            ("missing_with_complementary_PM", missing & peer),
            ("missing_with_complementary_PM_and_four_gases", missing & peer & gas4),
            ("missing_without_four_gases", missing & ~gas4),
            ("missing_with_four_gases", missing & gas4),
            ("missing_with_NO_substitution_where_NO2_missing", new_no_keys),
            ("missing_with_NOX_substitution_where_NO2_missing", new_nox_keys),
            ("missing_with_meteorology_and_four_gases", missing & weather_support),
            ("missing_with_supported_same_hour_PM_IDW", missing & idw_support),
            ("missing_supported_by_hybrid_union", missing & (cross_support | weather_support | idw_support | gas4)),
            ("missing_with_meteorology", missing & met),
            ("observed_both_PM", panel[target_col].notna() & panel[complement].notna()),
        ]
        for name, mask in missing_diagnostics:
            coverage23_rows.append({"target": target, "condition": name, "rows": int(mask.sum()),
                                    "stations": int(panel.loc[mask, "station_code"].nunique()),
                                    "denominator": len(panel), "pct_of_all_station_hours": 100 * int(mask.sum()) / len(panel)})
    pd.DataFrame(ext_rows).to_csv(RESULTS / "metricas_externas_2023_suplementarias.csv", index=False, encoding="utf-8-sig")
    pd.DataFrame(coverage23_rows).to_csv(RESULTS / "cobertura_y_huecos_2023.csv", index=False, encoding="utf-8-sig")
    (RESULTS / "seleccion_hibrido_2022.json").write_text(json.dumps(selected, ensure_ascii=False, indent=2), encoding="utf-8")
    pd.DataFrame(source_audit + weather_audit).to_csv(RESULTS / "auditoria_fuentes_RAMA_REDmet.csv", index=False, encoding="utf-8-sig")
    artifact_hashes = []
    for path in sorted(MODELS.glob("*.joblib")):
        artifact_hashes.append({"path": path.relative_to(ROOT).as_posix(), "bytes": path.stat().st_size, "sha256": digest(path)})
    (RESULTS / "manifiesto_modelos_experimentales.json").write_text(json.dumps({
        "selection_data": "RAMA 2022 training through 2022-08-07 and temporal validation 2022-08-08 to 2022-10-19",
        "final_fit_data": "2022-01-01 to 2022-10-19, development stations only; 2022 Q4 and 2023 excluded",
        "heldout_stations": list(HOLDOUT), "artifacts": artifact_hashes,
        "frozen_models_modified": False, "external_2023_used_for_selection": False,
    }, ensure_ascii=False, indent=2), encoding="utf-8")
    # Hash every generated file except the hash list itself.
    results_hashes = [{"path": p.relative_to(ROOT).as_posix(), "bytes": p.stat().st_size, "sha256": digest(p)}
                      for p in sorted(RESULTS.iterdir()) if p.is_file() and p.name != "SHA256_RESULTADOS.csv"]
    (RESULTS / "SHA256_RESULTADOS.csv").write_text("path,bytes,sha256\n" + "\n".join(
        f'"{r["path"]}",{r["bytes"]},{r["sha256"]}' for r in results_hashes) + "\n", encoding="utf-8")
    print(json.dumps({"output": str(OUT), "selected_hybrids": selected,
                      "metric_rows": len(metric_frame), "external_candidate_rows": len(ext_rows),
                      "model_artifacts": len(artifact_hashes), "source_archives": source_audit,
                      "result_files": [{"name": p.name, "bytes": p.stat().st_size} for p in sorted(RESULTS.iterdir())]},
                     ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
