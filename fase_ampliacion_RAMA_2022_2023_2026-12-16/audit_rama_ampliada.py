from __future__ import annotations

import hashlib
import itertools
import json
import math
import zipfile
from pathlib import Path

import numpy as np
import pandas as pd
import xlrd
from scipy.spatial import Delaunay, QhullError
from scipy.stats import pearsonr, spearmanr
from sklearn.ensemble import GradientBoostingRegressor, RandomForestRegressor
from sklearn.linear_model import LinearRegression, Ridge
from sklearn.metrics import mean_absolute_error, mean_squared_error, r2_score
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler


ROOT = Path(__file__).resolve().parents[1]
OUT = Path(__file__).resolve().parent
RESULTS = OUT / "resultados"
DOCS = OUT / "documentacion"
SOURCE_DIR = ROOT / "evaluacion_espaciotemporal_viabilidad_2026-12-16_v1"
ZIP_PATHS = {
    2022: SOURCE_DIR / "originales" / "22RAMA.zip",
    2023: SOURCE_DIR / "originales" / "23RAMA.zip",
}
STATIONS_PATH = ROOT / "desarrollo_modelo_particulas_2022_2023_2026-12-10" / "datos" / "estaciones_rama_incluidas.csv"
GEOGRAPHY_PATH = SOURCE_DIR / "resultados" / "estaciones_georreferenciadas_RAMA_2023.csv"
PARAMS = ("O3", "CO", "NO2", "SO2", "NO", "NOX", "PM25", "PM10", "PMCO")
GAS_COLS = ("O3_ppm", "CO_ppm", "NO2_ppm", "SO2_ppm", "NO_ppm", "NOX_ppm")
TARGETS = {"PM2.5": "PM25_ug_m3", "PM10": "PM10_ug_m3"}
HOLDOUT = ("ACO", "AJM", "ATI", "BJU", "FAC", "MON", "SAG", "TLI")
TRAIN_START = "2022-01-01"
TRAIN_END = "2022-08-07"
VAL_START = "2022-08-08"
VAL_END = "2022-10-19"
SPATIAL_K = 5
SPATIAL_MIN_DONORS = 3
SPATIAL_POWER = 2
SPATIAL_MAX_KTH_KM = 22.65270874833184
UNITS = {
    "O3": {"source": "ppb", "standardized": "ppm", "factor": 0.001, "column": "O3_ppm"},
    "CO": {"source": "ppm", "standardized": "ppm", "factor": 1.0, "column": "CO_ppm"},
    "NO2": {"source": "ppb", "standardized": "ppm", "factor": 0.001, "column": "NO2_ppm"},
    "SO2": {"source": "ppb", "standardized": "ppm", "factor": 0.001, "column": "SO2_ppm"},
    "NO": {"source": "ppb", "standardized": "ppm", "factor": 0.001, "column": "NO_ppm"},
    "NOX": {"source": "ppb", "standardized": "ppm", "factor": 0.001, "column": "NOX_ppm"},
    "PM25": {"source": "ug/m3", "standardized": "ug/m3", "factor": 1.0, "column": "PM25_ug_m3"},
    "PM10": {"source": "ug/m3", "standardized": "ug/m3", "factor": 1.0, "column": "PM10_ug_m3"},
    "PMCO": {"source": "ug/m3", "standardized": "ug/m3", "factor": 1.0, "column": "PMCO_ug_m3"},
}


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def read_year(year: int, zip_path: Path, station_codes: list[str]):
    if not zip_path.is_file():
        raise FileNotFoundError(zip_path)
    matrices: dict[str, pd.DataFrame] = {}
    raw_audit: list[dict] = []
    with zipfile.ZipFile(zip_path) as archive:
        bad_entry = archive.testzip()
        if bad_entry:
            raise ValueError(f"CRC error in {zip_path}: {bad_entry}")
        names = sorted(name for name in archive.namelist() if name.lower().endswith(".xls"))
        found_params = {Path(name).stem.replace(str(year), "") for name in names}
        if found_params != set(PARAMS):
            raise ValueError(f"{year} parameter set differs from the expected nine: {sorted(found_params)}")
        for name in names:
            parameter = Path(name).stem.replace(str(year), "")
            book = xlrd.open_workbook(file_contents=archive.read(name), on_demand=True)
            if book.nsheets != 1:
                raise ValueError(f"{name} has {book.nsheets} sheets; expected one")
            sheet = book.sheet_by_index(0)
            headers = [str(sheet.cell_value(0, col)).strip() for col in range(sheet.ncols)]
            if headers[:2] != ["FECHA", "HORA"]:
                raise ValueError(f"Unexpected key columns in {name}: {headers[:2]}")
            source_codes = headers[2:]
            if len(set(source_codes)) != len(source_codes):
                raise ValueError(f"Duplicate station header in {name}")
            dates = [xlrd.xldate_as_datetime(sheet.cell_value(row, 0), book.datemode).date() for row in range(1, sheet.nrows)]
            hours = [int(sheet.cell_value(row, 1)) for row in range(1, sheet.nrows)]
            keys = pd.MultiIndex.from_arrays([pd.to_datetime(dates), hours], names=["fecha", "hora_original"])
            if len(keys) != 8760 or keys.has_duplicates:
                raise ValueError(f"{name} does not have 8,760 unique date/hour keys")
            if sorted(set(hours)) != list(range(1, 25)):
                raise ValueError(f"{name} does not preserve RAMA HORA 1-24")
            if dates[0].isoformat() != f"{year}-01-01" or dates[-1].isoformat() != f"{year}-12-31":
                raise ValueError(f"Unexpected date range in {name}")
            values = np.full((sheet.nrows - 1, len(source_codes)), np.nan, dtype=float)
            for r in range(1, sheet.nrows):
                for c in range(2, sheet.ncols):
                    cell = sheet.cell(r, c)
                    if cell.ctype in (xlrd.XL_CELL_NUMBER, xlrd.XL_CELL_DATE):
                        value = float(cell.value)
                        if value != -99:
                            values[r - 1, c - 2] = value
            raw = pd.DataFrame(values, index=keys, columns=source_codes)
            matrices[parameter] = raw.reindex(columns=station_codes)
            n_valid = int(np.isfinite(values).sum())
            negative_mask = np.isfinite(values) & (values < 0)
            raw_audit.append({
                "year": year,
                "parameter": parameter,
                "source_file": name,
                "rows": sheet.nrows - 1,
                "station_columns": len(source_codes),
                "stations_with_numeric_data": int((np.isfinite(values).sum(axis=0) > 0).sum()),
                "numeric_cells_all_source_columns": n_valid,
                "missing_cells_all_source_columns": int(values.size - n_valid),
                "negative_non_sentinel_cells": int(negative_mask.sum()),
                "zero_cells": int((np.isfinite(values) & (values == 0)).sum()),
                "min_numeric": float(np.nanmin(values)) if n_valid else None,
                "max_numeric": float(np.nanmax(values)) if n_valid else None,
                "start_date": dates[0].isoformat(),
                "end_date": dates[-1].isoformat(),
                "hour_min": min(hours),
                "hour_max": max(hours),
                "station_codes_not_in_32_site_catalog": "|".join(sorted(set(source_codes) - set(station_codes))),
            })
    index = next(iter(matrices.values())).index
    pieces = []
    for code in station_codes:
        rows = {"fecha": index.get_level_values("fecha"), "hora_original": index.get_level_values("hora_original"), "station_code": code}
        for parameter in PARAMS:
            raw = matrices[parameter][code].to_numpy(dtype=float)
            meta = UNITS[parameter]
            if parameter in ("O3", "NO2", "SO2", "NO", "NOX"):
                rows[f"{parameter}_ppb"] = raw
            column = meta["column"]
            rows[column] = raw * meta["factor"]
        pieces.append(pd.DataFrame(rows))
    panel = pd.concat(pieces, ignore_index=True)
    panel["year"] = year
    panel["source_system"] = "RAMA"
    panel = panel.sort_values(["station_code", "fecha", "hora_original"], ignore_index=True)
    return panel, raw_audit, matrices


