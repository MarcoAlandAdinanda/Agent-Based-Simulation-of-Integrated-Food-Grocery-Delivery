"""Checks for the unified factorial experiment controller."""

from __future__ import annotations

import csv
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
import unittest
from unittest.mock import patch

from src import simulation_experiments as experiment


class FakeModel:
    configs = []

    def __init__(self, config, scenario=None):
        self.config = config
        self.scenario = scenario
        self.__class__.configs.append(config)

    def run(self):
        base = (self.config.daily_customers + self.config.num_drivers
                + self.config.num_restaurants + self.config.seed)
        integrated = 100 if self.config.p_integration else 0
        values = {metric: base + integrated for metric in experiment.EXPERIMENT_METRICS}
        if not self.config.p_integration:
            values["store_handover_time_minutes"] = None
            values["store_total_revenue_rp"] = None
        return {"generated_orders": 1, **values}


def args_for(output_dir: Path, **overrides):
    values = {
        "replications": 2,
        "seed_start": 10,
        "demand_csv": experiment.DEFAULT_DEMAND_CSV,
        "output_dir": output_dir,
    }
    values.update(overrides)
    return SimpleNamespace(**values)


class ExperimentControllerTests(unittest.TestCase):
    def setUp(self):
        FakeModel.configs = []
        self.progress_patch = patch.object(experiment, "tqdm")
        self.progress_factory = self.progress_patch.start()
        self.addCleanup(self.progress_patch.stop)
        self.progress = self.progress_factory.return_value.__enter__.return_value
        self.patches = [
            patch.object(experiment, "IntegratedDeliveryModel", FakeModel),
            patch.object(experiment, "build_experiment_scenario", return_value=object()),
        ]
        for mocked in self.patches:
            mocked.start()
            self.addCleanup(mocked.stop)

    def test_factorial_conditions_have_81_scenarios_and_27_baselines(self):
        conditions = experiment._factorial_conditions()
        baselines = experiment._food_only_conditions(conditions)

        self.assertEqual(len(conditions), 81)
        self.assertEqual(len(baselines), 27)
        self.assertEqual(len({row["condition_id"] for row in conditions}), 81)
        self.assertEqual(len({row["baseline_id"] for row in conditions}), 27)
        self.assertEqual({row["num_stores"] for row in conditions}, {11, 15, 19})
        for baseline_id in {row["baseline_id"] for row in conditions}:
            self.assertEqual(sum(row["baseline_id"] == baseline_id for row in conditions), 3)

    def test_unified_run_exports_two_wide_and_18_paired_tables(self):
        with TemporaryDirectory() as temporary:
            output_dir = Path(temporary) / "experiment"
            experiment.run(args_for(output_dir))

            expected_files = {"food-only_results.csv", "integration_results.csv"}
            expected_files.update(
                f"paired_results_{metric}.csv" for metric in experiment.EXPERIMENT_METRICS)
            self.assertEqual({path.name for path in output_dir.iterdir()}, expected_files)
            self.assertEqual(len(expected_files), 20)

            with (output_dir / "food-only_results.csv").open(
                    newline="", encoding="utf-8") as handle:
                food_only = list(csv.DictReader(handle))
            with (output_dir / "integration_results.csv").open(
                    newline="", encoding="utf-8") as handle:
                integrated = list(csv.DictReader(handle))
            lead_path = output_dir / "paired_results_customer_lead_time_minutes.csv"
            with lead_path.open(newline="", encoding="utf-8") as handle:
                paired = list(csv.DictReader(handle))
            store_path = output_dir / "paired_results_store_total_revenue_rp.csv"
            with store_path.open(newline="", encoding="utf-8") as handle:
                store_paired = list(csv.DictReader(handle))

            self.assertEqual(len(FakeModel.configs), 216)  # (81 + 27) x 2 seeds
            self.assertEqual(len(food_only), 162)
            self.assertEqual(len(integrated), 162)
            self.assertEqual(len(paired), 162)
            self.assertEqual(len(store_paired), 162)
            self.assertEqual(self.progress_factory.call_args.kwargs["total"], 216)
            self.assertEqual(self.progress.update.call_count, 216)
            self.assertEqual(list(food_only[0]), list(experiment.RESULT_COLUMNS))
            self.assertEqual(list(integrated[0]), list(experiment.RESULT_COLUMNS))
            self.assertEqual(list(paired[0]), list(experiment.PAIRED_COLUMNS))

            self.assertEqual(food_only[0]["scenario_id"], "R01_S001")
            self.assertEqual(integrated[-1]["scenario_id"], "R02_S081")
            repeated = food_only[:3]
            self.assertEqual({row["num_stores"] for row in repeated}, {"11", "15", "19"})
            self.assertEqual(
                len({row["customer_lead_time_minutes"] for row in repeated}), 1)
            self.assertTrue(all(float(row["difference"]) == 100 for row in paired))
            self.assertTrue(all(row["food_only"] == "" and row["difference"] == ""
                                for row in store_paired))
            self.assertTrue(all(row["integration"] != "" for row in store_paired))

            self.assertEqual({config.order_priority for config in FakeModel.configs}, {"nearest"})
            self.assertTrue(all(config.store_selection == "nearest_restaurant"
                                for config in FakeModel.configs))

    def test_invalid_replication_and_seed_fail_before_writing(self):
        for overrides, message in (({"replications": 0}, "At least one"),
                                   ({"seed_start": -1}, "nonnegative")):
            with self.subTest(overrides=overrides), TemporaryDirectory() as temporary:
                output_dir = Path(temporary) / "invalid"
                with self.assertRaisesRegex(ValueError, message):
                    experiment.run(args_for(output_dir, **overrides))
                self.assertFalse(output_dir.exists())


if __name__ == "__main__":
    unittest.main()
