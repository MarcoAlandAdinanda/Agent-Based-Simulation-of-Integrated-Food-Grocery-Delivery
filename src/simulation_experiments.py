"""Main 2 x 2 policy DOE, with separately invoked context sensitivity.

Run DOE: python -B src/simulation_experiments.py --replications 30
Only simulation_results.csv is exported.
"""
from __future__ import annotations

import argparse
import csv
import itertools
from datetime import datetime, timezone
from decimal import Decimal
from pathlib import Path

if __package__:
    from .simulation_engine import (DEFAULT_DEMAND_CSV, NUM_DRIVERS, NUM_STORES,
                                    IntegratedDeliveryModel, SimulationConfig,
                                    build_experiment_scenario)
    from .simulation_parameters import (DEFAULT_REPLICATIONS, DEFAULT_SEED,
        POLICY_STORE_SELECTION_LEVELS, POLICY_ORDER_PRIORITY_LEVELS,
        POLICY_FIXED_PICKUP_ORDER, POLICY_FIXED_MAX_EXTRA_SERVICE_TICKS)
else:
    from simulation_engine import (DEFAULT_DEMAND_CSV, NUM_DRIVERS, NUM_STORES,
                                   IntegratedDeliveryModel, SimulationConfig,
                                   build_experiment_scenario)
    from simulation_parameters import (DEFAULT_REPLICATIONS, DEFAULT_SEED,
        POLICY_STORE_SELECTION_LEVELS, POLICY_ORDER_PRIORITY_LEVELS,
        POLICY_FIXED_PICKUP_ORDER, POLICY_FIXED_MAX_EXTRA_SERVICE_TICKS)

POLICY = {
    "store_selection": POLICY_STORE_SELECTION_LEVELS,
    "order_priority": POLICY_ORDER_PRIORITY_LEVELS,
}
FIXED_POLICY = {
    "pickup_order": POLICY_FIXED_PICKUP_ORDER,
    "max_extra_service_ticks": POLICY_FIXED_MAX_EXTRA_SERVICE_TICKS,
}
BASELINE_POLICY = {
    "store_selection": "uniform",
    "max_extra_service_ticks": None,
    "pickup_order": "grocery_first",
    "order_priority": "nearest",
}
CONTEXT = {
    "p_integration": (0.22, 0.44, 0.66),
    "daily_customers": (150, 300, 450),
    "food_preparation_multiplier": (0.75, 1.0, 1.25),
    "grocery_preparation_multiplier": (0.75, 1.0, 1.25),
}
REF = {"p_integration": 0.44, "daily_customers": 300,
       "food_preparation_multiplier": 1.0, "grocery_preparation_multiplier": 1.0}


INTEGRATED_EXPERIENCE_METRICS = (
    "integrated_completion_rate", "mean_integrated_completion_ticks",
    "integrated_cancellation_rate", "integrated_unfinished_rate",
    "mean_integrated_food_pickup_wait_ticks",
    "mean_integrated_grocery_pickup_wait_ticks",
)

def _metric_values(summary: dict, num_drivers: int) -> dict[str, float | None]:
    generated = summary["generated_orders"]
    completed = summary["completed_orders"]
    if generated <= 0:
        raise ValueError("A complete experiment run must generate orders.")
    return {
        "service_units_per_driver_hour": summary["service_units_per_driver_hour"],
        "service_units_per_busy_driver_hour": summary["service_units_per_busy_driver_hour"],
        "service_units_per_km": summary["service_units_per_km"],
        "food_completion_rate": summary["food_completion_rate"],
        "food_cancellation_rate": summary["food_cancellation_rate"],
        "food_unfinished_rate": summary["food_unfinished_rate"],
        "mean_food_completion_ticks": summary["mean_food_completion_ticks"],
        "mean_food_post_pickup_delivery_ticks": summary["mean_food_post_pickup_delivery_ticks"],
        **{metric: summary[metric] for metric in INTEGRATED_EXPERIENCE_METRICS},
        "mean_food_pickup_wait_ticks": summary["mean_food_pickup_wait_ticks"],
        "platform_revenue_per_order": float(Decimal(summary["platform_revenue"]) / generated),
        "driver_revenue_per_order": float(Decimal(summary["driver_revenue"]) / generated),
        "merchant_revenue_per_order": float(Decimal(summary["merchant_revenue"]) / generated),
        "driver_profit_per_order": float(Decimal(summary["driver_profit"]) / generated),
        "emission_intensity_per_service_unit": summary["emission_intensity_per_service_unit"],
        "total_emission_units": summary["emission_units"],
        "emission_units_per_order": summary["emission_units"] / generated,
        "emission_units_per_completed_order": (summary["emission_units"] / completed
                                                if completed else None),
        "driver_utilization": summary["driver_utilization"],
        "driver_profit_per_driver": float(Decimal(summary["driver_profit"]) / num_drivers),
    }