def valid_candidate_sets() -> list[tuple[str, ...]]:
    sets = []
    for size in (2, 3, 4):
        for subset in itertools.combinations(GAS_COLS, size):
            # NOx is approximately the sum of NO and NO2; do not place both the
            # aggregate and either component in the same candidate feature set.
            if "NOX_ppm" in subset and ({"NO_ppm", "NO2_ppm"} & set(subset)):
                continue
            sets.append(subset)
    return sets


def corr(x: pd.Series, y: pd.Series) -> dict:
    use = x.notna() & y.notna()
    xv = x[use].to_numpy(float)
    yv = y[use].to_numpy(float)
    if len(xv) < 3 or np.ptp(xv) == 0 or np.ptp(yv) == 0:
        return {"n": len(xv), "pearson": None, "spearman": None}
    return {"n": len(xv), "pearson": float(pearsonr(xv, yv).statistic), "spearman": float(spearmanr(xv, yv).statistic)}


def audit_tables(year: int, panel: pd.DataFrame, raw_audit: list[dict], geography: pd.DataFrame):
    expected = len(panel)
    value_cols = {p: meta["column"] for p, meta in UNITS.items()}
    annual = []
    by_station = []
    by_month = []
    territorial = []
    for parameter, column in value_cols.items():
        valid = panel[column].notna()
        counts = panel.groupby("station_code", sort=True)[column].agg(["count", "size"])
        annual.append({
            "year": year,
            "parameter": parameter,
            "column": column,
            "source_unit": UNITS[parameter]["source"],
            "standardized_unit": UNITS[parameter]["standardized"],
            "station_hour_slots": expected,
            "valid_rows": int(valid.sum()),
            "missing_rows": int(expected - valid.sum()),
            "availability_pct": float(100 * valid.mean()),
            "stations_with_data": int((counts["count"] > 0).sum()),
            "stations_with_ge_75pct": int((counts["count"] >= 0.75 * 8760).sum()),
            "negative_non_sentinel_rows": int((valid & (panel[column] < 0)).sum()),
            "zero_rows": int((valid & (panel[column] == 0)).sum()),
            "min_numeric": float(panel.loc[valid, column].min()) if valid.any() else None,
            "max_numeric": float(panel.loc[valid, column].max()) if valid.any() else None,
        })
        for station_code, row in counts.iterrows():
            n = int(row["count"])
            by_station.append({"year": year, "parameter": parameter, "station_code": station_code, "expected_rows": 8760,
                               "valid_rows": n, "missing_rows": 8760 - n, "availability_pct": 100 * n / 8760})
        work = panel[["station_code", "fecha", column]].copy()
        work["month"] = pd.to_datetime(work["fecha"]).dt.month
        monthly = work.groupby(["station_code", "month"])[column].agg(["count", "size"]).reset_index()
        for row in monthly.itertuples(index=False):
            n = int(row.count)
            expected_month = 24 * pd.Period(f"{year}-{int(row.month):02d}").days_in_month
            by_month.append({"year": year, "parameter": parameter, "station_code": row.station_code, "month": int(row.month),
                             "expected_rows": expected_month, "valid_rows": n, "missing_rows": expected_month - n,
                             "availability_pct": 100 * n / expected_month})
        geo = geography[["station_code", "cvegeo", "demarcation"]].drop_duplicates("station_code")
        joined = panel[["station_code", column]].merge(geo, on="station_code", how="left")
        by_dem = joined.groupby(["cvegeo", "demarcation"], dropna=False)[column].agg(["count", "nunique"]).reset_index()
        # Count stations rather than numeric hours; concentration is never assigned to a whole polygon.
        station_counts = joined.loc[joined[column].notna(), ["station_code", "cvegeo", "demarcation"]].drop_duplicates().groupby(
            ["cvegeo", "demarcation"], dropna=False)["station_code"].nunique()
        for row in geography.drop_duplicates(["cvegeo", "demarcation"])[["cvegeo", "demarcation"]].itertuples(index=False):
            key = (row.cvegeo, row.demarcation)
            territorial.append({"year": year, "parameter": parameter, "cvegeo": row.cvegeo, "demarcation": row.demarcation,
                                "stations_with_any_data": int(station_counts.get(key, 0)),
                                "interpretation": "estaciones ubicadas; sin asignar concentración a toda la demarcación"})
    correlations = []
    columns = [meta["column"] for meta in UNITS.values()]
    # Exclude same-station PMco from candidate features; retain it in the audit to show the mass relationship.
    for a, b in itertools.combinations(columns, 2):
        result = corr(panel[a], panel[b])
        group_a = panel[a] - panel.groupby("station_code")[a].transform("mean")
        group_b = panel[b] - panel.groupby("station_code")[b].transform("mean")
        within = corr(group_a, group_b)
        correlations.append({"year": year, "variable_a": a, "variable_b": b, **result,
                             "pearson_station_demeaned": within["pearson"], "spearman_station_demeaned": within["spearman"],
                             "station_demeaned_n": within["n"]})
    closures = []
    closure_station = []
    for label, formula, inputs, tolerance in [
        ("NOX_vs_NO_plus_NO2", "NOX_ppm - NO_ppm - NO2_ppm", ["NOX_ppm", "NO_ppm", "NO2_ppm"], 0.001),
        ("PM10_vs_PM25_plus_PMCO", "PM10_ug_m3 - PM25_ug_m3 - PMCO_ug_m3", ["PM10_ug_m3", "PM25_ug_m3", "PMCO_ug_m3"], 1.0),
    ]:
        use = panel[inputs].notna().all(axis=1)
        residual = panel.loc[use, inputs[0]] - panel.loc[use, inputs[1]] - panel.loc[use, inputs[2]]
        closures.append({"year": year, "relationship": label, "residual_formula": formula, "n_same_station_hours": int(use.sum()),
                         "stations": int(panel.loc[use, "station_code"].nunique()), "median_residual": float(residual.median()),
                         "mae_abs_residual": float(residual.abs().mean()), "p95_abs_residual": float(residual.abs().quantile(.95)),
                         "max_abs_residual": float(residual.abs().max()), "within_rounding_tolerance_pct": float(100 * (residual.abs() <= tolerance).mean()),
                         "rounding_tolerance": tolerance, "decision": "no usar como predictor; relación algebraica/circular"})
        temp = panel.loc[use, ["station_code", *inputs]].copy()
        temp["abs_residual"] = residual.abs().to_numpy()
        per_site = temp.groupby("station_code")["abs_residual"].agg(["count", "mean", lambda x: x.quantile(.95)]).reset_index()
        for row in per_site.itertuples(index=False):
            closure_station.append({"year": year, "relationship": label, "station_code": row.station_code,
                                    "same_station_hours": int(row.count), "mae_abs_residual": float(row.mean), "p95_abs_residual": float(row[3])})
    concurrency = []
    gases = list(GAS_COLS)
    for target, target_col in TARGETS.items():
        observed = panel[target_col].notna()
        n_target = int(observed.sum())
        for subset in valid_candidate_sets():
            mask = observed & panel[list(subset)].notna().all(axis=1)
            concurrency.append({"year": year, "target": target, "target_observed_rows": n_target, "predictor_set": "|".join(subset),
                                "n_gases": len(subset), "complete_target_predictor_rows": int(mask.sum()),
                                "stations": int(panel.loc[mask, "station_code"].nunique()),
                                "pct_of_target_observations": float(100 * mask.sum() / n_target) if n_target else None,
                                "contains_NOx_with_NO_or_NO2": False})
        complement = "PM10_ug_m3" if target == "PM2.5" else "PM25_ug_m3"
        comp_mask = observed & panel[complement].notna()
        concurrency.append({"year": year, "target": target, "target_observed_rows": n_target, "predictor_set": f"{complement}_CIRCULAR_TEST_ONLY",
                            "n_gases": 0, "complete_target_predictor_rows": int(comp_mask.sum()),
                            "stations": int(panel.loc[comp_mask, "station_code"].nunique()),
                            "pct_of_target_observations": float(100 * comp_mask.sum() / n_target) if n_target else None,
                            "contains_NOx_with_NO_or_NO2": False})
    temporal = []
    for parameter, column in value_cols.items():
        work = panel[["fecha", "hora_original", column]].copy()
        work["month"] = pd.to_datetime(work["fecha"]).dt.month
        for dimension in ("month", "hora_original"):
            grouped = work.groupby(dimension)[column]
            for value, series in grouped:
                numeric = series.dropna()
                temporal.append({"year": year, "parameter": parameter, "dimension": dimension, "value": int(value),
                                 "n": int(numeric.size), "mean": float(numeric.mean()) if len(numeric) else None,
                                 "median": float(numeric.median()) if len(numeric) else None,
                                 "p90": float(numeric.quantile(.9)) if len(numeric) else None})
    return annual, by_station, by_month, territorial, correlations, closures, closure_station, concurrency, temporal


