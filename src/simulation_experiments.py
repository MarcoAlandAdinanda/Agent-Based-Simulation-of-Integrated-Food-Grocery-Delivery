"""Between-subject 2 x 2 x 2 food-grocery delivery experiment.

Run: python -B src/simulation_experiments.py --replications 30

Every row is one independent simulated day. Seeds are unique across all runs;
therefore the output is intentionally not a paired-results contract.
"""
from __future__ import annotations

import argparse
import csv
import itertools
import json
from datetime import datetime, timezone
from pathlib import Path

from tqdm import tqdm

if __package__:
    from .simulation_engine import (DEFAULT_DEMAND_CSV, IntegratedDeliveryModel,
                                    SimulationConfig, build_experiment_scenario)
    from .simulation_parameters import (DEFAULT_REPLICATIONS, DEFAULT_SEED,
        DAILY_CUSTOMERS, NUM_DRIVERS, NUM_RESTAURANTS, NUM_STORES,
        POLICY_FIXED_PICKUP_ORDER, POLICY_FIXED_MAX_EXTRA_SERVICE_TICKS)
else:
    from simulation_engine import (DEFAULT_DEMAND_CSV, IntegratedDeliveryModel,
                                   SimulationConfig, build_experiment_scenario)
    from simulation_parameters import (DEFAULT_REPLICATIONS, DEFAULT_SEED,
        DAILY_CUSTOMERS, NUM_DRIVERS, NUM_RESTAURANTS, NUM_STORES,
        POLICY_FIXED_PICKUP_ORDER, POLICY_FIXED_MAX_EXTRA_SERVICE_TICKS)


FACTOR_LEVELS = {
    "delivery_mode": ("separated", "integrated"),
    "store_preference": ("near_customer", "near_restaurant"),
    "grocery_order_timing": ("immediate", "delayed"),
}
FACTOR_NAMES = tuple(FACTOR_LEVELS)
FIXED_PARAMETERS = {
    "daily_customers": DAILY_CUSTOMERS,
    "num_drivers": NUM_DRIVERS,
    "num_restaurants": NUM_RESTAURANTS,
    "num_stores": NUM_STORES,
    "order_priority": "nearest",
    "pickup_order": POLICY_FIXED_PICKUP_ORDER,
    "max_extra_service_ticks": POLICY_FIXED_MAX_EXTRA_SERVICE_TICKS,
}
DEPENDENT_VARIABLES = (
    "customer_lead_time",
    "driver_idle_time",
    "driver_merchant_wait_duration",
    "driver_profit",
    "restaurant_revenue",
    "store_revenue",
    "platform_revenue",
    "driver_completion_rate",
    "total_emission_g_co2",
)
RESULT_COLUMNS = (
    "scenario_id", "replication_id", *FACTOR_NAMES, *DEPENDENT_VARIABLES,
)


def factorial_conditions() -> list[dict]:
    """Return the eight cells of the balanced 2 x 2 x 2 design."""
    products = itertools.product(*(FACTOR_LEVELS[name] for name in FACTOR_NAMES))
    return [{"scenario_id": f"S{index:03d}", **dict(zip(FACTOR_NAMES, levels))}
            for index, levels in enumerate(products, 1)]


def _metric_values(summary: dict) -> dict:
    if summary["generated_orders"] <= 0:
        raise ValueError("A complete experiment run must generate orders.")
    return {name: summary[name] for name in DEPENDENT_VARIABLES}


def _write_csv(path: Path, rows: list[dict]) -> None:
    with path.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=RESULT_COLUMNS)
        writer.writeheader()
        writer.writerows(rows)


def _engine_store_selection(store_preference: str) -> str:
    return {"near_customer": "nearest_customer",
            "near_restaurant": "nearest_restaurant"}[store_preference]


def run(args) -> Path:
    if args.replications < 1:
        raise ValueError("At least one replication is required.")
    if args.seed_start < 0:
        raise ValueError("seed_start must be a nonnegative integer.")

    conditions = factorial_conditions()
    total_runs = len(conditions) * args.replications
    output = (Path(args.output_dir) if args.output_dir else
              Path("output/experiments") /
              f"factorial_experiment_{datetime.now(timezone.utc):%Y%m%dT%H%M%S}")
    output.mkdir(parents=True, exist_ok=False)

    rows = []
    seed_manifest = []
    run_index = 0
    with tqdm(total=total_runs, desc="EXPERIMENT", unit="run", dynamic_ncols=True) as progress:
        for condition in conditions:
            for replication in range(1, args.replications + 1):
                seed = args.seed_start + run_index
                run_index += 1
                replication_id = f"R{replication:03d}"
                progress.set_postfix(scenario=condition["scenario_id"],
                                     replication=replication_id, seed=seed, refresh=True)
                scenario = build_experiment_scenario(
                    seed, args.demand_csv,
                    FIXED_PARAMETERS["daily_customers"], FIXED_PARAMETERS["num_drivers"],
                    FIXED_PARAMETERS["num_restaurants"], FIXED_PARAMETERS["num_stores"],
                )
                config = SimulationConfig(
                    p_integration=1.0, seed=seed, demand_csv=args.demand_csv,
                    daily_customers=FIXED_PARAMETERS["daily_customers"],
                    num_drivers=FIXED_PARAMETERS["num_drivers"],
                    num_restaurants=FIXED_PARAMETERS["num_restaurants"],
                    num_stores=FIXED_PARAMETERS["num_stores"],
                    order_priority=FIXED_PARAMETERS["order_priority"],
                    pickup_order=FIXED_PARAMETERS["pickup_order"],
                    max_extra_service_ticks=FIXED_PARAMETERS["max_extra_service_ticks"],
                    store_selection=_engine_store_selection(condition["store_preference"]),
                    delivery_mode=condition["delivery_mode"],
                    grocery_order_timing=condition["grocery_order_timing"],
                )
                summary = IntegratedDeliveryModel(config, scenario=scenario).run()
                rows.append({
                    "scenario_id": condition["scenario_id"],
                    "replication_id": replication_id,
                    **{name: condition[name] for name in FACTOR_NAMES},
                    **_metric_values(summary),
                })
                seed_manifest.append({"scenario_id": condition["scenario_id"],
                                      "replication_id": replication_id, "seed": seed})
                progress.update(1)

    _write_csv(output / "experiment_results.csv", rows)
    metadata = {
        "design": "between-subject 2x2x2 full factorial",
        "result_columns": RESULT_COLUMNS,
        "factor_levels": FACTOR_LEVELS,
        "dependent_variables": DEPENDENT_VARIABLES,
        "fixed_parameters": FIXED_PARAMETERS,
        "seed_start": args.seed_start,
        "unique_seed_per_run": True,
        "runs": seed_manifest,
    }
    with (output / "metadata.json").open("w", encoding="utf-8") as handle:
        json.dump(metadata, handle, indent=2, default=str)
    return output


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(
        description="Run the independent 2x2x2 delivery experiment.")
    parser.add_argument("--replications", type=int, default=DEFAULT_REPLICATIONS)
    parser.add_argument("--seed-start", type=int, default=DEFAULT_SEED)
    parser.add_argument("--demand-csv", type=Path, default=DEFAULT_DEMAND_CSV)
    parser.add_argument("--output-dir", type=Path)
    args = parser.parse_args(argv)
    print(run(args))


if __name__ == "__main__":
    main()
