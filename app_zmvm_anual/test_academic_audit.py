"""Checks that the published external metrics match the preserved predictions."""
from __future__ import annotations

import csv
import json
import math
import unittest
from pathlib import Path

import pandas as pd

from audit_external_coverage import recompute_coverage


APP_DIR = Path(__file__).resolve().parent
EXPERIMENT = APP_DIR.parent / "desarrollo_modelo_particulas_2022_2023_2026-12-10"
RESULTS = EXPERIMENT / "resultados"
CANDIDATE = "linear__C_gases_time_space_station"


class AcademicDeliveryAudit(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.selection = json.loads((RESULTS / "seleccion_validacion_2022.json").read_text(encoding="utf-8"))
        cls.external_manifest = json.loads(
            (RESULTS / "manifiesto_evaluacion_externa_2023.json").read_text(encoding="utf-8")
        )
        with (RESULTS / "metricas_externas_2023_globales.csv").open(encoding="utf-8-sig", newline="") as stream:
            cls.metrics = list(csv.DictReader(stream))
        with (RESULTS / "comparacion_AB_C_externa_2023.csv").open(encoding="utf-8-sig", newline="") as stream:
            cls.ablations = list(csv.DictReader(stream))

    def test_external_year_was_not_used_to_select_or_refit(self):
        self.assertFalse(self.external_manifest["external_values_used_for_model_or_feature_selection"])
        self.assertFalse(self.external_manifest["external_values_used_to_refit_or_modify_models"])
        self.assertFalse(self.external_manifest["2022_prior_test_used"])
        for target in ("PM2.5", "PM10"):
            self.assertEqual(self.selection["targets"][target]["selected_candidate"], CANDIDATE)
            self.assertFalse(self.selection["2023_external_labels_used_for_selection"])

    def test_external_metrics_recompute_from_preserved_predictions(self):
        usecols = ["target", "candidate_id", "station_code", "observed", "estimated"]
        predictions: dict[str, list[tuple[str, float, float]]] = {"PM2.5": [], "PM10": []}
        path = RESULTS / "predicciones_externas_2023.csv"
        for chunk in pd.read_csv(path, usecols=usecols, chunksize=50_000):
            selected = chunk.loc[
                chunk["candidate_id"].eq(CANDIDATE) & chunk["target"].isin(predictions)
            ]
            for row in selected.itertuples(index=False):
                predictions[row.target].append((str(row.station_code), float(row.observed), float(row.estimated)))

        metric_rows = {(row["target"], row["candidate_id"]): row for row in self.metrics}
        expected = {
            "PM2.5": (72_506, 15, 6.381611, 9.409591, 0.404790, 0.065145),
            "PM10": (93_555, 20, 13.459497, 19.861837, 0.440949, -0.758201),
        }
        for target, (expected_n, expected_stations, expected_mae, expected_rmse, expected_r2, expected_bias) in expected.items():
            with self.subTest(target=target):
                rows = predictions[target]
                n = len(rows)
                self.assertEqual(n, expected_n)
                self.assertEqual(len({row[0] for row in rows}), expected_stations)
                observed = [row[1] for row in rows]
                estimated = [row[2] for row in rows]
                errors = [p - y for y, p in zip(observed, estimated)]
                mae = math.fsum(abs(error) for error in errors) / n
                rmse = math.sqrt(math.fsum(error * error for error in errors) / n)
                mean_observed = math.fsum(observed) / n
                total_sum_squares = math.fsum((value - mean_observed) ** 2 for value in observed)
                r2 = 1 - math.fsum(error * error for error in errors) / total_sum_squares
                bias = math.fsum(errors) / n
                stored = metric_rows[(target, CANDIDATE)]
                for key, value, reference in (
                    ("n", n, expected_n),
                    ("mae", mae, expected_mae),
                    ("rmse", rmse, expected_rmse),
                    ("r2", r2, expected_r2),
                    ("bias_estimate_minus_observed", bias, expected_bias),
                ):
                    self.assertAlmostEqual(float(stored[key]), value, delta=2e-6, msg=key)
                    if key != "n":
                        self.assertAlmostEqual(value, reference, delta=2e-6, msg=f"reported {key}")

    def test_gas_improvements_use_same_frozen_external_rows(self):
        for row in self.ablations:
            target = row["target"]
            self.assertEqual(int(row["n_common_2023"]), {"PM2.5": 72_506, "PM10": 93_555}[target])
            calculated = (
                float(row["mae_B_time_space_station"]) - float(row["mae_C_gases_time_space_station"])
            ) / float(row["mae_B_time_space_station"])
            self.assertAlmostEqual(calculated, float(row["mae_relative_improvement_C_vs_B"]), delta=1e-7)

    def test_joint_abstention_coverage_reproduces_from_rama_keys(self):
        summary, details = recompute_coverage()
        expected = {
            "PM2.5": (72_506, 15, 30, 7, 0, 72_469, 99.94896974043527),
            "PM10": (93_555, 20, 115, 7, 0, 93_433, 99.86959542515098),
        }
        # Keep the output-only coverage check separate from the joint rule.
        for row in summary.to_dict("records"):
            n, stations, neg_model, neg_co, overlap, admissible, joint_pct = expected[row["target"]]
            with self.subTest(target=row["target"]):
                self.assertEqual(
                    (row["n_external"], row["n_stations"], row["n_negative_model_output"],
                     row["n_negative_co"], row["overlap"], row["n_admissible"]),
                    (n, stations, neg_model, neg_co, overlap, admissible),
                )
                self.assertAlmostEqual(row["coverage_model_output_pct"], 100 * (n - neg_model) / n, places=9)
                self.assertAlmostEqual(row["coverage_joint_rules_pct"], joint_pct, places=9)

        self.assertEqual(len(details), 14)
        self.assertEqual(details.groupby("target").size().to_dict(), {"PM2.5": 7, "PM10": 7})
        expected_keys = {
            ("BJU", "2023-12-19", 6), ("SAG", "2023-11-29", 4),
            ("SAG", "2023-11-29", 5), ("UIZ", "2023-12-27", 1),
            ("UIZ", "2023-12-27", 3), ("UIZ", "2023-12-27", 4),
            ("UIZ", "2023-12-27", 6),
        }
        for target, rows in details.groupby("target"):
            actual = set(zip(rows.station_code, rows.fecha, rows.hora_original))
            self.assertEqual(actual, expected_keys, target)
        self.assertEqual(int((details["estimated"] < 0).sum()), 0)

        stored_path = RESULTS / "cobertura_abstenciones_externas_2023.csv"
        stored = pd.read_csv(stored_path).set_index("target")
        for row in summary.to_dict("records"):
            for column in ("n_external", "n_negative_model_output", "n_negative_co", "overlap", "n_admissible"):
                self.assertEqual(int(stored.loc[row["target"], column]), row[column])


if __name__ == "__main__":
    unittest.main(verbosity=2)
