"""Unified factorial experiment with paired food-only controls.

Run: python -B src/simulation_experiments.py --replications 30
Exports two wide result tables and one paired table for each of 18 metrics.
Statistical analysis is intentionally outside the simulation controller.
"""
from __future__ import annotations

import argparse
import csv
import itertools
from datetime import datetime, timezone
from decimal import Decimal, InvalidOperation
from pathlib import Path

from tqdm import tqdm

if __package__:
    from .simulation_engine import (DEFAULT_DEMAND_CSV, IntegratedDeliveryModel,
                                    SimulationConfig, build_experiment_scenario)
    from .simulation_parameters import (DEFAULT_REPLICATIONS, DEFAULT_SEED,
        POLICY_FIXED_STORE_SELECTION, POLICY_FIXED_PICKUP_ORDER,
        POLICY_FIXED_MAX_EXTRA_SERVICE_TICKS)
else:
    from simulation_engine import (DEFAULT_DEMAND_CSV, IntegratedDeliveryModel,
                                   SimulationConfig, build_experiment_scenario)
    from simulation_parameters import (DEFAULT_REPLICATIONS, DEFAULT_SEED,
        POLICY_FIXED_STORE_SELECTION, POLICY_FIXED_PICKUP_ORDER,
        POLICY_FIXED_MAX_EXTRA_SERVICE_TICKS)


FIXED_ORDER_PRIORITY = "nearest"
FIXED_POLICY = {
    "order_priority": FIXED_ORDER_PRIORITY,
    "store_selection": POLICY_FIXED_STORE_SELECTION,
    "pickup_order": POLICY_FIXED_PICKUP_ORDER,
    "max_extra_service_ticks": POLICY_FIXED_MAX_EXTRA_SERVICE_TICKS,
}
CONTEXT = {
    "daily_customers": (225, 300, 375),
    "num_drivers": (9, 12, 15),
    "num_restaurants": (38, 50, 62),
    "num_stores": (11, 15, 19),
}
FACTOR_NAMES = tuple(CONTEXT)
BASELINE_FACTOR_NAMES = FACTOR_NAMES[:-1]
REF = {"p_integration": 0.44, "daily_customers": 300, "num_drivers": 12,
       "num_restaurants": 50, "num_stores": 15}


PRODUCTIVITY_METRICS = (
    "customer_lead_time_minutes", "customer_search_time_minutes",
    "customer_total_price_rp", "customer_delivery_fee_rp",
    "driver_idle_time_minutes", "driver_travel_time_minutes",
    "driver_merchant_wait_time_minutes", "driver_total_revenue_rp", "driver_fuel_cost_rp",
    "driver_completion_rate_pct", "driver_cancellation_rate_pct",
    "restaurant_handover_time_minutes", "restaurant_total_revenue_rp",
    "store_handover_time_minutes", "store_total_revenue_rp",
    "platform_matching_time_minutes", "platform_revenue_rp",
)
EMISSION_METRICS = ("total_emission_g_co2",)
EXPERIMENT_METRICS = PRODUCTIVITY_METRICS + EMISSION_METRICS

RESULT_COLUMNS = ("scenario_id", *FACTOR_NAMES, *EXPERIMENT_METRICS)
PAIRED_COLUMNS = (
    "scenario_id", *FACTOR_NAMES, "food_only", "integration", "difference",
)


def _metric_values(summary: dict, _num_drivers: int | None = None) -> dict:
    """Export the productivity/emission table; retain unrounded Decimal values."""
    if summary["generated_orders"] <= 0:
        raise ValueError("A complete experiment run must generate orders.")
    return {metric: summary[metric] for metric in EXPERIMENT_METRICS}


def _write(path: Path, rows: list[dict], columns: tuple[str, ...]):
    with path.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=columns)
        writer.writeheader()
        writer.writerows(rows)


def _factorial_conditions() -> list[dict]:
    """Return 81 integration scenarios linked to 27 unique food-only controls."""
    baseline_ids: dict[tuple[int, ...], str] = {}
    conditions = []
    level_product = itertools.product(*(CONTEXT[factor] for factor in FACTOR_NAMES))
    for scenario_number, values in enumerate(level_product, 1):
        context = dict(zip(FACTOR_NAMES, values))
        baseline_key = tuple(context[factor] for factor in BASELINE_FACTOR_NAMES)
        baseline_id = baseline_ids.setdefault(
            baseline_key, f"B{len(baseline_ids) + 1:03d}")
        conditions.append({
            "condition_id": f"S{scenario_number:03d}",
            "baseline_id": baseline_id,
            **context,
        })
    return conditions


def _food_only_conditions(conditions: list[dict]) -> list[dict]:
    """Deduplicate food-only controls because Store count is not applicable."""
    baselines = {}
    for condition in conditions:
        baselines.setdefault(condition["baseline_id"], {
            "baseline_id": condition["baseline_id"],
            **{factor: condition[factor] for factor in BASELINE_FACTOR_NAMES},
            "num_stores": REF["num_stores"],
        })
    return list(baselines.values())


