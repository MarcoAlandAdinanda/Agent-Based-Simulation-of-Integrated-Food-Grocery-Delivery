"""Behavioral checks for shared exogenous days and run summary output."""

from __future__ import annotations

import csv
import math
import tempfile
import unittest
from dataclasses import replace
from pathlib import Path
from unittest.mock import patch

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

from src.simulation_engine import (IntegratedDeliveryModel, SimulationConfig,
                                   build_experiment_scenario)
from src import simulation_experiments as policy
from src.simulation_visualizer import GridVisualizer


class SharedScenarioTests(unittest.TestCase):


    def test_shared_scenarios_preserve_merchants_and_validate_dimensions(self):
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

    def test_parameter_validation(self):
        for value in (0, -1, 1.5, True):
            for field in ("daily_customers", "num_drivers", "num_restaurants", "num_stores"):
                with self.subTest(field=field, value=value), self.assertRaises(ValueError):
                    SimulationConfig(0.5, **{field: value})
        for kwargs in ({"food_preparation_multiplier": 0},
                       {"grocery_preparation_multiplier": float("nan")},
                       {"store_selection": "unknown"}):
            with self.subTest(kwargs=kwargs), self.assertRaises(ValueError):
                SimulationConfig(0.44, **kwargs)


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
        self.assertEqual(baseline._metadata()["schema_version"], 8)

    def test_preparation_multipliers_and_nearest_store_rules(self):
        scenario = build_experiment_scenario(42, daily_customers=24, num_drivers=2)
        for rule in ("nearest_restaurant", "nearest_customer"):
            config = SimulationConfig(1, seed=42, daily_customers=24, num_drivers=2,
                                      food_preparation_multiplier=1.25,
                                      grocery_preparation_multiplier=0.75, store_selection=rule)
            model = IntegratedDeliveryModel(config, scenario=scenario)
            model.run()
            for index, order in enumerate(model.orders.values()):
                drawn = scenario.orders[index]
                self.assertEqual(order.food.preparation_duration, math.ceil(drawn.food_preparation * 1.25))
                self.assertEqual(order.grocery.preparation_duration,
                                 math.ceil(drawn.grocery_preparation * 0.75))
                restaurant = model.merchants_by_id[order.food.merchant_id]
                selected = model.merchants_by_id[order.grocery.merchant_id]
                target = restaurant.pos if rule == "nearest_restaurant" else order.customer_pos
                distance = lambda store: abs(store.pos[0] - target[0]) + abs(store.pos[1] - target[1])
                self.assertEqual(distance(selected), min(map(distance, model.stores)))

    def test_store_rule_uses_requested_target_and_stable_tie_break(self):
        positions = [(1, 0), (0, 1), (48, 49)] + [(20, 20)] * 12
        restaurant_pos, customer_pos = (0, 0), (49, 49)
        for rule, expected_index in (("uniform", 1), ("nearest_restaurant", 0),
                                     ("nearest_customer", 2)):
            model = IntegratedDeliveryModel(SimulationConfig(1, store_selection=rule))
            for store, position in zip(model.stores, positions):
                model.grid.move_agent(store, position)
            selected = model._select_store(1, restaurant_pos, customer_pos)
            self.assertIs(selected, model.stores[expected_index])

    def test_uniform_rule_uses_shared_uniform_for_variable_store_counts(self):
        scenario = build_experiment_scenario(42, daily_customers=24, num_drivers=2, num_stores=20)
        model = IntegratedDeliveryModel(SimulationConfig(1, seed=42, daily_customers=24,
                                                         num_drivers=2, num_stores=10), scenario=scenario)
        model.run()
        for index, order in enumerate(model.orders.values()):
            expected = min(int(scenario.orders[index].store_uniform * 10), 9)
            self.assertEqual(order.grocery.merchant_id,
                             model.stores[expected].unique_id)

    def test_uniform_restaurant_choice_uses_shared_uniform_for_variable_counts(self):
        scenario = build_experiment_scenario(
            42, daily_customers=24, num_drivers=2, num_restaurants=62)
        model = IntegratedDeliveryModel(
            SimulationConfig(0, seed=42, daily_customers=24, num_drivers=2,
                             num_restaurants=38),
            scenario=scenario,
        )
        model.run()
        for index, order in enumerate(model.orders.values()):
            expected = min(int(scenario.orders[index].restaurant_uniform * 38), 37)
            self.assertEqual(order.food.merchant_id,
                             model.restaurants[expected].unique_id)


    def test_unified_experiment_exports_wide_and_per_metric_tables(self):
        context = {"daily_customers": (24,), "num_drivers": (2,),
                   "num_restaurants": (4,), "num_stores": (3,)}
        reference = {"p_integration": 0.44, "daily_customers": 24, "num_drivers": 2,
                     "num_restaurants": 4, "num_stores": 3}
        with tempfile.TemporaryDirectory() as temporary:
            output_dir = Path(temporary) / "experiment"
            with patch.object(policy, "CONTEXT", context), \
                    patch.object(policy, "FACTOR_NAMES", tuple(context)), \
                    patch.object(policy, "BASELINE_FACTOR_NAMES", tuple(context)[:-1]), \
                    patch.object(policy, "REF", reference), \
                    patch.object(IntegratedDeliveryModel, "export_results",
                                 side_effect=AssertionError("Detailed export must not be called")):
                policy.main(["--replications", "1", "--seed-start", "42",
                             "--output-dir", str(output_dir)])
            expected_files = {"food-only_results.csv", "integration_results.csv"}
            expected_files.update(
                f"paired_results_{metric}.csv" for metric in policy.EXPERIMENT_METRICS)
            self.assertEqual({p.name for p in output_dir.iterdir()}, expected_files)
            with (output_dir / "food-only_results.csv").open(
                    newline="", encoding="utf-8") as handle:
                food_only = list(csv.DictReader(handle))
            with (output_dir / "integration_results.csv").open(
                    newline="", encoding="utf-8") as handle:
                integration = list(csv.DictReader(handle))
            paired_path = output_dir / "paired_results_total_emission_g_co2.csv"
            with paired_path.open(newline="", encoding="utf-8") as handle:
                paired = list(csv.DictReader(handle))
            self.assertEqual(len(food_only), 1)
            self.assertEqual(len(integration), 1)
            self.assertEqual(len(paired), 1)
            self.assertEqual(len(policy.EXPERIMENT_METRICS), 18)
            self.assertEqual(list(food_only[0]), list(policy.RESULT_COLUMNS))
            self.assertEqual(list(integration[0]), list(policy.RESULT_COLUMNS))
            self.assertEqual(list(paired[0]), list(policy.PAIRED_COLUMNS))
            self.assertEqual(food_only[0]["scenario_id"], "R01_S001")
            self.assertEqual(integration[0]["scenario_id"], "R01_S001")
            scenario = build_experiment_scenario(
                42, daily_customers=24, num_drivers=2, num_restaurants=4, num_stores=3)
            for p_integration, row in ((0, food_only[0]),
                                       (reference["p_integration"], integration[0])):
                summary = IntegratedDeliveryModel(SimulationConfig(
                    p_integration, seed=42, daily_customers=24, num_drivers=2,
                    num_restaurants=4, num_stores=3,
                    store_selection=policy.FIXED_POLICY["store_selection"],
                    order_priority=policy.FIXED_ORDER_PRIORITY,
                    pickup_order=policy.FIXED_POLICY["pickup_order"],
                    max_extra_service_ticks=None), scenario=scenario).run()
                self.assertEqual(float(row["driver_fuel_cost_rp"]), float(summary["driver_operating_cost"]))
                if p_integration == 0:
                    self.assertEqual(row["store_handover_time_minutes"], "")
                    self.assertEqual(row["store_total_revenue_rp"], "")
                self.assertEqual(float(row["total_emission_g_co2"]), float(summary["emission_units"]))
                self.assertGreater(float(row["total_emission_g_co2"]), 0)
                for metric, expected in policy._metric_values(summary, 2).items():
                    if expected is None:
                        self.assertEqual(row[metric], "")
                    else:
                        self.assertAlmostEqual(float(row[metric]), float(expected))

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
