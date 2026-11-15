"""Checks for the two-stage experiment controller."""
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

    def test_factorial_conditions_are_the_nine_requested_cells(self):
        conditions = experiment.factorial_conditions()
        self.assertEqual([row["scenario_id"] for row in conditions], list(range(1, 10)))
        self.assertEqual([(row["store_selection"], row["pickup_order"]) for row in conditions],
                         [(store, pickup)
                          for store in ("near_restaurant", "near_customer", "no_restriction")
                          for pickup in ("grocery_first", "food_first", "nearest_first")])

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

            self.assertEqual(len(rows), 18)
            self.assertEqual(list(rows[0]), list(experiment.RESULT_COLUMNS))
            self.assertEqual(list(rows[0])[:4],
                             ["scenario_id", "seed_id", "store_selection", "pickup_order"])
            self.assertEqual(len(experiment.RESULT_COLUMNS), 16)
            self.assertEqual(experiment.RESULT_COLUMNS[-4:], (
                "total_emission_g_co2", "total_emission_g_co", "total_emission_g_nox", "total_emission_g_pm"))
            self.assertTrue(all(rows[0][column] for column in experiment.RESULT_COLUMNS[-4:]))
            self.assertEqual(rows[0]["scenario_id"], "1")
            self.assertEqual(rows[0]["seed_id"], "1")
            self.assertEqual(rows[-1]["scenario_id"], "9")
            self.assertEqual(rows[-1]["seed_id"], "18")
            seed_ids = [run["seed_id"] for run in metadata["runs"]]
            seeds = [run["seed"] for run in metadata["runs"]]
            self.assertEqual(seed_ids, list(range(1, 19)))
            self.assertEqual(seeds, list(range(1, 19)))
            self.assertEqual(seed_ids, seeds)
            self.assertTrue(metadata["seed_id_equals_random_seed"])
            self.assertTrue(metadata["unique_seed_per_run"])
            self.assertEqual([config.seed for config in FakeModel.configs],
                             list(range(1, 19)))
            self.assertTrue(all(isinstance(run["scenario_id"], int)
                                and isinstance(run["seed_id"], int)
                                and isinstance(run["seed"], int)
                                for run in metadata["runs"]))
            self.assertEqual({config.delivery_mode for config in FakeModel.configs},
                             {"integrated"})
            self.assertEqual({config.store_selection for config in FakeModel.configs},
                             {"nearest_customer", "nearest_restaurant", "uniform"})
            self.assertEqual({config.grocery_order_timing for config in FakeModel.configs},
                             {"immediate"})
            self.assertEqual(metadata["conditions"], experiment.factorial_conditions())
            self.assertEqual(metadata["model_parameters"]["matching_timeout_minutes"], 8)
            self.assertEqual(metadata["fixed_parameters"]["num_drivers"], 25)
            self.assertEqual(metadata["model_parameters"]["emission_factors_g_per_km"],
                             {"co2": "42", "co": "0.834", "nox": "0.033", "pm": "0.0035"})
            self.assertEqual(self.progress.update.call_count, 18)

    def test_comparison_uses_selected_rules_and_fresh_independent_seeds(self):
        with TemporaryDirectory() as temporary:
            root = Path(temporary)
            stage_one = experiment.run(args_for(root / "stage_one"))
            metadata_path = stage_one / "metadata.json"
            output = root / "comparison"
            with self.assertRaisesRegex(ValueError, "scenario ID was not found"):
                experiment.run_comparison(args_for(output, stage_one_metadata=metadata_path,
                                                   scenario_id=10))
            self.assertFalse(output.exists())
            experiment.run_comparison(args_for(output, stage_one_metadata=metadata_path,
                                               scenario_id=6))
            with (output / "experiment_results.csv").open(newline="", encoding="utf-8") as handle:
                rows = list(csv.DictReader(handle))
            metadata = json.loads((output / "metadata.json").read_text(encoding="utf-8"))
            self.assertEqual(list(rows[0]), ["scenario_id", "seed_id", "delivery_mode",
                                             *experiment.DEPENDENT_VARIABLES])
            self.assertEqual(len(rows[0]), 15)
            self.assertEqual([row["delivery_mode"] for row in rows],
                             ["separated", "separated", "integrated", "integrated"])
            self.assertEqual([row["seed_id"] for row in rows], ["19", "20", "21", "22"])
            self.assertEqual(metadata["stage_one_selection"]["scenario_id"], 6)
            self.assertEqual(metadata["seed_start"], 19)
            self.assertEqual(metadata["model_parameters"], experiment.MODEL_PARAMETERS)
            self.assertEqual([config.p_integration for config in FakeModel.configs[-4:]],
                             [0.0, 0.0, 1.0, 1.0])
            for config in FakeModel.configs[-4:]:
                self.assertEqual(config.num_drivers, 25)
                self.assertEqual(config.store_selection, "nearest_customer")
                self.assertEqual(config.pickup_order, "nearest_first")
                self.assertEqual(config.grocery_order_timing, "immediate")

            previous = json.loads(metadata_path.read_text(encoding="utf-8"))
            previous["model_parameters"]["matching_timeout_minutes"] = 23
            metadata_path.write_text(json.dumps(previous), encoding="utf-8")
            old_comparison = root / "outdated_comparison"
            with self.assertRaisesRegex(ValueError, "Stage 1 must use the current"):
                experiment.run_comparison(args_for(old_comparison, stage_one_metadata=metadata_path,
                                                   scenario_id=6))
            self.assertFalse(old_comparison.exists())

    def test_invalid_replication_fails_before_writing(self):
        for overrides, message in (({"replications": 0}, "At least one"),):
            with self.subTest(overrides=overrides), TemporaryDirectory() as temporary:
                output = Path(temporary) / "invalid"
                with self.assertRaisesRegex(ValueError, message):
                    experiment.run(args_for(output, **overrides))
                self.assertFalse(output.exists())


if __name__ == "__main__":
    unittest.main()