def haversine_km(point: np.ndarray, others: np.ndarray) -> np.ndarray:
    lon1, lat1 = np.radians(point[0]), np.radians(point[1])
    lon2, lat2 = np.radians(others[:, 0]), np.radians(others[:, 1])
    h = np.sin((lat2 - lat1) / 2) ** 2 + np.cos(lat1) * np.cos(np.radians(lat2)) * np.sin((lon2 - lon1) / 2) ** 2
    return 6371.0088 * 2 * np.arcsin(np.sqrt(np.clip(h, 0, 1)))


def inside_hull(xy: np.ndarray, point: np.ndarray) -> bool:
    try:
        return bool(Delaunay(xy).find_simplex(point, tol=1e-10) >= 0)
    except QhullError:
        return False


def interpolate_matrix(values: np.ndarray, target_idx: int, donor_indices: list[int], xy: np.ndarray,
                       radius_km: float, k: int, min_donors: int) -> np.ndarray:
    result = np.full(values.shape[0], np.nan, dtype=float)
    if not donor_indices:
        return result
    distances = haversine_km(xy[target_idx], xy[donor_indices])
    order = np.argsort(distances)
    numerator = np.zeros(values.shape[0], dtype=float)
    denominator = np.zeros(values.shape[0], dtype=float)
    count = np.zeros(values.shape[0], dtype=np.int16)
    for pos in order:
        distance = float(distances[pos])
        if distance > radius_km:
            break
        col = values[:, donor_indices[pos]]
        use = np.isfinite(col) & (count < k)
        if use.any():
            weight = 1 / max(distance, 1e-6) ** SPATIAL_POWER
            numerator[use] += col[use] * weight
            denominator[use] += weight
            count[use] += 1
    valid = count >= min_donors
    result[valid] = numerator[valid] / denominator[valid]
    return result


