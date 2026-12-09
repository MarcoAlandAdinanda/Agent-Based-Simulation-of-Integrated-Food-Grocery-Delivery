"""Run the Integrated 5 vs Separated pilot with KPI inputs and detailed records.

From the project root: python -B -m experiments.run_driver_revenue_components
"""
from __future__ import annotations

import argparse
import csv
import itertools
import json
from contextlib import ExitStack
from datetime import datetime, timezone
from pathlib import Path

from tqdm import tqdm

from src.simulation_engine import (IntegratedDeliveryModel, OrderStatus, SimulationConfig,
                                   build_experiment_scenario)
from src.simulation_parameters import (
    DAILY_CUSTOMERS, NUM_DRIVERS, NUM_RESTAURANTS, NUM_STORES, TIMEOUT,
    DELIVERY_MINIMUM_FEE, DELIVERY_FEE_PER_KM, DRIVER_DELIVERY_FEE_SHARE, TICKS_PER_HOUR,
    EMISSION_FACTORS_G_PER_KM, POLICY_FIXED_MAX_EXTRA_SERVICE_TICKS,
    TOTAL_EMISSION_COLUMNS, preparation_and_value_parameters,
)


STAGE_ONE_DESIGN = "stage 1: independent 3x3 full factorial (integrated)"
STAGE_TWO_DESIGN = "stage 2: independent one-factor two-level service configuration"
FACTOR_LEVELS = {
    "store_selection": ("near_restaurant", "near_customer", "no_restriction"),
    "pickup_order": ("grocery_first", "food_first", "nearest_first"),
}
STAGE_TWO_SCENARIO_IDS = (5,)
STAGE_TWO_SEED_START = 501
PILOT_REPLICATIONS = 5
PROJECT_ROOT = Path(__file__).resolve().parents[1]
DEFAULT_STAGE_ONE_METADATA = (
    PROJECT_ROOT / "output" / "experiments" / "stage1_demand300_50rep" / "metadata.json"
)
PILOT_METRICS = {
    "driver_matching_time_minutes": "Mean minutes from order creation to driver assignment, across assigned orders.",
    "driver_utilization_pct": "100 * fleet busy ticks / (number of drivers * elapsed model ticks).",
    "total_delivery_fee_rp": "Sum of delivery fees for all settled orders (F_o), in rupiah.",
    "total_driver_distance_km": "Total actual distance travelled by all drivers (D_d), in km.",
    "completed_request_count": "Number of requests with all expected operational orders completed.",
    "total_customer_lead_time_minutes": "Sum of lead times of completed requests, in minutes.",
    "driver_total_revenue_rp": "Sum of all driver revenues before fuel cost.",
    "driver_fuel_cost_rp": "Total actual driver distance multiplied by fuel cost per km.",
    "completed_food_component_count": "Number of food components on settled orders.",
    "completed_grocery_component_count": "Number of grocery components on settled orders.",
    "total_customer_payment_rp": "Customer payments on settled orders.",
    "total_merchant_payout_rp": "Total merchant revenue on settled orders.",
    "driver_delivery_fee_share": "Fraction of delivery fee paid to the driver.",
    "fuel_cost_per_km_rp": "Fuel charge per km used in the model.",
    "co2e_factor_g_per_km": "CO2e emissions factor per km used in the model.",
}
FIXED_PARAMETERS = {
    "daily_customers": DAILY_CUSTOMERS,
    "num_drivers": NUM_DRIVERS,
    "num_restaurants": NUM_RESTAURANTS,
    "num_stores": NUM_STORES,
    "order_priority": "nearest",
    "max_extra_service_ticks": POLICY_FIXED_MAX_EXTRA_SERVICE_TICKS,
    "grocery_order_timing": "immediate",
    "food_preparation_multiplier": 1.0,
    "grocery_preparation_multiplier": 1.0,
}
MODEL_PARAMETERS = {
    "matching_timeout_minutes": TIMEOUT,
    "delivery_minimum_fee": str(DELIVERY_MINIMUM_FEE),
    "delivery_fee_per_km": str(DELIVERY_FEE_PER_KM),
    **preparation_and_value_parameters(),
    "emission_factors_g_per_km": {name: str(factor) for name, factor in EMISSION_FACTORS_G_PER_KM.items()},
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
    *TOTAL_EMISSION_COLUMNS,
    *PILOT_METRICS,
)


def factorial_conditions() -> list[dict]:
    """Return the nine integrated cells of the balanced 3 x 3 design."""
    products = itertools.product(*FACTOR_LEVELS.values())
    return [{"scenario_id": index, **dict(zip(FACTOR_LEVELS, levels))}
            for index, levels in enumerate(products, 1)]


