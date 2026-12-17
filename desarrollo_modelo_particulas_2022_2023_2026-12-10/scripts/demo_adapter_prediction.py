"""Show how a future UI can call the guarded adapter using a 2023 RAMA row.

Reads only station/time/gas columns; it intentionally does not load PM labels.
"""
from __future__ import annotations

import importlib.util
import json
from pathlib import Path

import pandas as pd


DEV = Path(__file__).resolve().parents[1]
EXTERNAL = DEV / "datos" / "rama_2023_externo.csv"
ADAPTER = DEV / "src" / "estimacion_experimental.py"
GASES = ["O3_ppm", "CO_ppm", "NO2_ppm", "SO2_ppm"]


def main() -> None:
    spec = importlib.util.spec_from_file_location("estimacion_experimental", ADAPTER)
    if spec is None or spec.loader is None:
        raise ImportError(f"Cannot load adapter from {ADAPTER}")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    estimator = module.ExperimentalParticulateEstimator(DEV)
    source = pd.read_csv(EXTERNAL, usecols=["station_code", "fecha", "hora_original", *GASES], low_memory=False)
    supported_codes = sorted({
        item["station_code"]
        for item in estimator.support["station_support_by_target"]["PM2.5"]
    })
    eligible = source.loc[source["station_code"].isin(supported_codes)].dropna(subset=GASES)
    row = eligible.iloc[0]
    output = estimator.estimate(
        target="PM2.5",
        station_code=str(row["station_code"]),
        fecha=str(row["fecha"]),
        hora_original=int(row["hora_original"]),
        concentrations_ppm={column: float(row[column]) for column in GASES},
    )
    print(json.dumps(output, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()

