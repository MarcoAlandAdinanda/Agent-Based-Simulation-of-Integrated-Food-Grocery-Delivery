import unittest
from unittest.mock import patch

from src.simulation_parameters import DEFAULT_DEMAND_CSV, HORIZON, TIMEOUT
from src.simulation_verification import CASES, VerificationRun
from src.simulation_web_visualizer import VisualizerServer, verification_snapshot
from src.simulation_engine import CustomerState, DriverState, SimulationConfig


class VerificationTests(unittest.TestCase):
    def setUp(self):
        self.run = VerificationRun(DEFAULT_DEMAND_CSV)

    def finish(self):
        for _ in range(20):
            if self.run.outcome != "Pending":
                break
            self.run.advance(8)
        self.assertEqual(self.run.outcome, "Pass", self.run.observed)
        return self.run.report()

    def test_catalog_cases_and_variants_complete_with_observed_evidence(self):
        self.assertEqual(len(CASES), 9)
        selected = set()
        for key, case in CASES.items():
            for variant, _ in case.variants:
                with self.subTest(key=key, variant=variant):
                    self.run.reset(key, variant)
                    self.assertEqual(self.run.outcome, "Pending")
                    if self.run.checkpoint is not None:
                        self.run.advance(1, jump=True)
                        self.assertEqual(self.run.model.tick_counter, HORIZON - 8)
                        self.assertFalse(self.run.model.finished)
                    if key in {"store_selection", "pickup_order", "integrated", "cancellation"}:
                        self.run.advance(1)
                        self.assertEqual(self.run.outcome, "Pending")
                    result = self.finish()
                    self.assertIsNotNone(result["result_tick"])
                    self.assertTrue(result["events"])
                    self.assertFalse(any(event["text"].startswith(("Pass:", "Fail:")) for event in result["events"]))
                    if key == "store_selection" and variant.startswith("unrestricted:"):
                        selected.add(self.run.model.orders[1].grocery.merchant_id)
                    if result["actual_path_only"]:
                        order = self.run.model.orders[1]
                        path = result["trails"][order.assigned_driver_id]
                        self.assertEqual(result["result_tick"], order.delivered_tick)
                        self.assertEqual(path[-1], order.customer_pos)
                        for part in order.components:
                            self.assertIn(self.run.model.merchants_by_id[part.merchant_id].pos, path)
                    if key == "termination":
                        self.assertTrue(self.run.model.finished)
                        self.assertGreaterEqual(result["result_tick"], HORIZON)
                    if key == "integrated":
                        self.assertEqual(result["result_tick"], self.run.model.orders[1].completed_tick)
                        self.assertIn("WAITING → IN_SERVICE → EXIT", result["observed"])
                    if key == "cancellation":
                        self.assertEqual(result["result_tick"], 1 + TIMEOUT)
                        self.assertIn("WAITING → EXIT", result["observed"])
        self.assertEqual(len(selected), 3)

    def test_handover_keeps_ready_and_handover_events_on_the_same_tick(self):
        self.run.reset("handover", None)
        report = self.finish()
        food = [event for event in report["events"] if "food ready" in event["text"] or "food handed over" in event["text"]]
        self.assertEqual([event["tick"] for event in food], [6, 6])
        self.assertIn("food ready", food[0]["text"])

    def test_matching_orders_queue_while_the_driver_is_moving(self):
        self.run.reset("matching", None)
        self.run.advance(5)
        driver = self.run.model.drivers[0]
        for index in range(3):
            with self.subTest(arrival=index):
                before = driver.pos
                self.run.advance(1)
                activity = self.run.report()["matching_activity"]
                self.assertEqual(activity["active_order"], 1)
                self.assertEqual(activity["state"], "DELIVER")
                self.assertEqual([order["id"] for order in activity["queue"]], list(range(2, index + 3)))
                self.assertNotEqual(driver.pos, before)
        self.run.advance(2)
        activity = self.run.report()["matching_activity"]
        self.assertEqual(activity["active_order"], 4)
        self.assertEqual([order["id"] for order in activity["queue"]], [2, 3])
        self.assertEqual(self.run.outcome, "Pending")
        result = self.finish()
        self.assertEqual(result["trails"][driver.unique_id][-1], (29, 24))
        arrivals = [event["tick"] for event in result["events"] if "joined the queue" in event["text"]]
        self.assertEqual(arrivals, [5, 6, 7])

    def test_separated_drivers_start_pickups_and_deliveries_in_parallel(self):
        self.run.reset("separated", None)
        self.run.advance(1)
        orders = list(self.run.model.orders.values())
        self.assertEqual([order.assigned_tick for order in orders], [0, 0])
        self.assertEqual(len({order.assigned_driver_id for order in orders}), 2)
        self.run.advance(1)
        self.assertTrue(all(len(path) == 2 for path in self.run.trails.values()))
        result = self.finish()
        self.assertEqual([item["departure_tick"] for item in result["separated_activity"]], [6, 6])
        self.assertEqual([order.completed_tick for order in orders], [18, 20])

        self.run.reset("separated", None)
        with patch.object(self.run.model.drivers[1], "step"):
            self.run.advance(1)
        self.assertEqual(self.run.outcome, "Fail")
        self.assertEqual(self.run.result_tick, 0)

    def test_wrong_store_and_diagonal_step_are_reported_as_failures(self):
        self.run.reset("store_selection", "near_customer")
        model = self.run.model
        with patch.object(model, "_select_store", return_value=model.stores[0]):
            self.run.advance(1)
        self.assertEqual(self.run.outcome, "Fail")
        self.assertEqual(self.run.result_tick, 0)
        self.assertIn("expected store S2", self.run.observed)
        self.assertFalse(any(event["text"].startswith("Fail:") for event in self.run.events))

        self.run.reset("movement", None)
        model = self.run.model
        driver = model.drivers[0]
        with patch.object(driver, "step", side_effect=lambda: model.grid.move_agent(driver, (23, 23))):
            self.run.advance(1)
        self.assertEqual(self.run.outcome, "Fail")
        self.assertEqual(self.run.result_tick, 0)
        self.assertIn("(22, 22) to (23, 23)", self.run.observed)

    def test_grouped_cases_reject_late_readiness_and_invalid_state_transitions(self):
        self.run.reset("handover", None)
        with patch.object(self.run.model.stores[0], "step"):
            self.run.advance(2)
        self.assertEqual(self.run.outcome, "Fail")
        self.assertIn("expected ready at tick 1", self.run.observed)

        self.run.reset("integrated", None)
        driver = self.run.model.drivers[0]
        with patch.object(driver, "step", side_effect=lambda: setattr(driver, "state", DriverState.GROCERY_TRAVEL)):
            self.run.advance(1)
        self.assertEqual(self.run.outcome, "Fail")
        self.assertEqual(self.run.result_tick, 0)

        self.run.reset("cancellation", None)
        self.run.advance(2)
        target = self.run.model.orders[2]
        customer = self.run.model.customers[target.customer_id]
        original_step = customer.step

        def skip_exit():
            original_step()
            if target.cancelled_tick is not None:
                customer.state = CustomerState.WAITING

        with patch.object(customer, "step", side_effect=skip_exit):
            self.run.advance(TIMEOUT)
        self.assertEqual(self.run.outcome, "Fail")
        self.assertEqual(self.run.result_tick, 1 + TIMEOUT)

    def test_reset_repeats_the_trace_and_leaves_the_regular_run_intact(self):
        config = SimulationConfig(p_integration=1.0, delivery_mode="integrated")
        with VisualizerServer(0, config) as server:
            server.run.advance(1)
            baseline = server.run.snapshot()
            self.run = server.verification_run()
            self.run.reset("movement", None)
            first = self.finish()
            view = verification_snapshot(self.run)
            self.run.reset("movement", None)
            self.assertFalse(verification_snapshot(self.run)["finished"])
            self.assertEqual(self.finish(), first)
            self.assertEqual(view["verification"], first)
            self.assertEqual(server.run.snapshot(), baseline)