def _write(path: Path, rows: list[dict]):
    with path.open("w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=list(rows[0]))
        writer.writeheader(); writer.writerows(rows)

def _policies():
    keys = tuple(POLICY)
    for values in itertools.product(*(POLICY[k] for k in keys)):
        yield {**dict(zip(keys, values)), **FIXED_POLICY}

def _conditions(mode: str):
    if mode == "doe":
        return [("doe", dict(REF), p) for p in _policies()]
    rows = [("reference", dict(REF), {})]
    for factor, levels in CONTEXT.items():
        for value in levels:
            if value == REF[factor]: continue
            context = dict(REF); context[factor] = value
            rows.append((factor, context, {}))
    return rows

def run(args):
    if args.replications < 1: raise ValueError("At least one replication is required.")
    if args.seed_start < 0: raise ValueError("seed_start must be a nonnegative integer.")
    if args.mode == "sensitivity":
        missing = [name for name in POLICY
                   if getattr(args, name) is None]
        if missing:
            options = ", ".join(f"--{name.replace('_', '-')}" for name in missing)
            raise ValueError(f"Sensitivity requires an explicitly selected DOE policy: {options}.")
        policy_values = {name: getattr(args, name) for name in POLICY}
        invalid = [name for name, value in policy_values.items() if value not in POLICY[name]]
        if invalid:
            raise ValueError("Sensitivity policy values must be selected from the DOE levels: "
                             + ", ".join(invalid) + ".")
    policy = {**{name: getattr(args, name) for name in POLICY}, **FIXED_POLICY}
    if args.mode == "doe":
        cases = [(f"policy_{i:02d}", ctx, p) for i, (_, ctx, p) in enumerate(_conditions("doe"), 1)]
        policy_ids = {name: f"P{i:02d}" for i, (name, _, _) in enumerate(cases, 1)}
    else:
        cases = [(f"context_{i:02d}_{factor}", ctx, policy)
                 for i, (factor, ctx, _) in enumerate(_conditions("sensitivity"), 1)]
        policy_ids = {name:"P_SELECTED" for name, _, _ in cases}
    out = Path(args.output_dir) if args.output_dir else Path("output/experiments") / f"policy_{args.mode}_{datetime.now(timezone.utc):%Y%m%dT%H%M%S}"
    out.mkdir(parents=True, exist_ok=False)
    raw = []
    for rep in range(args.replications):
        seed = args.seed_start + rep
        max_demand = max(ctx["daily_customers"] for _, ctx, _ in cases)
        scenario = build_experiment_scenario(seed, args.demand_csv, max_demand, NUM_DRIVERS, NUM_STORES)
        specs = [(name, ctx, pol, ctx["p_integration"]) for name, ctx, pol in cases]
        # Share one p=0 baseline for DOE; context sensitivity pairs each distinct non-p context.
        baselines = {}
        for case_name, ctx, pol in cases:
            bkey = tuple((k, ctx[k]) for k in ("daily_customers", "food_preparation_multiplier", "grocery_preparation_multiplier"))
            baseline_policy = BASELINE_POLICY if args.mode == "doe" else pol
            baselines.setdefault(bkey, (f"baseline_{len(baselines)+1:02d}",
                                        {**ctx, "p_integration": 0.0}, baseline_policy))
        for _, (bname, bctx, bpol) in baselines.items():
            specs.append((bname, bctx, bpol, 0.0))
        for name, ctx, pol, p in specs:
            config = SimulationConfig(p, seed=seed, demand_csv=args.demand_csv,
                daily_customers=ctx["daily_customers"], num_drivers=NUM_DRIVERS, num_stores=NUM_STORES,
                food_preparation_multiplier=ctx["food_preparation_multiplier"],
                grocery_preparation_multiplier=ctx["grocery_preparation_multiplier"],
                store_selection=pol["store_selection"], pickup_order=pol["pickup_order"],
                max_extra_service_ticks=pol["max_extra_service_ticks"],
                order_priority=pol["order_priority"])
            summary = IntegratedDeliveryModel(config, scenario=scenario).run()
            row = {"replication": rep+1, "seed": seed, "condition": name, "mode": args.mode,
                   "policy_id": "P_BASELINE" if p == 0 else policy_ids[name],
                   **ctx, **pol, **_metric_values(summary, NUM_DRIVERS)}
            raw.append(row)
    _write(out / "simulation_results.csv", raw)
    return out

def main(argv: list[str] | None = None):
    p = argparse.ArgumentParser(description="Run the 2 x 2 policy DOE and export simulation_results.csv.")
    p.add_argument("--mode", choices=("doe", "sensitivity"), default="doe",
                   help="Default: doe. Run sensitivity separately after selecting a policy.")
    p.add_argument("--replications", type=int, default=DEFAULT_REPLICATIONS)
    p.add_argument("--seed-start", type=int, default=DEFAULT_SEED)
    p.add_argument("--demand-csv", type=Path, default=DEFAULT_DEMAND_CSV)
    p.add_argument("--output-dir", type=Path)
    p.add_argument("--store-selection", choices=POLICY["store_selection"])
    p.add_argument("--order-priority", choices=POLICY_ORDER_PRIORITY_LEVELS)
    args = p.parse_args(argv)
    print(run(args))

if __name__ == "__main__": main()
