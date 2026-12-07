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
            self.assertEqual(len(experiment.RESULT_COLUMNS), 13)
            self.assertEqual(experiment.RESULT_COLUMNS[-1], "total_emission_g_co2e")
            self.assertTrue(rows[0]["total_emission_g_co2e"])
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
            fixed = metadata["fixed_parameters"]
            self.assertEqual((fixed["daily_customers"], fixed["num_drivers"],
                              fixed["num_restaurants"], fixed["num_stores"]), (300, 30, 50, 50))
            self.assertEqual(metadata["model_parameters"]["delivery_minimum_fee"], "11200")
            self.assertEqual(metadata["model_parameters"]["delivery_fee_per_km"], "2800")
            self.assertEqual(metadata["model_parameters"]["emission_factors_g_per_km"],
                             {"co2e": "83.06"})
            self.assertEqual(self.progress.update.call_count, 18)

    def test_comparison_exports_two_levels_with_50_independent_seeds_each(self):
        with TemporaryDirectory() as temporary:
            root = Path(temporary)
            stage_one = experiment.run(args_for(root / "stage_one", replications=50))
            metadata_path = stage_one / "metadata.json"
            FakeModel.configs = []
            output = experiment.run_comparison(args_for(
                root / "comparison", stage_one_metadata=metadata_path, replications=50))
            with (output / "experiment_results.csv").open(newline="", encoding="utf-8") as handle:
                rows = list(csv.DictReader(handle))
            metadata = json.loads((output / "metadata.json").read_text(encoding="utf-8"))
            self.assertEqual(list(rows[0]), ["scenario_id", "seed_id", "service_configuration",
                                           *experiment.DEPENDENT_VARIABLES])
            self.assertEqual(len(rows[0]), 12)
            self.assertEqual(len(rows), 100)
            self.assertEqual([int(row["seed_id"]) for row in rows], list(range(501, 601)))
            self.assertEqual([run["seed"] for run in metadata["runs"]], list(range(501, 601)))
            self.assertEqual([config.seed for config in FakeModel.configs], list(range(501, 601)))
            expected = [
                ("Integrated_5", "integrated", "nearest_customer", "food_first", 501, 5),
                ("Separated", "separated", "uniform", "grocery_first", 551, None),
            ]
            for index, (level, mode, store, pickup, seed, origin) in enumerate(expected):
                group = rows[index * 50:(index + 1) * 50]
                self.assertEqual({row["scenario_id"] for row in group}, {str(index + 1)})
                self.assertEqual({row["service_configuration"] for row in group}, {level})
                self.assertEqual([int(row["seed_id"]) for row in group], list(range(seed, seed + 50)))
                self.assertEqual(metadata["conditions"][index]["stage_one_scenario_id"], origin)
                for config in FakeModel.configs[index * 50:(index + 1) * 50]:
                    self.assertEqual(config.delivery_mode, mode)
                    self.assertEqual(config.p_integration, float(mode == "integrated"))
                    self.assertEqual(config.store_selection, store)
                    self.assertEqual(config.pickup_order, pickup)
                    self.assertEqual(config.num_drivers, 30)
                    self.assertEqual(config.grocery_order_timing, "immediate")
            self.assertEqual(metadata["seed_start"], 501)
            self.assertEqual(metadata["replications_per_condition"], 50)
            self.assertEqual(metadata["factor_levels"],
                             {"service_configuration": [row[0] for row in expected]})
            self.assertEqual(metadata["model_parameters"], experiment.MODEL_PARAMETERS)
            self.assertEqual(metadata["stage_one_selection"]["conditions"],
                             [experiment.factorial_conditions()[4]])
            self.assertEqual(metadata["dependent_variables"], list(experiment.DEPENDENT_VARIABLES))

    def test_comparison_rejects_incompatible_metadata_before_writing(self):
        with TemporaryDirectory() as temporary:
            root = Path(temporary)
            stage_one = experiment.run(args_for(root / "stage_one"))
            path = stage_one / "metadata.json"
            original = path.read_text(encoding="utf-8")
            for case, message in (("parameters", "Stage 1 must use the current"),
                                  ("selection", "Stage 1 scenario 5 must use"),
                                  ("population", "Stage 1 must use the current fixed"),
                                  ("overlap", "seeds overlap"),
                                  ("design", "completed stage 1")):
                with self.subTest(case=case):
                    metadata = json.loads(original)
                    if case == "parameters":
                        metadata["model_parameters"]["matching_timeout_minutes"] = 23
                    elif case == "population":
                        metadata["fixed_parameters"]["daily_customers"] = 100
                    elif case == "selection":
                        metadata["conditions"][4]["pickup_order"] = "grocery_first"
                    elif case == "overlap":
                        metadata["runs"][0]["seed"] = 502
                    else:
                        metadata["design"] = "other experiment"
                    path.write_text(json.dumps(metadata), encoding="utf-8")
                    output = root / case
                    with self.assertRaisesRegex(ValueError, message):
                        experiment.run_comparison(args_for(output, stage_one_metadata=path))
                    self.assertFalse(output.exists())

    def test_cli_defaults_to_50_replications_in_each_stage(self):
        with patch.object(experiment, "run", return_value=Path("stage1")) as stage_one:
            experiment.main([])
            self.assertEqual(stage_one.call_args.args[0].replications, 50)
        with patch.object(experiment, "run_comparison", return_value=Path("stage2")) as stage_two:
            experiment.main(["--stage-one-metadata", "stage1/metadata.json"])
            self.assertEqual(stage_two.call_args.args[0].replications, 50)
            experiment.main(["--stage-one-metadata", "stage1/metadata.json", "--replications", "1"])
            self.assertEqual(stage_two.call_args.args[0].replications, 1)

    def test_invalid_replication_fails_before_writing(self):
        for overrides, message in (({"replications": 0}, "At least one"),):
            with self.subTest(overrides=overrides), TemporaryDirectory() as temporary:
                output = Path(temporary) / "invalid"
                with self.assertRaisesRegex(ValueError, message):
                    experiment.run(args_for(output, **overrides))
                self.assertFalse(output.exists())


if __name__ == "__main__":
    unittest.main()
