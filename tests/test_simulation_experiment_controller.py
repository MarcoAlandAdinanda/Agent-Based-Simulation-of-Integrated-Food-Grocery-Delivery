"""Checks for the separate policy DOE and context-sensitivity controller."""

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
        "store_selection": None,
        "order_priority": None,
    }
    values.update(overrides)
    return SimpleNamespace(**values)


class PolicyControllerTests(unittest.TestCase):
    def setUp(self):
        FakeModel.configs = []
        self.patches = [
            patch.object(policy, "IntegratedDeliveryModel", FakeModel),
            patch.object(policy, "build_experiment_scenario", return_value=object()),
            patch.object(policy, "_metric_values", side_effect=lambda summary, _: summary),
        ]
        for mocked in self.patches:
            mocked.start()
            self.addCleanup(mocked.stop)

    def test_doe_has_four_policy_cells_and_reference_baseline(self):
        with TemporaryDirectory() as temporary:
            output_dir = Path(temporary) / "doe"
            policy.main(["--replications", "2", "--seed-start", "10",
                         "--output-dir", str(output_dir)])

            with (output_dir / "simulation_results.csv").open(newline="", encoding="utf-8") as handle:
                runs = list(csv.DictReader(handle))
            self.assertEqual([p.name for p in output_dir.iterdir()], ["simulation_results.csv"])
            baselines = [config for config in FakeModel.configs if config.p_integration == 0]

            self.assertEqual(len(list(policy._policies())), 4)
            self.assertEqual(len(runs), 10)
            self.assertEqual(
                {(r["store_selection"], r["order_priority"]) for r in runs if r["policy_id"] != "P_BASELINE"},
                {("nearest_restaurant", "nearest"), ("nearest_restaurant", "oldest"),
                 ("nearest_customer", "nearest"), ("nearest_customer", "oldest")})
            self.assertTrue(all(c.pickup_order == "grocery_first" and
                                c.max_extra_service_ticks is None for c in FakeModel.configs))
            self.assertEqual(len(baselines), 2)
            self.assertTrue(all(config.order_priority == "nearest" for config in baselines))
            self.assertTrue(all(config.max_extra_service_ticks is None for config in baselines))
            self.assertEqual({r["policy_id"] for r in runs},
                             {"P_BASELINE", "P01", "P02", "P03", "P04"})
            self.assertEqual({r["seed"] for r in runs}, {"10", "11"})

    def test_sensitivity_requires_explicit_policy_and_pairs_same_policy(self):
        with TemporaryDirectory() as temporary:
            missing_output = Path(temporary) / "missing"
            with self.assertRaisesRegex(ValueError, "explicitly selected DOE policy"):
                policy.run(args_for("sensitivity", missing_output))
            self.assertFalse(missing_output.exists())

            output_dir = Path(temporary) / "sensitivity"
            selected = {
                "store_selection": "nearest_customer",
                "order_priority": "oldest",
            }
            policy.run(args_for("sensitivity", output_dir, **selected))

            baselines = [config for config in FakeModel.configs if config.p_integration == 0]
            self.assertTrue(baselines)
            self.assertTrue(all(config.order_priority == "oldest" for config in baselines))
            self.assertTrue(all(config.pickup_order == "grocery_first" and
                                config.max_extra_service_ticks is None for config in FakeModel.configs))
            self.assertEqual(len(FakeModel.configs), 32)  # (9 contexts + 7 controls) x 2 seeds
            self.assertEqual([p.name for p in output_dir.iterdir()], ["simulation_results.csv"])
            with (output_dir / "simulation_results.csv").open(newline="", encoding="utf-8") as handle:
                runs = list(csv.DictReader(handle))
            self.assertEqual(len(runs), 32)
            self.assertTrue(all(row["order_priority"] == "oldest" for row in runs))
            self.assertEqual({row["policy_id"] for row in runs}, {"P_SELECTED", "P_BASELINE"})

    def test_sensitivity_rejects_removed_policy_levels_before_writing(self):
        for selection, priority in (("uniform", "nearest"), ("nearest_customer", "highest_value")):
            with self.subTest(selection=selection, priority=priority), TemporaryDirectory() as temporary:
                output_dir = Path(temporary) / "invalid"
                with self.assertRaisesRegex(ValueError, "selected from the DOE levels"):
                    policy.run(args_for("sensitivity", output_dir,
                                        store_selection=selection, order_priority=priority))
                self.assertFalse(output_dir.exists())


if __name__ == "__main__":
    unittest.main()