def _request_rows(model: IntegratedDeliveryModel) -> list[dict]:
    requests = {}
    for order in model.orders.values():
        requests.setdefault(order.request_id, []).append(order)
    expected_count = 2 if model.config.delivery_mode == "separated" else 1
    minutes_per_tick = 60 / TICKS_PER_HOUR
    rows = []
    for request_id, orders in requests.items():
        created_tick = min(order.created_tick for order in orders)
        completed = len(orders) == expected_count and all(
            order.status == OrderStatus.COMPLETED for order in orders
        )
        last_order = max(orders, key=lambda order: order.completed_tick) if completed else None
        completed_tick = last_order.completed_tick if last_order is not None else None
        rows.append({
            "request_id": request_id,
            "completed_request": completed,
            "created_tick": created_tick,
            "completed_tick": completed_tick,
            "lead_time_minutes": (
                (completed_tick - created_tick) * minutes_per_tick if completed else None
            ),
            "last_completed_order_id": last_order.order_id if last_order is not None else None,
            "last_order_assigned_tick": last_order.assigned_tick if last_order is not None else None,
        })
    return rows


def _metric_values(summary: dict, model: IntegratedDeliveryModel, requests: list[dict]) -> dict:
    if summary["generated_orders"] <= 0:
        raise ValueError("A complete experiment run must generate orders.")
    utilization = summary["driver_utilization"]
    settled = [order for order in model.orders.values() if order.settled]
    values = {
        **summary,
        "driver_matching_time_minutes": summary["platform_matching_time_minutes"],
        "driver_utilization_pct": None if utilization is None else utilization * 100,
        "total_delivery_fee_rp": sum(order.delivery_fee for order in settled),
        "total_driver_distance_km": summary["travel_distance_km"],
        "completed_request_count": sum(row["completed_request"] for row in requests),
        "total_customer_lead_time_minutes": sum(
            row["lead_time_minutes"] for row in requests if row["completed_request"]
        ),
        "completed_food_component_count": sum(order.food is not None for order in settled),
        "completed_grocery_component_count": sum(order.grocery is not None for order in settled),
        "total_customer_payment_rp": sum(order.customer_payment for order in settled),
        "total_merchant_payout_rp": summary["restaurant_revenue"] + summary["store_revenue"],
        "driver_delivery_fee_share": DRIVER_DELIVERY_FEE_SHARE,
        "fuel_cost_per_km_rp": model.config.fuel_cost_per_km_rp,
        "co2e_factor_g_per_km": EMISSION_FACTORS_G_PER_KM["co2e"],
    }
    return {name: values[name] for name in DEPENDENT_VARIABLES}


def _write_csv(path: Path, rows: list[dict], columns: tuple[str, ...]) -> None:
    with path.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=columns)
        writer.writeheader()
        writer.writerows(rows)


def _engine_store_selection(store_selection: str) -> str:
    return {"near_customer": "nearest_customer",
            "near_restaurant": "nearest_restaurant",
            "no_restriction": "uniform"}[store_selection]


def run_comparison(args) -> Path:
    stage_one_path = Path(args.stage_one_metadata).resolve()
    with stage_one_path.open(encoding="utf-8") as handle:
        stage_one = json.load(handle)
    if stage_one.get("design") != STAGE_ONE_DESIGN or not stage_one.get("runs"):
        raise ValueError("Provide metadata.json from a completed stage 1 experiment.")
    if stage_one.get("model_parameters") != MODEL_PARAMETERS:
        raise ValueError("Stage 1 must use the current matching, preparation, item value, delivery tariff, and emission parameters.")
    expected_conditions = {row["scenario_id"]: row for row in factorial_conditions()}
    selected = []
    for scenario_id in STAGE_TWO_SCENARIO_IDS:
        expected = expected_conditions[scenario_id]
        condition = next((row for row in stage_one["conditions"]
                          if row["scenario_id"] == scenario_id), None)
        if (condition is None
                or condition.get("store_selection") != expected["store_selection"]
                or condition.get("pickup_order") != expected["pickup_order"]):
            raise ValueError(f"Stage 1 scenario {scenario_id} must use "
                             f"{expected['store_selection']}, {expected['pickup_order']}.")
        selected.append(condition)

    conditions = [
        {"scenario_id": index, "service_configuration": f"Integrated_{row['scenario_id']}",
         "stage_one_scenario_id": row["scenario_id"], "delivery_mode": "integrated",
         "store_selection": row["store_selection"], "pickup_order": row["pickup_order"]}
        for index, row in enumerate(selected, 1)
    ]
    conditions.append({
        "scenario_id": len(conditions) + 1, "service_configuration": "Separated",
        "stage_one_scenario_id": None, "delivery_mode": "separated",
        "store_selection": "no_restriction", "pickup_order": "grocery_first",
    })
    factor_levels = {"service_configuration": tuple(row["service_configuration"] for row in conditions)}
    seeds = range(STAGE_TWO_SEED_START,
                  STAGE_TWO_SEED_START + len(conditions) * args.replications)
    if set(seeds).intersection(record["seed"] for record in stage_one["runs"]):
        raise ValueError("Stage 2 seeds overlap stage 1; seed 501 must start a fresh range.")
    stage_one_fixed = stage_one.get("fixed_parameters", {})
    if any(stage_one_fixed.get(name) != value or name not in stage_one_fixed
           for name, value in FIXED_PARAMETERS.items()):
        raise ValueError("Stage 1 must use the current fixed experiment parameters.")
    fixed = {name: stage_one_fixed[name] for name in FIXED_PARAMETERS}
    return _run_experiment(
        args.replications, args.output_dir, Path(stage_one["demand_csv"]), conditions,
        factor_levels, fixed, STAGE_TWO_DESIGN,
        seed_start=STAGE_TWO_SEED_START,
        selection={"stage_one_metadata": str(stage_one_path), "conditions": selected},
    )


