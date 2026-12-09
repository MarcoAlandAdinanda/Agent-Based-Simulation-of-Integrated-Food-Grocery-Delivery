"""Run the paired 2x2 delivery-mode and fleet-size experiment."""

import argparse
import csv
import json
from datetime import datetime, timezone
from pathlib import Path

from tqdm import tqdm

from experiments.run_matching_utilization import FIXED_PARAMETERS, PROJECT_ROOT, _metric_values
from src.simulation_engine import (
    DEFAULT_DEMAND_CSV, DriverState, IntegratedDeliveryModel, OrderStatus,
    SimulationConfig, build_experiment_scenario,
)
from src.simulation_parameters import TIMEOUT


class QueueObservedModel(IntegratedDeliveryModel):
    def __init__(self, config, scenario):
        super().__init__(config, scenario=scenario)
        self.arrival_ticks = 0
        self.no_idle_ticks = 0
        self.insufficient_idle_ticks = 0

    def _release_pending_grocery_orders(self):
        super()._release_pending_grocery_orders()
        tick = self.tick_counter
        if tick >= len(self.demand_schedule) or not self.demand_schedule[tick]:
            return
        # Customer.step expires these orders before drivers are activated.
        waiting = sum(
            order.status == OrderStatus.AVAILABLE
            and order.available_tick <= tick
            and tick - order.created_tick < TIMEOUT
            for order in self.active_orders.values()
        )
        idle = sum(driver.state == DriverState.IDLE for driver in self.drivers)
        self.arrival_ticks += 1
        self.no_idle_ticks += idle == 0
        self.insufficient_idle_ticks += 0 < idle < waiting

    def queue_metrics(self):
        orders = list(self.orders.values())
        timed_out = sum(
            order.status == OrderStatus.CANCELLED and order.assigned_tick is None
            for order in orders
        )
        return {
            "arrival_ticks": self.arrival_ticks,
            "arrival_ticks_no_idle_pct": 100 * self.no_idle_ticks / self.arrival_ticks,
            "arrival_ticks_insufficient_idle_pct": (
                100 * self.insufficient_idle_ticks / self.arrival_ticks
            ),
            "operational_orders": len(orders),
            "matching_timeout_orders": timed_out,
            "matching_timeout_pct": 100 * timed_out / len(orders),
        }


def run(replications, seed_start, output):
    fixed = {key: value for key, value in FIXED_PARAMETERS.items() if key != "num_drivers"}
    conditions = [
        {"delivery_mode": mode, "num_drivers": drivers}
        for mode in ("integrated", "separated")
        for drivers in (30, 60)
    ]
    output.mkdir(parents=True, exist_ok=False)
    rows = []
    with tqdm(total=4 * replications, unit="run") as progress:
        for seed in range(seed_start, seed_start + replications):
            # Share arrivals, preparation, locations, and activation order across cells.
            scenario = build_experiment_scenario(
                seed, DEFAULT_DEMAND_CSV, fixed["daily_customers"], 60,
                fixed["num_restaurants"], fixed["num_stores"],
            )
            for condition in conditions:
                integrated = condition["delivery_mode"] == "integrated"
                config = SimulationConfig(
                    **fixed, **condition, seed=seed, demand_csv=DEFAULT_DEMAND_CSV,
                    p_integration=float(integrated), store_selection="nearest_customer",
                    pickup_order="food_first",
                )
                model = QueueObservedModel(config, scenario)
                summary = model.run()
                rows.append({
                    "seed_id": seed,
                    "service_configuration": "Integrated_5" if integrated else "Separated",
                    **condition, **_metric_values(summary), **model.queue_metrics(),
                })
                progress.update(1)

    with (output / "experiment_results.csv").open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)
    metadata = {
        "design": "2x2 paired by seed",
        "replications_per_condition": replications,
        "seed_start": seed_start,
        "conditions": conditions,
        "fixed_parameters": {**fixed, "store_selection": "nearest_customer",
                             "pickup_order": "food_first", "matching_timeout_minutes": TIMEOUT},
        "demand_csv": str(DEFAULT_DEMAND_CSV),
        "queue_measurement": "Arrival ticks before driver activation; expired orders excluded.",
    }
    (output / "metadata.json").write_text(json.dumps(metadata, indent=2), encoding="utf-8")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--replications", type=int, default=50, help="Runs per cell (default: 50).")
    parser.add_argument("--seed-start", type=int, default=601)
    parser.add_argument("--output-dir", type=Path)
    args = parser.parse_args()
    if args.replications < 1 or args.seed_start < 0:
        parser.error("Replications must be positive and the seed must be nonnegative.")
    timestamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S%fZ")
    output = args.output_dir or (
        PROJECT_ROOT / "output" / "experiments" / "custom_trials" / f"matching_capacity_{timestamp}"
    )
    run(args.replications, args.seed_start, output)
    print(output.resolve())


if __name__ == "__main__":
    main()
