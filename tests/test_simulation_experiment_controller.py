"""Checks for the replicated 2 x 2 x 2 experiment controller."""
from __future__ import annotations

import csv
import json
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
        values = {metric: self.config.seed for metric in experiment.DEPENDENT_VARIABLES}
        return {"generated_orders": 1, **values}


def args_for(output_dir: Path, **overrides):
    values = {"replications": 2,
              "demand_csv": experiment.DEFAULT_DEMAND_CSV,
              "output_dir": output_dir}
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

    def test_factorial_conditions_are_the_eight_requested_cells(self):
        conditions = experiment.factorial_conditions()
        self.assertEqual(len(conditions), 8)
        self.assertEqual({row["scenario_id"] for row in conditions},
                         set(range(1, 9)))
        self.assertEqual({row["delivery_mode"] for row in conditions},
                         {"separated", "integrated"})
        self.assertEqual({row["store_preference"] for row in conditions},
                         {"near_customer", "near_restaurant"})
        self.assertEqual({row["grocery_order_timing"] for row in conditions},
                         {"immediate", "delayed"})

    def test_run_exports_exact_schema_and_replication_seeds(self):
        with TemporaryDirectory() as temporary:
            output = Path(temporary) / "experiment"
            experiment.run(args_for(output))
            self.assertEqual({path.name for path in output.iterdir()},
                             {"experiment_results.csv", "metadata.json"})
            with (output / "experiment_results.csv").open(
                    newline="", encoding="utf-8") as handle:
                rows = list(csv.DictReader(handle))
            metadata = json.loads((output / "metadata.json").read_text(encoding="utf-8"))

            self.assertEqual(len(rows), 16)
            self.assertEqual(list(rows[0]), list(experiment.RESULT_COLUMNS))
            self.assertEqual(len(experiment.RESULT_COLUMNS), 14)
            self.assertEqual(experiment.RESULT_COLUMNS[-1], "total_emission_g_co2")
            self.assertNotEqual(rows[0]["total_emission_g_co2"], "")
            self.assertEqual(rows[0]["scenario_id"], "1")
            self.assertEqual(rows[0]["seed_id"], "1")
            self.assertEqual(rows[-1]["scenario_id"], "8")
            self.assertEqual(rows[-1]["seed_id"], "16")
            seed_ids = [run["seed_id"] for run in metadata["runs"]]
            seeds = [run["seed"] for run in metadata["runs"]]
            self.assertEqual(seed_ids, list(range(1, 17)))
            self.assertEqual(seeds, list(range(1, 17)))
            self.assertEqual(seed_ids, seeds)
            self.assertTrue(metadata["seed_id_equals_random_seed"])
            self.assertTrue(metadata["unique_seed_per_run"])
            self.assertEqual([config.seed for config in FakeModel.configs],
                             list(range(1, 17)))
            self.assertTrue(all(isinstance(run["scenario_id"], int)
                                and isinstance(run["seed_id"], int)
                                and isinstance(run["seed"], int)
                                for run in metadata["runs"]))
            self.assertEqual({config.delivery_mode for config in FakeModel.configs},
                             {"separated", "integrated"})
            self.assertEqual({config.store_selection for config in FakeModel.configs},
                             {"nearest_customer", "nearest_restaurant"})
            self.assertEqual({config.grocery_order_timing for config in FakeModel.configs},
                             {"immediate", "delayed"})
            self.assertEqual(self.progress.update.call_count, 16)

    def test_invalid_replication_fails_before_writing(self):
        for overrides, message in (({"replications": 0}, "At least one"),):
            with self.subTest(overrides=overrides), TemporaryDirectory() as temporary:
                output = Path(temporary) / "invalid"
                with self.assertRaisesRegex(ValueError, message):
                    experiment.run(args_for(output, **overrides))
                self.assertFalse(output.exists())


if __name__ == "__main__":
    unittest.main()