def metrics(y: np.ndarray, pred: np.ndarray, high_threshold: float) -> dict:
    mask = np.isfinite(y) & np.isfinite(pred)
    actual = y[mask]
    estimate = pred[mask]
    if not len(actual):
        return {"n": 0, "mae": None, "rmse": None, "r2": None, "bias_est_minus_obs": None,
                "n_high": 0, "mae_high": None, "bias_high": None}
    high = actual >= high_threshold
    return {
        "n": int(len(actual)),
        "mae": float(mean_absolute_error(actual, estimate)),
        "rmse": float(mean_squared_error(actual, estimate) ** .5),
        "r2": float(r2_score(actual, estimate)) if len(actual) > 1 else None,
        "bias_est_minus_obs": float(np.mean(estimate - actual)),
        "n_high": int(high.sum()),
        "mae_high": float(mean_absolute_error(actual[high], estimate[high])) if high.any() else None,
        "bias_high": float(np.mean(estimate[high] - actual[high])) if high.any() else None,
    }


def make_model(family: str):
    if family == "linear":
        return make_pipeline(StandardScaler(), LinearRegression())
    if family == "ridge":
        return make_pipeline(StandardScaler(), Ridge(alpha=1.0))
    if family == "random_forest":
        return RandomForestRegressor(n_estimators=100, max_depth=12, min_samples_leaf=4, random_state=42, n_jobs=-1)
    if family == "gradient_boosting":
        return GradientBoostingRegressor(n_estimators=100, learning_rate=.05, max_depth=2, min_samples_leaf=8,
                                         loss="huber", random_state=42)
    raise ValueError(family)


