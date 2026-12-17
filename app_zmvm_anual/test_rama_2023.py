"""Focused tests for the isolated RAMA 2023 and frozen-model integration."""
from __future__ import annotations

import sys
import unittest
from pathlib import Path
from unittest.mock import patch

APP_DIR = Path(__file__).resolve().parent
sys.path.insert(0, str(APP_DIR))

from rama_2023 import GAS_COLUMNS, POLLUTANTS, TARGETS, Rama2023  # noqa: E402
from server import Handler  # noqa: E402


class TestRama2023Integration(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.service = Rama2023()

    def test_catalog_has_six_contaminants_and_32_backed_stations(self):
        catalog = self.service.catalog()
        self.assertEqual(len(catalog["stations"]), 32)
        self.assertEqual({item["code"] for item in catalog["pollutants"]}, set(POLLUTANTS))
        self.assertTrue(all(item["lat"] and item["lon"] for item in catalog["stations"]))
        self.assertTrue(all(set(station["available"]) == set(POLLUTANTS) for station in catalog["stations"]))

    def test_annual_availability_matches_catalog_and_month_denominators(self):
        catalog = self.service.catalog()
        by_code = {item["code"]: item for item in catalog["pollutants"]}
        for pollutant in POLLUTANTS:
            with self.subTest(pollutant=pollutant):
                year = self.service.availability(pollutant, "year")
                self.assertEqual(year["recorded_count"], by_code[pollutant]["observed_count"])
                self.assertEqual(year["expected_count"], by_code[pollutant]["expected_count"])
                self.assertEqual(year["recorded_count"] + year["missing_count"], year["expected_count"])
                self.assertEqual(year["station_count"], 32)
                self.assertIn("no mide soporte geométrico", year["spatial_scope"].lower())
        month = self.service.availability("PM2.5", "2023-07")
        self.assertEqual(month["expected_count"], 32 * 31 * 24)
        self.assertEqual(len(month["stations"]), 32)
        for station in month["stations"]:
            self.assertEqual(station["recorded_count"] + station["missing_count"], station["expected_count"])
            self.assertEqual(station["nonnegative_count"] + station["negative_count"], station["recorded_count"])

    def test_annual_availability_rejects_out_of_domain_periods(self):
        for period in ("2022-07", "2023-13", "2023-07-01_2023-07-07", "day"):
            with self.subTest(period=period), self.assertRaises(ValueError):
                self.service.availability("O3", period)

    def test_fixed_rama_percentile_levels_match_data_and_have_no_missing_class(self):
        catalog = {item["code"]: item for item in self.service.catalog()["pollutants"]}
        for pollutant, meta in POLLUTANTS.items():
            with self.subTest(pollutant=pollutant):
                values = self.service.frame[meta["column"]].dropna()
                values = values[values >= 0]
                quantiles = values.quantile([0.3333, 0.6667], interpolation="linear")
                levels = catalog[pollutant]["concentration_levels"]
                self.assertEqual(levels["n"], len(values))
                self.assertEqual(levels["unit"], meta["unit"])
                self.assertAlmostEqual(levels["p33_33"], quantiles.loc[0.3333])
                self.assertAlmostEqual(levels["p66_67"], quantiles.loc[0.6667])
                self.assertIsNone(self.service.concentration_level(pollutant, None))
                self.assertIsNone(self.service.concentration_level(pollutant, -0.01))
                self.assertEqual(self.service.concentration_level(pollutant, levels["p33_33"])["level"], "low")
                self.assertEqual(self.service.concentration_level(pollutant, levels["p33_33"] + 1e-12)["level"], "medium")
                self.assertEqual(self.service.concentration_level(pollutant, levels["p66_67"])["level"], "medium")
                self.assertEqual(self.service.concentration_level(pollutant, levels["p66_67"] + 1e-12)["level"], "high")

    def test_map_classification_matches_api_levels(self):
        row = self.service.frame.loc[self.service.frame["PM25_ug_m3"].ge(0)].iloc[0]
        date_text = row["fecha"].date().isoformat()
        hour = int(row["hora_original"])
        mapped = self.service.map_points("PM2.5", date_text, hour, lambda *_: [])
        point = next(p for p in mapped["points"] if p["station"] == row["station_code"])
        self.assertEqual(point["observed_level"], self.service.concentration_level("PM2.5", point["observed"]))
        result = self.service.hybrid_estimate("PM2.5", str(row["station_code"]), date_text, hour)
        self.assertEqual(point["estimate"], result["estimate"])
        api_result = Handler.hybrid_result(self.service, {"target": "PM2.5", "station": str(row["station_code"]), "date": date_text, "hora_original": hour})
        self.assertEqual(api_result["estimate"], point["estimate"])
        self.assertEqual(api_result["estimate_level"], point["estimate_level"])
        self.assertEqual(point["estimate_level"], self.service.concentration_level("PM2.5", result["estimate"]))

    def test_day_month_year_series_preserve_hour_labels_and_gaps(self):
        day = self.service.series("O3", "AJM", "day", "2023-01-01")
        month = self.service.series("PM2.5", "AJM", "month", "2023-03-14")
        year = self.service.series("PM10", "AJM", "year", "2023-08-20")
        self.assertEqual(day["expected_count"], 24)
        self.assertEqual([p["hora_original"] for p in day["points"]], list(range(1, 25)))
        self.assertEqual(month["expected_count"], 31 * 24)
        self.assertEqual(year["expected_count"], 8760)
        self.assertEqual(year["points"][0]["date"], "2023-01-01")
        self.assertEqual(year["points"][-1]["date"], "2023-12-31")
        self.assertEqual(year["missing_count"], year["expected_count"] - year["observed_count"])

    def test_all_six_pollutants_support_day_month_and_year_queries(self):
        periods = {"day": (24, "2023-07-06"), "month": (744, "2023-07-06"), "year": (8760, "2023-07-06")}
        for pollutant in POLLUTANTS:
            for period, (expected, selected_date) in periods.items():
                with self.subTest(pollutant=pollutant, period=period):
                    result = self.service.series(pollutant, "AJM", period, selected_date)
                    self.assertEqual(result["expected_count"], expected)
                    self.assertEqual(result["observed_count"] + result["missing_count"], expected)
                    self.assertEqual(result["points"][0]["hora_original"], 1)
                    self.assertEqual(result["points"][-1]["hora_original"], 24)

    def test_analysis_reports_pairwise_n_and_limited_scatter_samples(self):
        result = self.service.analysis("ALL", "month", "2023-07-06", "O3", "PM2.5")
        self.assertEqual(result["source"], "RAMA 2023")
        self.assertEqual(result["rows_in_filter"], 32 * 31 * 24)
        self.assertEqual(result["scatter"]["n_complete"], result["pair_counts"]["O3"]["PM2.5"])
        self.assertLessEqual(result["scatter"]["n_displayed"], 1500)
        self.assertIn("O3", result["pearson"])
        self.assertIn("PM10", result["spearman"])
        self.assertEqual(result["pair_counts"]["O3"]["PM2.5"], result["scatter"]["n_complete"])

    def test_estimator_receives_only_four_gases_and_matches_frozen_adapter(self):
        target = "PM2.5"
        supported = self.service.support_by_target[target]
        data = self.service.frame.loc[
            self.service.frame["station_code"].isin(supported)
            & self.service.frame[[*GAS_COLUMNS, "PM25_ug_m3"]].notna().all(axis=1)
        ]
        picked = None
        direct = None
        for _, row in data.head(150).iterrows():
            gases = {column: float(row[column]) for column in GAS_COLUMNS}
            try:
                direct = self.service.adapter.estimate(
                    target, str(row["station_code"]), row["fecha"].date().isoformat(),
                    int(row["hora_original"]), gases,
                )
            except ValueError:
                continue
            picked = row
            break
        self.assertIsNotNone(picked, "Debe haber un caso completo con salida no negativa.")
        self.assertIsNotNone(direct)
        expected_gases = {column: float(picked[column]) for column in GAS_COLUMNS}
        original = self.service.adapter.estimate
        with patch.object(self.service.adapter, "estimate", wraps=original) as guarded:
            result = self.service.estimate(
                target, str(picked["station_code"]), picked["fecha"].date().isoformat(),
                int(picked["hora_original"]),
            )
        self.assertEqual(result["status"], "estimated")
        self.assertAlmostEqual(result["estimate"], direct["value"], places=10)
        self.assertAlmostEqual(result["observed"], float(picked["PM25_ug_m3"]), places=10)
        self.assertEqual(guarded.call_args.args[-1], expected_gases)
        self.assertEqual(set(guarded.call_args.args[-1]), set(GAS_COLUMNS))
        self.assertNotIn("PM25_ug_m3", guarded.call_args.args[-1])

    def test_missing_gases_unsupported_station_and_negative_output_abstain(self):
        target = "PM2.5"
        supported = self.service.support_by_target[target]
        missing = self.service.frame.loc[
            self.service.frame["station_code"].isin(supported)
            & self.service.frame[list(GAS_COLUMNS)].isna().any(axis=1)
        ].iloc[0]
        absent = self.service.estimate(
            target, str(missing["station_code"]), missing["fecha"].date().isoformat(),
            int(missing["hora_original"]),
        )
        self.assertEqual(absent["status"], "abstained")
        self.assertIsNone(absent["estimate"])
        unsupported_station = sorted(self.service.station_codes - supported)[0]
        unsupported = self.service.estimate(target, unsupported_station, "2023-01-01", 1)
        self.assertEqual(unsupported["status"], "abstained")
        self.assertIn("no cuenta con validación", unsupported["reason"])
        with patch.object(self.service.adapter, "estimate", side_effect=ValueError("Model returned an invalid or negative value; abstain without clipping.")):
            negative = self.service.estimate(target, "AJM", "2023-01-01", 1)
        self.assertEqual(negative["status"], "abstained")
        self.assertIsNone(negative["estimate"])
        self.assertIn("negativa", negative["reason"])
        self.assertIn("estimación", negative["reason"])

    def test_negative_co_at_bju_is_rejected_from_real_rama_row(self):
        row = self.service.frame.loc[
            self.service.frame["station_code"].eq("BJU")
            & self.service.frame["fecha"].eq("2023-12-19")
            & self.service.frame["hora_original"].eq(6)
        ]
        self.assertEqual(len(row), 1)
        self.assertEqual(float(row.iloc[0]["CO_ppm"]), -0.01)
        for target in ("PM2.5", "PM10"):
            with self.subTest(target=target), patch.object(self.service.adapter, "estimate") as estimator:
                result = self.service.estimate(target, "BJU", "2023-12-19", 6)
                estimator.assert_not_called()
                self.assertEqual(result["status"], "abstained")
                self.assertIsNone(result["estimate"])
                self.assertEqual(result["inputs"]["values"]["CO_ppm"], -0.01)
                self.assertIn("CO", result["reason"])
                self.assertIn("negativa", result["reason"])

    def test_hybrid_map_matches_hybrid_api_and_uses_polygon_membership(self):
        target = "PM2.5"
        supported = set().union(*(set(rows) for rows in self.service.hybrid_policy[target]["method_admission_station_codes"].values()))
        candidates = self.service.frame.loc[
            self.service.frame["station_code"].isin(supported)
            & self.service.frame["PM25_ug_m3"].notna()
        ].head(400)
        picked = None
        for _, row in candidates.iterrows():
            direct = self.service.hybrid_estimate(target, str(row["station_code"]), row["fecha"].date().isoformat(), int(row["hora_original"]))
            if direct["status"] == "estimated":
                picked = row, direct
                break
        self.assertIsNotNone(picked, "Debe haber al menos una estimación geográfica admisible.")
        row, direct = picked
        memberships = []
        def polygon_lookup(lat, lon):
            memberships.append((lat, lon))
            return [{"id": "09002", "name": "Azcapotzalco"}]
        mapped = self.service.map_points(target, row["fecha"].date().isoformat(), int(row["hora_original"]), polygon_lookup)
        self.assertEqual(mapped["station_count"], 32)
        self.assertEqual(len(memberships), 32)
        point = next(point for point in mapped["points"] if point["station"] == row["station_code"])
        self.assertEqual(point["status"], "estimated")
        self.assertEqual(point["method"], "hybrid_no_weather_v1")
        self.assertEqual(point["method_used"], direct["method"])
        self.assertAlmostEqual(point["estimate"], direct["estimate"], places=10)
        self.assertAlmostEqual(point["observed"], direct["observed"], places=10)
        self.assertEqual(point["inputs"], direct["inputs"]["values"])
        self.assertEqual(point["municipalities"], [{"id": "09002", "name": "Azcapotzalco"}])
        self.assertEqual(point["model_metrics"]["policy"], "peer_IDW_gas4")

    def test_station_map_distinguishes_missing_and_particle_abstentions(self):
        missing = self.service.frame.loc[self.service.frame["O3_ppm"].isna()].iloc[0]
        observed_map = self.service.map_points("O3", missing["fecha"].date().isoformat(), int(missing["hora_original"]), lambda *_: [])
        absent = next(p for p in observed_map["points"] if p["station"] == missing["station_code"])
        self.assertEqual(absent["status"], "missing")
        bju = self.service.map_points("PM2.5", "2023-12-19", 6, lambda *_: [])
        point = next(p for p in bju["points"] if p["station"] == "BJU")
        self.assertEqual(point["status"], "estimated")
        self.assertEqual(point["method_used"], "idw_pm_direct_p2_k5")
        self.assertEqual(point["inputs"]["CO_ppm"], -0.01)
        self.assertEqual(self.service.estimate("PM2.5", "BJU", "2023-12-19", 6)["status"], "abstained")
        co_map = self.service.map_points("CO", "2023-12-19", 6, lambda *_: [])
        co_point = next(p for p in co_map["points"] if p["station"] == "BJU")
        self.assertEqual(co_point["status"], "quality_flag")
        self.assertEqual(co_point["observed"], -0.01)

    def test_queries_are_limited_to_2023_and_original_hour_domain(self):
        with self.assertRaises(ValueError):
            self.service.series("O3", "AJM", "day", "2024-01-01")
        with self.assertRaises(ValueError):
            self.service.estimate("PM10", "AJM", "2023-01-01", 0)

    def test_hybrid_uses_only_selected_model_inputs_and_never_pmco(self):
        for target, methods in self.service.hybrid_models.items():
            for method, bundle in methods.items():
                with self.subTest(target=target, method=method):
                    features = set(bundle["features"])
                    self.assertNotIn(TARGETS[target], features)
                    self.assertNotIn("PMCO_ug_m3", features)
                    self.assertIn("lat", features)
                    self.assertIn("lon", features)

    def test_hybrid_policy_is_frozen_from_2022_and_weather_is_not_deployed(self):
        for target, policy in self.service.hybrid_policy.items():
            with self.subTest(target=target):
                self.assertFalse(policy["external_2023_used_for_selection"])
                self.assertFalse(policy["external_2023_blind_independence"])
                self.assertIn("no es ciego", policy["external_2023_note"])
                self.assertNotIn("weather", policy["selected_policy"])
                self.assertGreaterEqual(policy["min_validation_rows_per_method_station"], 500)
                self.assertIn("idw_pm_direct_p2_k5", policy["candidate_order"])

    def test_hybrid_saved_metrics_and_missing_availability_are_distinct(self):
        hybrid = self.service.evaluation()["hybrid"]
        expected = {
            "PM2.5": (12701, 4.2294655497, 77750, 103244, 32335, 177076),
            "PM10": (11331, 8.0189736168, 84127, 118695, 41208, 161625),
        }
        for target, values in expected.items():
            with self.subTest(target=target):
                policy = self.service.hybrid_policy[target]["selected_policy"]
                validation = next(row for row in hybrid["validation_2022"]
                                  if row["target"] == target and row["policy"] == policy
                                  and row["scope"] == "temporal_seen_station")
                external = next(row for row in hybrid["external_2023_once"]
                                if row["target"] == target and row["policy"] == policy
                                and row["scope"] == "RAMA 2023 one-time external diagnostic")
                missing = next(row for row in hybrid["missing_2023_availability"]
                               if row["target"] == target and row["policy"] == policy)
                self.assertEqual(validation["n"], values[0])
                self.assertAlmostEqual(validation["mae"], values[1], places=8)
                self.assertEqual((external["n"], external["observed_denominator"]), values[2:4])
                self.assertEqual((missing["hybrid_supported_missing"], missing["target_missing_denominator"]), values[4:])
                self.assertIn("availability only", missing["scope"])

    def test_forward_temporal_tests_are_separated_from_selection_and_not_blind(self):
        rows = self.service.evaluation()["hybrid"]["forward_temporal_2022"]
        tests = [row for row in rows if row["stage"] == "forward_test_after_selection"]
        self.assertEqual(len(tests), 4)
        self.assertTrue(all(str(row["not_used_for_fold_selection"]).lower() == "true" for row in tests))
        self.assertTrue(all(str(row["project_wide_blind"]).lower() == "false" for row in tests))
        pm25_jun = next(row for row in tests if row["target"] == "PM2.5" and row["fold"] == "forward_apr_may_to_jun_jul")
        self.assertEqual(pm25_jun["n"], 12317)
        self.assertAlmostEqual(pm25_jun["mae"], 4.417114, places=5)
        pm10_aug = next(row for row in tests if row["target"] == "PM10" and row["fold"] == "forward_jun_jul_to_aug_oct")
        self.assertEqual(pm10_aug["selected_policy"], "peer_IDW_gas4")
        self.assertEqual(pm10_aug["n"], 12786)

    def test_unadmitted_station_abstains_from_hybrid(self):
        target = "PM2.5"
        admitted = set().union(*(set(rows) for rows in self.service.hybrid_policy[target]["method_admission_station_codes"].values()))
        station = sorted(self.service.station_codes - admitted)[0]
        result = self.service.hybrid_estimate(target, station, "2023-07-06", 10)
        self.assertEqual(result["status"], "abstained")
        self.assertIsNone(result["estimate"])
        self.assertIn("soporte", result["reason"])


if __name__ == "__main__":
    unittest.main(verbosity=2)