def _difference(integration, food_only):
    if integration is None or food_only is None:
        return None
    try:
        return Decimal(str(integration)) - Decimal(str(food_only))
    except (InvalidOperation, TypeError, ValueError):
        return float(integration) - float(food_only)


def _scenario_id(replication: int, condition_id: str) -> str:
    return f"R{replication:02d}_{condition_id}"


def _build_output_rows(conditions: list[dict], replications: int,
                       integrated: dict, food_only: dict):
    """Expand 27 controls to the 81-row presentation grid and build paired tables."""
    integrated_rows = []
    food_only_rows = []
    paired_rows = {metric: [] for metric in EXPERIMENT_METRICS}
    for replication in range(1, replications + 1):
        for condition in conditions:
            scenario_id = _scenario_id(replication, condition["condition_id"])
            context = {factor: condition[factor] for factor in FACTOR_NAMES}
            integrated_metrics = integrated[(replication, condition["condition_id"])]
            food_only_metrics = food_only[(replication, condition["baseline_id"])]
            integrated_rows.append({
                "scenario_id": scenario_id, **context, **integrated_metrics,
            })
            food_only_rows.append({
                "scenario_id": scenario_id, **context, **food_only_metrics,
            })
            for metric in EXPERIMENT_METRICS:
                paired_rows[metric].append({
                    "scenario_id": scenario_id,
                    **context,
                    "food_only": food_only_metrics[metric],
                    "integration": integrated_metrics[metric],
                    "difference": _difference(
                        integrated_metrics[metric], food_only_metrics[metric]),
                })
    return food_only_rows, integrated_rows, paired_rows


def run(args):
    if args.replications < 1:
        raise ValueError("At least one replication is required.")
    if args.seed_start < 0:
        raise ValueError("seed_start must be a nonnegative integer.")

    conditions = _factorial_conditions()
    baselines = _food_only_conditions(conditions)
    total_runs = args.replications * (len(conditions) + len(baselines))
    output = (Path(args.output_dir) if args.output_dir else
              Path("output/experiments") /
              f"factorial_experiment_{datetime.now(timezone.utc):%Y%m%dT%H%M%S}")
    output.mkdir(parents=True, exist_ok=False)

    integrated_results = {}
    food_only_results = {}
    with tqdm(total=total_runs, desc="EXPERIMENT", unit="run", dynamic_ncols=True) as progress:
        for replication in range(1, args.replications + 1):
            seed = args.seed_start + replication - 1
            scenario = build_experiment_scenario(
                seed, args.demand_csv,
                max(CONTEXT["daily_customers"]), max(CONTEXT["num_drivers"]),
                max(CONTEXT["num_restaurants"]), max(CONTEXT["num_stores"]),
            )
            for condition in conditions:
                progress.set_postfix(rep=f"{replication}/{args.replications}", seed=seed,
                                     scenario=condition["condition_id"], refresh=True)
                config = SimulationConfig(
                    REF["p_integration"], seed=seed, demand_csv=args.demand_csv,
                    **{factor: condition[factor] for factor in FACTOR_NAMES}, **FIXED_POLICY,
                )
                summary = IntegratedDeliveryModel(config, scenario=scenario).run()
                integrated_results[(replication, condition["condition_id"])] = (
                    _metric_values(summary, condition["num_drivers"]))
                progress.update(1)
            for baseline in baselines:
                progress.set_postfix(rep=f"{replication}/{args.replications}", seed=seed,
                                     scenario=baseline["baseline_id"], refresh=True)
                config = SimulationConfig(
                    0.0, seed=seed, demand_csv=args.demand_csv,
                    **{factor: baseline[factor] for factor in FACTOR_NAMES}, **FIXED_POLICY,
                )
                summary = IntegratedDeliveryModel(config, scenario=scenario).run()
                food_only_results[(replication, baseline["baseline_id"])] = (
                    _metric_values(summary, baseline["num_drivers"]))
                progress.update(1)

    food_only_rows, integrated_rows, paired_rows = _build_output_rows(
        conditions, args.replications, integrated_results, food_only_results)
    _write(output / "food-only_results.csv", food_only_rows, RESULT_COLUMNS)
    _write(output / "integration_results.csv", integrated_rows, RESULT_COLUMNS)
    for metric in EXPERIMENT_METRICS:
        _write(output / f"paired_results_{metric}.csv",
               paired_rows[metric], PAIRED_COLUMNS)
    return output


def main(argv: list[str] | None = None):
    parser = argparse.ArgumentParser(
        description="Run the unified four-factor experiment with paired food-only controls.")
    parser.add_argument("--replications", type=int, default=DEFAULT_REPLICATIONS)
    parser.add_argument("--seed-start", type=int, default=DEFAULT_SEED)
    parser.add_argument("--demand-csv", type=Path, default=DEFAULT_DEMAND_CSV)
    parser.add_argument("--output-dir", type=Path)
    args = parser.parse_args(argv)
    print(run(args))


if __name__ == "__main__":
    main()