def run_model_experiments(panel: pd.DataFrame, stations: pd.DataFrame):
    codes = sorted(stations.station_code.astype(str))
    dev_codes = [code for code in codes if code not in HOLDOUT]
    xy = stations.set_index("station_code").reindex(codes)[["lon", "lat"]].to_numpy(float)
    station_index = {code: index for index, code in enumerate(codes)}
    times = pd.MultiIndex.from_product([pd.date_range("2022-01-01", "2022-12-31", freq="D"), range(1, 25)], names=["fecha", "hora_original"])
    matrix_cols = list(GAS_COLS) + list(TARGETS.values())
    matrices = {}
    for column in matrix_cols:
        matrices[column] = panel.pivot(index=["fecha", "hora_original"], columns="station_code", values=column).reindex(index=times, columns=codes).to_numpy(float)
    # Freeze geometry support and compute same-hour fields only from the development sites.
    dev_idx = [station_index[code] for code in dev_codes]
    avg_lat = float(np.mean(xy[:, 1]))
    projected = np.column_stack([xy[:, 0] * math.cos(math.radians(avg_lat)), xy[:, 1]])
    site_support = {}
    for code in codes:
        target_idx = station_index[code]
        donors = [i for i in dev_idx if i != target_idx]
        distances = np.sort(haversine_km(xy[target_idx], xy[donors]))
        kth = float(distances[min(SPATIAL_K, len(distances)) - 1])
        site_support[code] = inside_hull(projected[donors], projected[target_idx]) and kth <= SPATIAL_MAX_KTH_KM
    spatial = {}
    for column, matrix in matrices.items():
        spatial_matrix = np.full_like(matrix, np.nan)
        for code in codes:
            target_idx = station_index[code]
            if site_support[code]:
                donors = [i for i in dev_idx if i != target_idx]
                spatial_matrix[:, target_idx] = interpolate_matrix(matrix, target_idx, donors, xy, SPATIAL_MAX_KTH_KM,
                                                                    SPATIAL_K, SPATIAL_MIN_DONORS)
        spatial[column] = spatial_matrix
    panel = panel.copy()
    time_lookup = {key: i for i, key in enumerate(times.tolist())}
    panel["_time_index"] = [time_lookup[(pd.Timestamp(date), int(hour))] for date, hour in zip(panel.fecha, panel.hora_original)]
    panel["_station_index"] = panel.station_code.map(station_index).astype(int)
    row = np.arange(len(panel))
    for column, matrix in matrices.items():
        panel[column + "_idw_excluding_target"] = spatial[column][panel._time_index.to_numpy(), panel._station_index.to_numpy()]
    panel["hour_sin"] = np.sin(2 * np.pi * (panel.hora_original.astype(float) - 1) / 24)
    panel["hour_cos"] = np.cos(2 * np.pi * (panel.hora_original.astype(float) - 1) / 24)
    month = pd.to_datetime(panel.fecha).dt.month.astype(float)
    panel["month_sin"] = np.sin(2 * np.pi * (month - 1) / 12)
    panel["month_cos"] = np.cos(2 * np.pi * (month - 1) / 12)
    geo = stations.set_index("station_code")
    panel["lat"] = panel.station_code.map(geo.lat).astype(float)
    panel["lon"] = panel.station_code.map(geo.lon).astype(float)
    panel["_in_geometry_support"] = panel.station_code.map(site_support).astype(bool)
    panel["_date"] = pd.to_datetime(panel.fecha).dt.strftime("%Y-%m-%d")
    train_time = panel._date.between(TRAIN_START, TRAIN_END)
    val_time = panel._date.between(VAL_START, VAL_END)
    development = panel.station_code.isin(dev_codes)
    heldout = panel.station_code.isin(HOLDOUT)
    scopes = {
        "temporal_seen_station": development & val_time,
        "spatial_same_period": heldout & train_time,
        "spatiotemporal_holdout": heldout & val_time,
    }
    context = ["hour_sin", "hour_cos", "month_sin", "month_cos", "lat", "lon"]
    gas_sets = valid_candidate_sets()
    reference_sets = [
        ("2g_O3_CO", ("O3_ppm", "CO_ppm")),
        ("3g_O3_CO_NO2", ("O3_ppm", "CO_ppm", "NO2_ppm")),
        ("4g_original", ("O3_ppm", "CO_ppm", "NO2_ppm", "SO2_ppm")),
        ("4g_with_NO", ("O3_ppm", "CO_ppm", "NO_ppm", "SO2_ppm")),
        ("4g_with_NOX", ("O3_ppm", "CO_ppm", "NOX_ppm", "SO2_ppm")),
    ]
    metrics_rows = []
    coverage_rows = []
    paired_rows = []
    site_rows = []
    for target, target_col in TARGETS.items():
        target_train = train_time & development & panel[target_col].notna()
        threshold = float(panel.loc[target_train, target_col].quantile(.90))
        # Baselines are fixed from the same development training period.
        global_median = float(panel.loc[target_train, target_col].median())
        candidates = [("linear", subset) for subset in gas_sets] + [("ridge", subset) for subset in gas_sets]
        candidates += [(family, subset) for _, subset in reference_sets for family in ("random_forest", "gradient_boosting")]
        target_col_matrix = matrices[target_col]
        for mode in ("observed", "spatial_idw"):
            for family, subset in candidates:
                input_cols = list(subset) if mode == "observed" else [c + "_idw_excluding_target" for c in subset]
                fit_mask = target_train & panel[input_cols].notna().all(axis=1)
                if mode == "spatial_idw":
                    fit_mask &= panel._in_geometry_support
                train = panel.loc[fit_mask]
                if len(train) < 500 or train.station_code.nunique() < 3:
                    continue
                model = make_model(family)
                model.fit(train[input_cols + context].to_numpy(float), train[target_col].to_numpy(float))
                set_name = "+".join(subset)
                for scope, scope_mask in scopes.items():
                    observed_mask = scope_mask & panel[target_col].notna()
                    denominator = int(observed_mask.sum())
                    available = observed_mask & panel[input_cols].notna().all(axis=1)
                    if mode == "spatial_idw":
                        available &= panel._in_geometry_support
                    test = panel.loc[available]
                    pred = model.predict(test[input_cols + context].to_numpy(float)) if len(test) else np.array([], dtype=float)
                    model_metrics = metrics(test[target_col].to_numpy(float), pred, threshold)
                    metrics_rows.append({"target": target, "scope": scope, "mode": mode, "family": family,
                                         "predictors": set_name, "predictor_count": len(subset), "training_rows": len(train),
                                         "training_stations": int(train.station_code.nunique()), "target_observed_rows_in_scope": denominator,
                                         "supported_rows": len(test), "coverage_pct": 100 * len(test) / denominator if denominator else None,
                                         **model_metrics})
                    coverage_rows.append({"target": target, "scope": scope, "mode": mode, "family": family,
                                          "predictors": set_name, "target_observed_rows": denominator,
                                          "supported_rows": len(test), "coverage_pct": 100 * len(test) / denominator if denominator else None})
                    # Paired comparison with direct PM-IDW uses exactly the same held-out station-hours.
                    direct_idw_col = target_col + "_idw_excluding_target"
                    paired_mask = available & panel[direct_idw_col].notna()
                    paired = panel.loc[paired_mask]
                    paired_pred = model.predict(paired[input_cols + context].to_numpy(float)) if len(paired) else np.array([], dtype=float)
                    idw_pred = paired[direct_idw_col].to_numpy(float)
                    for method_name, values in (("candidate", paired_pred), ("idw_pm_direct_p2_k5", idw_pred)):
                        paired_rows.append({"target": target, "scope": scope, "mode": mode, "family": family,
                                            "predictors": set_name, "method": method_name,
                                            "paired_n": len(paired), "paired_stations": int(paired.station_code.nunique()),
                                            **metrics(paired[target_col].to_numpy(float), values, threshold)})
                    # Predictions by station are retained for audit; they remain exploratory.
                    if len(test):
                        site_frame = pd.DataFrame({"station_code": test.station_code.to_numpy(), "observed": test[target_col].to_numpy(float),
                                                   "predicted": pred, "high_threshold": threshold})
                        for station_code, group in site_frame.groupby("station_code"):
                            s = metrics(group.observed.to_numpy(float), group.predicted.to_numpy(float), threshold)
                            site_rows.append({"target": target, "scope": scope, "mode": mode, "family": family,
                                              "predictors": set_name, "station_code": station_code, **s})
        # Direct particle baselines evaluated independently and on their own supported cohort.
        for scope, scope_mask in scopes.items():
            observed_mask = scope_mask & panel[target_col].notna()
            denominator = int(observed_mask.sum())
            for baseline, pred_col in (("train_global_median", None), ("nearest_neighbor", None), ("idw_pm_direct_p2_k5", target_col + "_idw_excluding_target")):
                if baseline == "train_global_median":
                    available = observed_mask
                    pred = np.full(int(available.sum()), global_median)
                elif baseline == "nearest_neighbor":
                    nearest_matrix = np.full_like(target_col_matrix, np.nan)
                    for code in codes:
                        j = station_index[code]
                        if site_support[code]:
                            donors = [i for i in dev_idx if i != j]
                            nearest_matrix[:, j] = interpolate_matrix(target_col_matrix, j, donors, xy,
                                SPATIAL_MAX_KTH_KM, 1, 1)
                    nearest_col = target_col + "_nearest_direct"
                    panel[nearest_col] = nearest_matrix[panel._time_index.to_numpy(), panel._station_index.to_numpy()]
                    available = observed_mask & panel[nearest_col].notna()
                    pred = panel.loc[available, nearest_col].to_numpy(float)
                else:
                    available = observed_mask & panel[pred_col].notna()
                    pred = panel.loc[available, pred_col].to_numpy(float)
                test = panel.loc[available]
                values = pred if baseline != "train_global_median" else pred
                metrics_rows.append({"target": target, "scope": scope, "mode": "direct_particle", "family": baseline,
                                     "predictors": "", "predictor_count": 0, "training_rows": int(target_train.sum()),
                                     "training_stations": int(panel.loc[target_train, "station_code"].nunique()),
                                     "target_observed_rows_in_scope": denominator, "supported_rows": len(test),
                                     "coverage_pct": 100 * len(test) / denominator if denominator else None,
                                     **metrics(test[target_col].to_numpy(float), values, threshold)})
    return pd.DataFrame(metrics_rows), pd.DataFrame(coverage_rows), pd.DataFrame(paired_rows), pd.DataFrame(site_rows)


