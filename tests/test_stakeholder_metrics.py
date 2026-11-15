"""Independent arithmetic and lifecycle checks for the experiment KPI table."""
from decimal import Decimal
import unittest

from src.simulation_engine import ComponentStatus, OrderStatus
from tests.test_simulation_engine import fixture_model, fixture_order, colocate


class StakeholderMetricTests(unittest.TestCase):
    def test_productivity_arithmetic_and_separate_emission_units(self):
        from dataclasses import replace
        from src.simulation_experiments import DEPENDENT_VARIABLES
        model = fixture_model(1)
        model.config = replace(model.config, fuel_cost_per_km_rp=Decimal('150'))
        order = fixture_order(model)
        order.assigned_tick = 3
        order.completed_tick = 20
        order.delivered_tick = 19
        order.travel_ticks = 10
        order.status = OrderStatus.COMPLETED
        order.settled = True
        order.platform_revenue = Decimal('1000.123')
        order.delivery_fee = Decimal('10000.123456789')
        order.food_pickup_wait_ticks = 2
        order.grocery_pickup_wait_ticks = 6
        for component in order.components:
            component.status = ComponentStatus.HANDED_OVER
            component.handed_over_tick = 12
        model.drivers[0].movement_count = 10
        model.drivers[0].assignment_waits = [0, 10]
        model.drivers[0].between_order_idle_waits = [10]
        model.drivers[0].revenue = Decimal('9200')
        model.restaurants[0].revenue = Decimal('30000')
        model.stores[0].revenue = Decimal('40000')
        k = model.experiment_metrics()
        self.assertTrue(set(DEPENDENT_VARIABLES).issubset(k))
        self.assertEqual(k['customer_lead_time'], 20)
        self.assertEqual(k['driver_idle_time'], 10)
        self.assertEqual(k['driver_merchant_wait_duration'], 8)
        self.assertEqual(k['driver_profit'], Decimal('8450'))
        self.assertEqual(k['restaurant_revenue'], Decimal('30000'))
        self.assertEqual(k['store_revenue'], Decimal('40000'))
        self.assertEqual(k['platform_revenue'], Decimal('1000.123'))
        self.assertEqual(k['driver_completion_rate'], 100)
        self.assertEqual(k['customer_lead_time_minutes'], 20)
        self.assertEqual(k['customer_search_time_minutes'], 3)
        self.assertEqual(k['platform_matching_time_minutes'], 3)
        self.assertEqual(k['customer_total_price_rp'], sum(c.item_value for c in order.components))
        self.assertEqual(k['customer_delivery_fee_rp'], order.delivery_fee)
        self.assertEqual(k['driver_idle_time_minutes'], 5)
        self.assertEqual(k['driver_travel_time_minutes'], 10)
        self.assertEqual(k['driver_merchant_wait_time_minutes'], 8)
        self.assertEqual(k['driver_total_revenue_rp'], Decimal('9200'))
        self.assertEqual(k['driver_fuel_cost_rp'], Decimal('750'))
        self.assertEqual(k['driver_completion_rate_pct'], 100)
        self.assertEqual(k['driver_cancellation_rate_pct'], 0)
        self.assertEqual(k['restaurant_handover_time_minutes'], 0)
        self.assertEqual(k['store_handover_time_minutes'], 0)
        self.assertEqual(k['restaurant_total_revenue_rp'], Decimal('30000'))
        self.assertEqual(k['store_total_revenue_rp'], Decimal('40000'))
        self.assertEqual(k['platform_revenue_rp'], Decimal('1000.123'))
        self.assertEqual(k['total_emission_g_co2'], 210)
        # Merchant waiting never adds emissions, including unfinished pickups.
        pending = fixture_order(model)
        pending.food_pickup_wait_ticks = 4
        k = model.experiment_metrics()
        self.assertEqual(k['total_emission_g_co2'], 210)
        self.assertEqual(k['driver_merchant_wait_time_minutes'], 8)
        self.assertEqual(k['driver_completion_rate_pct'], 50)
        self.assertEqual(k['driver_completion_rate'], 50)

    def test_missing_factors_zero_factors_and_no_observations(self):
        from dataclasses import replace
        model = fixture_model(0)
        k = model.experiment_metrics()
        for field in ('customer_lead_time_minutes', 'customer_search_time_minutes',
                      'driver_idle_time_minutes', 'driver_completion_rate_pct',
                      'store_handover_time_minutes', 'store_total_revenue_rp'):
            self.assertIsNone(k[field])
        self.assertEqual(k['platform_revenue_rp'], 0)
        self.assertEqual(k['total_emission_g_co2'], 0)
        self.assertEqual(k['driver_fuel_cost_rp'], 0)
        model.drivers[0].movement_count = 2
        self.assertEqual(model.experiment_metrics()['total_emission_g_co2'], 42)
        self.assertEqual(model.experiment_metrics()['driver_fuel_cost_rp'], 400)
        order = fixture_order(model, duration=100)
        order.status = OrderStatus.CANCELLED
        k = model.experiment_metrics()
        self.assertEqual(k['driver_cancellation_rate_pct'], 100)
        self.assertEqual(k['driver_completion_rate_pct'], 0)
        self.assertIsNone(k['store_total_revenue_rp'])
        self.assertIsNone(k['customer_total_price_rp'])
        order.food_pickup_wait_ticks = 1
        self.assertEqual(model.experiment_metrics()['total_emission_g_co2'], 42)
        model.drivers[0].movement_count = 0
        model.config = replace(model.config, fuel_cost_per_km_rp=0)
        self.assertEqual(model.experiment_metrics()['total_emission_g_co2'], 0)
        self.assertEqual(model.experiment_metrics()['driver_fuel_cost_rp'], 0)

    def test_store_applicable_without_transactions_has_zero_revenue(self):
        model = fixture_model(1)
        k = model.experiment_metrics()
        self.assertIsNone(k['store_handover_time_minutes'])
        self.assertEqual(k['store_total_revenue_rp'], 0)

    def test_total_emission_includes_all_drivers_and_unfinished_travel(self):
        model = fixture_model(1)
        order = fixture_order(model)
        self.assertNotEqual(order.status, OrderStatus.COMPLETED)
        model.drivers[0].movement_count = 3
        model.drivers[1].movement_count = 7
        order.food_pickup_wait_ticks = 100
        order.grocery_pickup_wait_ticks = 200
        summary = model.summary()
        metrics = model.experiment_metrics()
        for pollutant, expected in (("co2", "210"), ("co", "4.17"),
                                    ("nox", "0.165"), ("pm", "0.0175")):
            field = f"total_emission_g_{pollutant}"
            self.assertEqual(metrics[field], Decimal(expected))
            self.assertEqual(summary[field], Decimal(expected))
        self.assertEqual(summary['emission_units'], 210)

    def test_travel_and_wait_follow_driver_activations(self):
        from src.simulation_engine import DriverState
        model = fixture_model(0)
        colocate(model)
        order = fixture_order(model, duration=100, customer_pos=(1, 0))
        driver = model.drivers[0]
        driver.step()  # Claim only.
        self.assertEqual(order.travel_ticks, 0)
        driver.step()  # Travel-state activation at the merchant, no movement.
        self.assertEqual(order.travel_ticks, 1)
        self.assertEqual(driver.movement_count, 0)
        driver.step()  # Waiting for preparation.
        self.assertEqual(order.food_pickup_wait_ticks, 1)
        order.food.status = ComponentStatus.HANDED_OVER
        driver.step()  # Switch to delivery, no travel yet.
        driver.step()  # Actual delivery movement.
        self.assertEqual(order.travel_ticks, 2)
        self.assertEqual(driver.movement_count, 1)
        self.assertEqual(driver.state, DriverState.IDLE)

    def test_fuel_cost_factor_rejects_invalid_values(self):
        from src.simulation_engine import SimulationConfig
        for field in ('fuel_cost_per_km_rp',):
            for value in (-1, True, 'nan', 'Infinity', 'invalid'):
                with self.subTest(field=field, value=value), self.assertRaises(ValueError):
                    SimulationConfig(0, **{field: value})

    def test_assignment_wait_tracks_driver_availability(self):
        model = fixture_model(0)
        colocate(model)
        driver = model.drivers[0]
        model.tick_counter = 5
        first = fixture_order(model)
        driver._claim_order()
        self.assertEqual(driver.assignment_waits, [5])
        self.assertEqual(first.assigned_tick - first.created_tick, 0)
        # Complete the operational delivery; driver becomes available next tick.
        from src.simulation_engine import DriverState
        first.food.status = ComponentStatus.HANDED_OVER
        driver.state = DriverState.DELIVER
        model.tick_counter = 20
        driver.step()
        self.assertEqual(driver.idle_since_tick, 21)
        model.tick_counter = 28
        fixture_order(model)
        driver._claim_order()
        self.assertEqual(driver.assignment_waits, [5, 7])


if __name__ == '__main__':
    unittest.main()
