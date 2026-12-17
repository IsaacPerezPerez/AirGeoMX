"""Recompute external abstention coverage by joining predictions to RAMA keys."""
from __future__ import annotations

from pathlib import Path

import pandas as pd


APP_DIR = Path(__file__).resolve().parent
EXPERIMENT_DIR = APP_DIR.parent / "desarrollo_modelo_particulas_2022_2023_2026-12-10"
RESULTS_DIR = EXPERIMENT_DIR / "resultados"
PREDICTIONS = RESULTS_DIR / "predicciones_externas_2023.csv"
RAMA = EXPERIMENT_DIR / "datos" / "rama_2023_externo.csv"
CANDIDATE = "linear__C_gases_time_space_station"
TARGETS = ("PM2.5", "PM10")
KEYS = ["station_code", "fecha", "hora_original"]


def recompute_coverage() -> tuple[pd.DataFrame, pd.DataFrame]:
    """Return per-target union coverage and the CO-negative joined rows.

    Prediction and RAMA records are joined only on station, date and the
    original RAMA HORA label. This audits the application input rule without
    changing any prediction or scientific metric.
    """
    rama = pd.read_csv(
        RAMA,
        usecols=KEYS + ["CO_ppm"],
        dtype={"station_code": "string", "hora_original": "int8"},
        low_memory=False,
    )
    rama["CO_ppm"] = pd.to_numeric(rama["CO_ppm"], errors="coerce")
    negative_co = rama.loc[rama["CO_ppm"].lt(0), KEYS + ["CO_ppm"]]
    if negative_co.duplicated(KEYS).any():
        raise AssertionError("RAMA contains duplicate keys among negative CO records")

    counts = {
        target: {"n_external": 0, "n_negative_model_output": 0,
                 "n_negative_co": 0, "overlap": 0, "stations": set()}
        for target in TARGETS
    }
    details: list[dict] = []
    usecols = ["target", "candidate_id", *KEYS, "observed", "estimated"]
    for chunk in pd.read_csv(
        PREDICTIONS,
        usecols=usecols,
        chunksize=50_000,
        dtype={"station_code": "string", "hora_original": "int8"},
        low_memory=False,
    ):
        selected = chunk.loc[
            chunk["candidate_id"].eq(CANDIDATE) & chunk["target"].isin(TARGETS)
        ]
        joined = selected.merge(negative_co, on=KEYS, how="left", validate="many_to_one")
        for target, rows in joined.groupby("target", sort=False):
            result = counts[target]
            result["n_external"] += len(rows)
            result["n_negative_model_output"] += int(rows["estimated"].lt(0).sum())
            is_negative_co = rows["CO_ppm"].notna()
            result["n_negative_co"] += int(is_negative_co.sum())
            result["overlap"] += int((is_negative_co & rows["estimated"].lt(0)).sum())
            result["stations"].update(rows["station_code"].astype(str))
            for row in rows.loc[is_negative_co].itertuples(index=False):
                details.append({
                    "target": target,
                    "candidate_id": CANDIDATE,
                    "station_code": row.station_code,
                    "fecha": row.fecha,
                    "hora_original": int(row.hora_original),
                    "CO_ppm": float(row.CO_ppm),
                    "observed": float(row.observed),
                    "estimated": float(row.estimated),
                })

    summary = []
    for target in TARGETS:
        row = counts[target]
        excluded_union = row["n_negative_model_output"] + row["n_negative_co"] - row["overlap"]
        row_out = {
            "target": target,
            "candidate_id": CANDIDATE,
            "n_external": row["n_external"],
            "n_stations": len(row["stations"]),
            "n_negative_model_output": row["n_negative_model_output"],
            "n_negative_co": row["n_negative_co"],
            "overlap": row["overlap"],
            "n_admissible": row["n_external"] - excluded_union,
            "coverage_model_output_pct": 100 * (row["n_external"] - row["n_negative_model_output"]) / row["n_external"],
            "coverage_joint_rules_pct": 100 * (row["n_external"] - excluded_union) / row["n_external"],
        }
        summary.append(row_out)
    detail_frame = pd.DataFrame(details).sort_values(["target", *KEYS], ignore_index=True)
    return pd.DataFrame(summary), detail_frame


if __name__ == "__main__":
    summary, details = recompute_coverage()
    summary.to_csv(RESULTS_DIR / "cobertura_abstenciones_externas_2023.csv", index=False, encoding="utf-8-sig")
    details.to_csv(RESULTS_DIR / "casos_co_negativo_externo_2023.csv", index=False, encoding="utf-8-sig")
    print(summary.to_string(index=False))
    print(f"Detalle de claves CO negativas: {len(details)} filas")