def _run_experiment(replications: int, output_dir: Path | None, demand_csv: Path,
                    conditions: list[dict], factor_levels: dict, fixed: dict,
                    design: str, seed_start: int, selection: dict | None = None) -> Path:
    if replications < 1:
        raise ValueError("At least one replication is required.")
    total_runs = len(conditions) * replications
    columns = ("scenario_id", "seed_id", *factor_levels, *DEPENDENT_VARIABLES)
    output = (Path(output_dir) if output_dir else
              PROJECT_ROOT / "output" / "experiments" / "custom_trials" /
              f"driver_revenue_components_{datetime.now(timezone.utc):%Y%m%dT%H%M%S%fZ}")
    output.mkdir(parents=True, exist_ok=False)

    rows = []
    seed_manifest = []
    detail_writers = {}
    with (ExitStack() as stack,
          tqdm(total=total_runs, desc="EXPERIMENT", unit="run", dynamic_ncols=True) as progress):
        for condition in conditions:
            factors = {name: condition[name] for name in factor_levels}
            parameters = {**fixed, **{name: condition[name]
                          for name in ("delivery_mode", "store_selection", "pickup_order")
                          if name in condition}}
            parameters["store_selection"] = _engine_store_selection(parameters["store_selection"])
            for _ in range(replications):
                seed = seed_start + len(seed_manifest)
                progress.set_postfix(scenario=condition["scenario_id"], seed_id=seed,
                                     seed=seed, refresh=True)
                scenario = build_experiment_scenario(
                    seed, demand_csv, fixed["daily_customers"], fixed["num_drivers"],
                    fixed["num_restaurants"], fixed["num_stores"],
                )
                config = SimulationConfig(
                    p_integration=float(parameters["delivery_mode"] == "integrated"),
                    seed=seed, demand_csv=demand_csv, **parameters,
                )
                model = IntegratedDeliveryModel(config, scenario=scenario)
                summary = model.run()
                requests = _request_rows(model)
                identifiers = {
                    "scenario_id": condition["scenario_id"],
                    "seed_id": seed,
                    **factors,
                }
                rows.append({**identifiers, **_metric_values(summary, model, requests)})
                details = {
                    "requests.csv": requests,
                    "orders.csv": (model._order_row(order) for order in model.orders.values()),
                    "drivers.csv": (model._driver_row(driver) for driver in model.drivers),
                    "merchants.csv": (
                        model._merchant_row(merchant) for merchant in (*model.restaurants, *model.stores)
                    ),
                }
                for filename, records in details.items():
                    for record in records:
                        if filename not in detail_writers:
                            handle = stack.enter_context(
                                (output / filename).open("w", newline="", encoding="utf-8")
                            )
                            writer = csv.DictWriter(handle, fieldnames=[*identifiers, *record])
                            writer.writeheader()
                            detail_writers[filename] = writer
                        detail_writers[filename].writerow({**identifiers, **record})
                seed_manifest.append({"scenario_id": condition["scenario_id"],
                                      "seed_id": seed, "seed": seed})
                progress.update(1)

    _write_csv(output / "experiment_results.csv", rows, columns)
    metadata = {
        "design": design,
        "result_columns": columns,
        "factor_levels": factor_levels,
        "conditions": conditions,
        "dependent_variables": DEPENDENT_VARIABLES,
        "pilot_metric_definitions": PILOT_METRICS,
        "detail_columns": {name: writer.fieldnames for name, writer in detail_writers.items()},
        "minutes_per_tick": 60 / TICKS_PER_HOUR,
        "fixed_parameters": fixed,
        "model_parameters": MODEL_PARAMETERS,
        "demand_csv": str(Path(demand_csv).resolve()),
        "seed_start": seed_start,
        "replications_per_condition": replications,
        "seed_id_equals_random_seed": True,
        "unique_seed_per_run": True,
        "runs": seed_manifest,
    }
    if selection is not None:
        metadata["stage_one_selection"] = selection
    with (output / "metadata.json").open("w", encoding="utf-8") as handle:
        json.dump(metadata, handle, indent=2, default=str)
    return output


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(
        description="Compare Integrated 5 and Separated, recording all KPI inputs and details.")
    parser.add_argument("--replications", type=int, default=PILOT_REPLICATIONS,
                        help=f"Replications per scenario (default: {PILOT_REPLICATIONS}).")
    parser.add_argument("--output-dir", type=Path)
    parser.add_argument("--stage-one-metadata", type=Path, default=DEFAULT_STAGE_ONE_METADATA,
                        help="Completed stage 1 metadata.json used to select Integrated 5.")
    args = parser.parse_args(argv)
    try:
        output = run_comparison(args)
    except (ValueError, OSError) as exc:
        parser.error(str(exc))
    print(output)


if __name__ == "__main__":
    main()