def main():
    RESULTS.mkdir(parents=True, exist_ok=True)
    DOCS.mkdir(parents=True, exist_ok=True)
    stations = pd.read_csv(STATIONS_PATH, encoding="utf-8-sig")
    stations = stations.loc[stations.source_system.eq("RAMA")].copy()
    stations["station_code"] = stations.station_code.astype(str)
    if stations.station_code.duplicated().any() or len(stations) != 32:
        raise ValueError("Expected the frozen 32-site RAMA roster")
    geography = pd.read_csv(GEOGRAPHY_PATH, encoding="utf-8-sig")
    all_panels = {}
    source_entries = []
    raw_audit_rows = []
    annual_rows, station_rows, monthly_rows, territorial_rows = [], [], [], []
    correlation_rows, closure_rows, closure_station_rows, concurrency_rows, temporal_rows = [], [], [], [], []
    for year, zip_path in ZIP_PATHS.items():
        panel, raw_audit, _ = read_year(year, zip_path, stations.station_code.tolist())
        panel = panel.merge(stations[["station_code", "station_name", "municipality", "state", "lat", "lon", "point_inside_84_geometry"]],
                            on="station_code", how="left", validate="many_to_one")
        if panel[["lat", "lon"]].isna().any().any():
            raise ValueError("Every panel station needs curated coordinates")
        if panel.duplicated(["station_code", "fecha", "hora_original"]).any():
            raise ValueError("Duplicate station-date-hour keys in prepared panel")
        all_panels[year] = panel
        raw_audit_rows.extend(raw_audit)
        tables = audit_tables(year, panel, raw_audit, geography)
        annual_rows.extend(tables[0]); station_rows.extend(tables[1]); monthly_rows.extend(tables[2]); territorial_rows.extend(tables[3])
        correlation_rows.extend(tables[4]); closure_rows.extend(tables[5]); closure_station_rows.extend(tables[6])
        concurrency_rows.extend(tables[7]); temporal_rows.extend(tables[8])
        panel_path = RESULTS / f"rama_{year}_32_estaciones_9_variables.csv.gz"
        panel.to_csv(panel_path, index=False, compression="gzip", encoding="utf-8")
        with zipfile.ZipFile(zip_path) as archive:
            source_entries.append({"year": year, "path": str(zip_path.relative_to(ROOT)), "bytes": zip_path.stat().st_size,
                                   "sha256": sha256(zip_path), "crc_error": archive.testzip(),
                                   "entries": [{"name": item.filename, "bytes": item.file_size} for item in archive.infolist()]})
    for filename, rows in [
        ("auditoria_archivos_xls.csv", raw_audit_rows),
        ("disponibilidad_anual_9_variables.csv", annual_rows),
        ("disponibilidad_estacion_variable.csv", station_rows),
        ("disponibilidad_mensual_estacion_variable.csv", monthly_rows),
        ("cobertura_demarcacion_por_variable.csv", territorial_rows),
        ("correlaciones_pearson_spearman.csv", correlation_rows),
        ("identidades_y_circularidad.csv", closure_rows),
        ("identidades_por_estacion.csv", closure_station_rows),
        ("disponibilidad_simultanea_candidatos.csv", concurrency_rows),
        ("resumen_temporal_mensual_horario.csv", temporal_rows),
    ]:
        pd.DataFrame(rows).to_csv(RESULTS / filename, index=False, encoding="utf-8-sig")
    metrics_frame, coverage_frame, paired_frame, site_frame = run_model_experiments(all_panels[2022], stations)
    metrics_frame.to_csv(RESULTS / "metricas_modelos_expandida_2022.csv", index=False, encoding="utf-8-sig")
    coverage_frame.to_csv(RESULTS / "cobertura_modelos_expandida_2022.csv", index=False, encoding="utf-8-sig")
    paired_frame.to_csv(RESULTS / "comparacion_pareada_IDW_2022.csv", index=False, encoding="utf-8-sig")
    site_frame.to_csv(RESULTS / "metricas_por_estacion_modelos_expandida_2022.csv", index=False, encoding="utf-8-sig")
    manifest = {
        "generated_date": "2026-12-16",
        "raw_archives": source_entries,
        "station_roster_path": str(STATIONS_PATH.relative_to(ROOT)),
        "station_roster_sha256": sha256(STATIONS_PATH),
        "geography_mapping_path": str(GEOGRAPHY_PATH.relative_to(ROOT)),
        "geography_mapping_sha256": sha256(GEOGRAPHY_PATH),
        "station_count": 32,
        "variables": PARAMS,
        "units": UNITS,
        "missing_rule": "RAMA -99 and blank cells are missing; zero is retained; negative numeric values are flagged and preserved for review.",
        "clock_rule": "Keep RAMA FECHA and HORA 1-24 unchanged; no inferred timezone conversion.",
        "train_validation": {"train": [TRAIN_START, TRAIN_END], "temporal_validation": [VAL_START, VAL_END],
                             "prior_q4_2022_excluded": ["2022-10-20", "2022-12-31"], "heldout_stations": list(HOLDOUT)},
        "spatial_rule": {"k": SPATIAL_K, "minimum_donors": SPATIAL_MIN_DONORS, "idw_power": SPATIAL_POWER,
                         "max_kth_distance_km": SPATIAL_MAX_KTH_KM, "heldout_stations_excluded_from_training_and_donors": True},
        "model_family_parameters": {"linear": "StandardScaler + LinearRegression", "ridge": "StandardScaler + Ridge(alpha=1)",
                                    "random_forest": "100 trees, depth 12, leaf 4, seed 42",
                                    "gradient_boosting": "100 estimators, depth 2, Huber, learning rate .05, leaf 8, seed 42"},
        "model_use_warning": "All 2022 expanded-feature results are exploratory; 2023 was used in prior project development and is not rescored for candidate selection.",
        "pmco_policy": "PMCO is excluded from features because raw observations satisfy PM10 approximately equals PM25 plus PMCO to measurement rounding.",
        "complementary_pm_policy": "PM10-to-PM2.5 and PM2.5-to-PM10 are measured only for leakage diagnosis, not accepted as predictors because the target is a component of the other measurement under the observed PMco identity.",
    }
    (RESULTS / "manifiesto_experimento.json").write_text(json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8")
    result_files = sorted(p for p in RESULTS.iterdir() if p.is_file())
    hashes = [{"path": p.relative_to(ROOT).as_posix(), "bytes": p.stat().st_size, "sha256": sha256(p)} for p in result_files]
    (RESULTS / "SHA256_RESULTADOS.csv").write_text("path,bytes,sha256\n" + "\n".join(f'"{r["path"]}",{r["bytes"]},{r["sha256"]}' for r in hashes) + "\n", encoding="utf-8")
    print(json.dumps({"output": str(OUT), "annual": annual_rows, "closures": closure_rows,
                      "model_metric_rows": len(metrics_frame), "paired_metric_rows": len(paired_frame),
                      "files": [{"name": p.name, "bytes": p.stat().st_size} for p in result_files]},
                     ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
