import unittest

from src.simulation_engine import IntegratedDeliveryModel, SimulationConfig
from src.simulation_web_visualizer import INDICATORS, SCENARIOS, VisualizerRun


class WebVisualizerTests(unittest.TestCase):
    def test_map_and_indicators_follow_the_engine_in_both_modes(self):
        for mode in ("integrated", "separated"):
            with self.subTest(mode=mode):
                config = SimulationConfig(
                    p_integration=float(mode == "integrated"), delivery_mode=mode,
                    seed=67, daily_customers=20,
                )
                visualizer = VisualizerRun(config)
                engine = IntegratedDeliveryModel(config)

                self.assertEqual(set(visualizer.snapshot()["indicators"]), set(INDICATORS))
                self.assertIsNone(visualizer.snapshot()["indicators"]["customer_lead_time"])
                visualizer.advance(1)
                engine.step()
                self.assertEqual(visualizer.snapshot()["elapsed_ticks"], 1)

                while not engine.finished:
                    visualizer.advance(8)
                    for _ in range(8):
                        engine.step()
                    if any(driver["route"] for driver in visualizer.snapshot()["drivers"]):
                        break
                else:
                    self.fail("The run ended before a courier route was observed.")

                frame = visualizer.snapshot()
                expected = engine.snapshot()
                self.assertEqual(frame["elapsed_ticks"], expected["elapsed_ticks"])
                for group in ("drivers", "merchants", "customers"):
                    self.assertEqual(len(frame[group]), len(expected[group]))
                    visible_rows = [
                        {key: row[key] for key in shown}
                        for shown, row in zip(frame[group], expected[group])
                    ]
                    self.assertEqual(frame[group], visible_rows)

                while not visualizer.model.finished:
                    visualizer.advance(8)
                result = engine.run()
                self.assertEqual(
                    visualizer.snapshot()["indicators"], {key: result[key] for key in INDICATORS},
                )

    def test_reset_keeps_active_config_on_validation_failure(self):
        config = SimulationConfig(p_integration=1.0, delivery_mode="integrated", seed=29)
        run = VisualizerRun(config)
        run.advance(1)
        with self.assertRaises(ValueError):
            run.reset({"num_drivers": 0})
        self.assertEqual(run.snapshot()["elapsed_ticks"], 1)
        self.assertEqual(run.revision, 1)

        run.reset({"scenario": "Separated"})
        self.assertEqual(run.model.config.p_integration, 0.0)
        initial = run.snapshot()
        self.assertEqual(initial["elapsed_ticks"], 0)
        self.assertEqual(initial["config"]["scenario"], "Separated")
        self.assertEqual(initial["config"]["seed"], 29)
        run.advance(1)
        run.reset({})
        repeated = run.snapshot()
        repeated.pop("revision")
        initial.pop("revision")
        self.assertEqual(repeated, initial)

    def test_experiment_options_apply_the_expected_policies(self):
        run = VisualizerRun(SimulationConfig(p_integration=1.0, delivery_mode="integrated"))
        scenarios = [
            (f"Integrated_{index}", store, pickup)
            for index, (store, pickup) in enumerate(
                ((store, pickup)
                 for store in ("nearest_restaurant", "nearest_customer", "uniform")
                 for pickup in ("grocery_first", "food_first", "nearest_first")),
                1,
            )
        ]
        self.assertEqual(set(SCENARIOS), {"Separated", *(name for name, _, _ in scenarios)})
        for name, store, pickup in scenarios:
            with self.subTest(scenario=name):
                run.reset({"scenario": name, "seed": 99})
                self.assertEqual(run.model.config.store_selection, store)
                self.assertEqual(run.model.config.pickup_order, pickup)
                self.assertEqual(run.model.config.seed, 99)
                self.assertEqual(run.snapshot()["config"]["scenario"], name)
        with self.assertRaisesRegex(ValueError, "available experiment scenario"):
            run.reset({"scenario": "Integrated_10"})
