"""Behavioral checks for shared exogenous days and paired output."""

from __future__ import annotations

import csv
import json
import tempfile
import unittest
from dataclasses import replace
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

from src.simulation_engine import (IntegratedDeliveryModel, SimulationConfig,
                                   build_experiment_scenario)
from src.simulation_experiments import METRICS, _read_count_values, main
from src.simulation_visualizer import GridVisualizer


class SharedScenarioTests(unittest.TestCase):
    def test_factorial_scenarios_preserve_merchants_and_validate_dimensions(self):
        small = build_experiment_scenario(42, daily_customers=24, num_drivers=2)
        large = build_experiment_scenario(42, daily_customers=48, num_drivers=4)
        same_demand = build_experiment_scenario(42, daily_customers=24, num_drivers=4)
        self.assertEqual(small.restaurant_positions, large.restaurant_positions)
        self.assertEqual(small.store_positions, large.store_positions)
        self.assertEqual(small.driver_positions, large.driver_positions[:2])
        self.assertEqual(small.orders, same_demand.orders)
        self.assertEqual(small.demand_schedule, same_demand.demand_schedule)
        self.assertEqual(sum(large.demand_schedule), 48)
        self.assertEqual(len(large.orders), 48)
        self.assertTrue(all(sorted(p) == list(range(4)) for p in large.driver_permutations))
        config = SimulationConfig(0.5, seed=42, daily_customers=24, num_drivers=2)
        for mismatch in (replace(config, daily_customers=48), replace(config, num_drivers=4)):
            with self.assertRaises(ValueError):
                IntegratedDeliveryModel(mismatch, scenario=small)
        model = IntegratedDeliveryModel(config, scenario=small)
        self.assertEqual(model.run()["generated_orders"], 24)
        self.assertEqual(len(model.drivers), 2)
        self.assertEqual(model._metadata()["baseline"]["daily_customers"], 24)
        self.assertEqual(model._metadata()["config"]["num_drivers"], 2)

    def test_count_validation_and_reference_inclusion(self):
        self.assertEqual(_read_count_values(300, "240,240,360", True, "demand"), [240, 300, 360])
        self.assertEqual(_read_count_values(300, "invalid", False, "demand"), [300])
        for value in (0, -1, 1.5, True):
            for field in ("daily_customers", "num_drivers"):
                with self.subTest(field=field, value=value), self.assertRaises(ValueError):
                    SimulationConfig(0.5, **{field: value})
        for grid in ("0,300", "-1", "2.5", "", "3,", "nan"):
            with self.subTest(grid=grid), self.assertRaises(ValueError):
                _read_count_values(300, grid, True, "demand")

    def test_factorial_controller_pairs_only_within_each_cell(self):
        with tempfile.TemporaryDirectory() as temporary:
            destination = Path(temporary) / "factorial"
            main(["--p-integrated", "0.5", "--replications", "2", "--sensitivity",
                  "--daily-customers", "12", "--num-drivers", "1", "--p-values", "0,1,1",
                  "--demand-values", "12,24", "--driver-values", "1,2", "--summary-only",
                  "--output-dir", str(destination)])
            def rows(name):
                with (destination / name).open(newline="", encoding="utf-8") as handle:
                    return list(csv.DictReader(handle))
            runs = rows("run_summaries.csv")
            pairs = rows("paired_differences.csv")
            statistics = rows("paired_statistics.csv")
            manifest = json.loads((destination / "manifest.json").read_text(encoding="utf-8"))
            self.assertEqual(len(runs), 24)
            self.assertEqual(len(pairs), 16)
            self.assertEqual(len(statistics), 8 * len(METRICS))
            self.assertEqual(manifest["model_runs"], 24)
            self.assertEqual(manifest["scenario_count"], 8)
            self.assertEqual(len({r["path"] for r in manifest["scenario_records"]}), 8)
            indexed = {(r["daily_customers"], r["num_drivers"], r["replication"], r["p_integration"]): r
                       for r in runs}
            self.assertTrue(all(r["generated_orders"] == r["daily_customers"] for r in runs))
            self.assertTrue(all(int(r["observed_pairs"]) <= 2 for r in statistics))
            for pair in pairs:
                key = (pair["daily_customers"], pair["num_drivers"], pair["replication"])
                baseline = indexed[(*key, "0.0")]
                treatment = indexed[(*key, pair["p_integration"])]
                self.assertEqual(baseline["scenario_sha256"], treatment["scenario_sha256"])
                self.assertAlmostEqual(float(pair["delta_completion_rate"]),
                                       float(treatment["completion_rate"]) - float(baseline["completion_rate"]))
            self.assertEqual(sum(r["primary_comparison"] == "True" for r in pairs), 2)

    def test_food_inputs_and_driver_order_are_shared_across_policies(self):
        scenario = build_experiment_scenario(42)
        self.assertEqual(scenario.sha256, build_experiment_scenario(42).sha256)
        baseline = IntegratedDeliveryModel(SimulationConfig(0, seed=42), scenario=scenario)
        integrated = IntegratedDeliveryModel(SimulationConfig(1, seed=42), scenario=scenario)
        self.assertEqual(baseline.demand_schedule, integrated.demand_schedule)
        self.assertEqual([a.pos for a in baseline.drivers], [a.pos for a in integrated.drivers])
        for _ in range(120):
            baseline.step()
            integrated.step()
            self.assertEqual(baseline.last_driver_activation_order,
                             integrated.last_driver_activation_order)
        self.assertGreater(len(baseline.orders), 0)
        for order_id in baseline.orders:
            before = baseline.orders[order_id]
            after = integrated.orders[order_id]
            self.assertEqual(before.created_tick, after.created_tick)
            self.assertEqual(before.customer_pos, after.customer_pos)
            self.assertEqual(before.food.merchant_id, after.food.merchant_id)
            self.assertEqual(before.food.preparation_duration, after.food.preparation_duration)
            self.assertEqual(before.food.item_value, after.food.item_value)
            self.assertIsNone(before.grocery)
            self.assertIsNotNone(after.grocery)
        self.assertEqual(baseline._metadata()["experiment_scenario"]["sha256"], scenario.sha256)
        self.assertEqual(baseline._metadata()["schema_version"], 3)

    def test_controller_exports_paired_differences_and_interval(self):
        with tempfile.TemporaryDirectory() as temporary:
            output_dir = Path(temporary) / "experiment"
            main(["--p-integrated", "0.5", "--replications", "2", "--seed-start", "42",
                  "--summary-only", "--output-dir", str(output_dir)])
            with (output_dir / "run_summaries.csv").open(newline="", encoding="utf-8") as handle:
                runs = list(csv.DictReader(handle))
            with (output_dir / "paired_differences.csv").open(newline="", encoding="utf-8") as handle:
                pairs = list(csv.DictReader(handle))
            with (output_dir / "paired_statistics.csv").open(newline="", encoding="utf-8") as handle:
                statistics = list(csv.DictReader(handle))
            manifest = json.loads((output_dir / "manifest.json").read_text(encoding="utf-8"))
            self.assertEqual(len(runs), 4)
            self.assertEqual(len(pairs), 2)
            self.assertEqual(len(manifest["scenario_records"]), 2)
            self.assertTrue(all(row["generated_orders"] == "300" for row in runs))
            self.assertTrue(all(row["integrated_orders"] == "0" for row in runs
                                if row["p_integration"] == "0.0"))
            self.assertTrue(all(abs(float(row["delta_completion_rate"]) -
                                    (float(row["integrated_completion_rate"]) -
                                     float(row["baseline_completion_rate"]))) < 1e-12
                                for row in pairs))
            completion = next(row for row in statistics if row["metric"] == "completion_rate")
            self.assertEqual(completion["observed_pairs"], "2")
            self.assertNotEqual(completion["ci95_lower"], "")

    def test_visualizer_reset_reuses_shared_scenario(self):
        scenario = build_experiment_scenario(42, daily_customers=24, num_drivers=2)
        with tempfile.TemporaryDirectory() as temporary:
            model = IntegratedDeliveryModel(SimulationConfig(0.5, seed=42, daily_customers=24, num_drivers=2),
                                            scenario=scenario)
            visualizer = GridVisualizer(model, output_dir=Path(temporary) / "view")
            try:
                visualizer._step_once()
                visualizer._reset()
                self.assertIs(visualizer.model.experiment_scenario, scenario)
                self.assertEqual(visualizer.model.tick_counter, 0)
                self.assertEqual(len(visualizer.model.drivers), 2)
                self.assertEqual(sum(visualizer.model.demand_schedule), 24)
                self.assertEqual(visualizer.model._metadata()["experiment_scenario"]["sha256"],
                                 scenario.sha256)
            finally:
                plt.close(visualizer.figure)


if __name__ == "__main__":
    unittest.main()
