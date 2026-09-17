"""Behavioral checks for shared exogenous days and paired output."""

from __future__ import annotations

import csv
import json
import tempfile
import unittest
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

from src.simulation_engine import (IntegratedDeliveryModel, SimulationConfig,
                                   build_experiment_scenario)
from src.simulation_experiments import main
from src.simulation_visualizer import GridVisualizer


class SharedScenarioTests(unittest.TestCase):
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
        scenario = build_experiment_scenario(42)
        with tempfile.TemporaryDirectory() as temporary:
            model = IntegratedDeliveryModel(SimulationConfig(0.5, seed=42), scenario=scenario)
            visualizer = GridVisualizer(model, output_dir=Path(temporary) / "view")
            try:
                visualizer._step_once()
                visualizer._reset()
                self.assertIs(visualizer.model.experiment_scenario, scenario)
                self.assertEqual(visualizer.model.tick_counter, 0)
                self.assertEqual(visualizer.model._metadata()["experiment_scenario"]["sha256"],
                                 scenario.sha256)
            finally:
                plt.close(visualizer.figure)


if __name__ == "__main__":
    unittest.main()
