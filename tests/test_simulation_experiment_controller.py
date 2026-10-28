"""Checks for the service-configuration DOE and context-sensitivity controller."""

from __future__ import annotations

import csv
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
import unittest
from unittest.mock import patch

from src import simulation_experiments as policy


class FakeModel:
    configs = []

    def __init__(self, config, scenario=None):
        self.config = config
        self.__class__.configs.append(config)

    def run(self):
        return {"metric": self.config.p_integration}


def args_for(mode: str, output_dir: Path, **overrides):
    values = {
        "mode": mode,
        "replications": 2,
        "seed_start": 10,
        "demand_csv": policy.DEFAULT_DEMAND_CSV,
        "output_dir": output_dir,
        "order_priority": None,
    }
    values.update(overrides)
    return SimpleNamespace(**values)


class PolicyControllerTests(unittest.TestCase):
    def setUp(self):
        FakeModel.configs = []
        self.progress_patch = patch.object(policy, "tqdm")
        self.progress_factory = self.progress_patch.start()
        self.addCleanup(self.progress_patch.stop)
        self.progress = self.progress_factory.return_value.__enter__.return_value
        self.patches = [
            patch.object(policy, "IntegratedDeliveryModel", FakeModel),
            patch.object(policy, "build_experiment_scenario", return_value=object()),
            patch.object(policy, "_metric_values", side_effect=lambda summary, _: summary),
        ]
        for mocked in self.patches:
            mocked.start()
            self.addCleanup(mocked.stop)

    def test_doe_crosses_service_configuration_and_order_priority(self):
        with TemporaryDirectory() as temporary:
            output_dir = Path(temporary) / "doe"
            policy.main(["--replications", "2", "--seed-start", "10",
                         "--output-dir", str(output_dir)])

            with (output_dir / "simulation_results.csv").open(newline="", encoding="utf-8") as handle:
                runs = list(csv.DictReader(handle))
            self.assertEqual([p.name for p in output_dir.iterdir()], ["simulation_results.csv"])
            food_only = [config for config in FakeModel.configs if config.p_integration == 0]
            food_grocery = [config for config in FakeModel.configs if config.p_integration > 0]

            self.assertEqual(len(policy._conditions("doe")), 4)
            self.assertEqual(len(runs), 8)
            self.assertEqual(self.progress_factory.call_args.kwargs["total"], 8)
            self.assertEqual(self.progress.update.call_count, 8)
            self.assertTrue(all(call.args == (1,) for call in self.progress.update.call_args_list))
            self.progress_factory.return_value.__exit__.assert_called_once()
            self.assertTrue({"condition", "mode", "policy_id"}.isdisjoint(runs[0]))
            self.assertIn("scenario_id", runs[0])
            self.assertEqual(list(runs[0]), ["replication", "seed", "scenario_id",
                                           "service_configuration", "order_priority", "metric"])
            self.assertEqual(
                {(r["service_configuration"], r["order_priority"]) for r in runs},
                {("food_only", "nearest"), ("food_only", "oldest"),
                 ("food_grocery", "nearest"), ("food_grocery", "oldest")})
            self.assertTrue(all(c.pickup_order == "grocery_first" and
                                c.max_extra_service_ticks is None for c in FakeModel.configs))
            self.assertTrue(all(c.store_selection == "nearest_restaurant" for c in FakeModel.configs))
            self.assertEqual(len(food_only), 4)
            self.assertEqual(len(food_grocery), 4)
            self.assertEqual({c.order_priority for c in food_only}, {"nearest", "oldest"})
            self.assertEqual({c.order_priority for c in food_grocery}, {"nearest", "oldest"})
            self.assertEqual({r["scenario_id"] for r in runs},
                             {"P01", "P02", "P03", "P04"})
            self.assertEqual({r["seed"] for r in runs}, {"10", "11"})

    def test_sensitivity_requires_explicit_policy_and_pairs_same_policy(self):
        with TemporaryDirectory() as temporary:
            missing_output = Path(temporary) / "missing"
            with self.assertRaisesRegex(ValueError, "explicitly selected DOE policy"):
                policy.run(args_for("sensitivity", missing_output))
            self.assertFalse(missing_output.exists())

            output_dir = Path(temporary) / "sensitivity"
            selected = {
                "order_priority": "oldest",
            }
            policy.run(args_for("sensitivity", output_dir, **selected))

            baselines = [config for config in FakeModel.configs if config.p_integration == 0]
            self.assertTrue(baselines)
            self.assertTrue(all(config.order_priority == "oldest" for config in baselines))
            self.assertTrue(all(config.store_selection == "nearest_restaurant"
                                for config in FakeModel.configs))
            self.assertTrue(all(config.pickup_order == "grocery_first" and
                                config.max_extra_service_ticks is None for config in FakeModel.configs))
            self.assertEqual(len(FakeModel.configs), 32)  # (9 contexts + 7 controls) x 2 seeds
            self.assertEqual([p.name for p in output_dir.iterdir()], ["simulation_results.csv"])
            with (output_dir / "simulation_results.csv").open(newline="", encoding="utf-8") as handle:
                runs = list(csv.DictReader(handle))
            self.assertEqual(len(runs), 32)
            self.assertEqual(self.progress_factory.call_args.kwargs["total"], 32)
            self.assertEqual(self.progress.update.call_count, 32)
            self.assertEqual(list(runs[0]), ["replication", "seed", "scenario_id",
                                           "p_integration", "daily_customers",
                                           "food_preparation_multiplier", "grocery_preparation_multiplier",
                                           "service_configuration", "order_priority", "metric"])
            self.assertTrue({"condition", "mode", "policy_id"}.isdisjoint(runs[0]))
            self.assertIn("scenario_id", runs[0])
            self.assertTrue(all(row["order_priority"] == "oldest" for row in runs))
            self.assertEqual({row["scenario_id"] for row in runs}, {"P_SELECTED", "P_BASELINE"})

    def test_sensitivity_rejects_removed_policy_levels_before_writing(self):
        for priority in ("highest_value", "random"):
            with self.subTest(priority=priority), TemporaryDirectory() as temporary:
                output_dir = Path(temporary) / "invalid"
                with self.assertRaisesRegex(ValueError, "selected from the DOE levels"):
                    policy.run(args_for("sensitivity", output_dir, order_priority=priority))
                self.assertFalse(output_dir.exists())


if __name__ == "__main__":
    unittest.main()
