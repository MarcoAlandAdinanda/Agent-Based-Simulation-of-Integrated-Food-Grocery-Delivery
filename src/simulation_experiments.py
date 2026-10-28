"""Main 2 x 2 service-configuration DOE, with separate context sensitivity.

Run DOE: python -B src/simulation_experiments.py --replications 30
Only simulation_results.csv is exported.
"""
from __future__ import annotations

import argparse
import csv
import itertools
from datetime import datetime, timezone
from pathlib import Path

from tqdm import tqdm

if __package__:
    from .simulation_engine import (DEFAULT_DEMAND_CSV, NUM_DRIVERS, NUM_STORES,
                                    IntegratedDeliveryModel, SimulationConfig,
                                    build_experiment_scenario)
    from .simulation_parameters import (DEFAULT_REPLICATIONS, DEFAULT_SEED,
        POLICY_ORDER_PRIORITY_LEVELS, POLICY_FIXED_STORE_SELECTION,
        POLICY_FIXED_PICKUP_ORDER, POLICY_FIXED_MAX_EXTRA_SERVICE_TICKS)
else:
    from simulation_engine import (DEFAULT_DEMAND_CSV, NUM_DRIVERS, NUM_STORES,
                                   IntegratedDeliveryModel, SimulationConfig,
                                   build_experiment_scenario)
    from simulation_parameters import (DEFAULT_REPLICATIONS, DEFAULT_SEED,
        POLICY_ORDER_PRIORITY_LEVELS, POLICY_FIXED_STORE_SELECTION,
        POLICY_FIXED_PICKUP_ORDER, POLICY_FIXED_MAX_EXTRA_SERVICE_TICKS)

SERVICE_CONFIGURATION_LEVELS = ("food_only", "food_grocery")
FIXED_POLICY = {
    "store_selection": POLICY_FIXED_STORE_SELECTION,
    "pickup_order": POLICY_FIXED_PICKUP_ORDER,
    "max_extra_service_ticks": POLICY_FIXED_MAX_EXTRA_SERVICE_TICKS,
}
CONTEXT = {
    "p_integration": (0.22, 0.44, 0.66),
    "daily_customers": (150, 300, 450),
    "food_preparation_multiplier": (0.75, 1.0, 1.25),
    "grocery_preparation_multiplier": (0.75, 1.0, 1.25),
}
REF = {"p_integration": 0.44, "daily_customers": 300,
       "food_preparation_multiplier": 1.0, "grocery_preparation_multiplier": 1.0}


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


def _metric_values(summary: dict, num_drivers: int) -> dict:
    """Export the productivity/emission table; retain unrounded Decimal values."""
    if summary["generated_orders"] <= 0:
        raise ValueError("A complete experiment run must generate orders.")
    return {metric: summary[metric] for metric in EXPERIMENT_METRICS}


def _write(path: Path, rows: list[dict]):
    with path.open("w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=list(rows[0]))
        writer.writeheader(); writer.writerows(rows)

def _conditions(mode: str):
    if mode == "doe":
        rows = []
        for service_configuration, order_priority in itertools.product(
                SERVICE_CONFIGURATION_LEVELS, POLICY_ORDER_PRIORITY_LEVELS):
            context = dict(REF)
            context["p_integration"] = (0.0 if service_configuration == "food_only"
                                        else REF["p_integration"])
            policy = {**FIXED_POLICY, "order_priority": order_priority}
            rows.append((service_configuration, context, policy))
        return rows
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
        if args.order_priority is None:
            raise ValueError("Sensitivity requires an explicitly selected DOE policy: --order-priority.")
        if args.order_priority not in POLICY_ORDER_PRIORITY_LEVELS:
            raise ValueError("Sensitivity order priority must be selected from the DOE levels.")
    policy = {**FIXED_POLICY, "order_priority": args.order_priority}
    if args.mode == "doe":
        cases = [(f"scenario_{i:02d}", service, ctx, pol)
                 for i, (service, ctx, pol) in enumerate(_conditions("doe"), 1)]
        scenario_ids = {name: f"P{i:02d}" for i, (name, _, _, _) in enumerate(cases, 1)}
    else:
        cases = [(f"context_{i:02d}_{factor}", "food_grocery", ctx, policy)
                 for i, (factor, ctx, _) in enumerate(_conditions("sensitivity"), 1)]
        scenario_ids = {name:"P_SELECTED" for name, _, _, _ in cases}
    specs = [(name, service, ctx, pol, ctx["p_integration"])
             for name, service, ctx, pol in cases]
    if args.mode == "sensitivity":
        # Each distinct non-probability context receives a same-policy food-only pair.
        baselines = {}
        for _, _, ctx, pol in cases:
            bkey = tuple((k, ctx[k]) for k in
                         ("daily_customers", "food_preparation_multiplier",
                          "grocery_preparation_multiplier"))
            baselines.setdefault(
                bkey,
                (f"baseline_{len(baselines)+1:02d}", "food_only",
                 {**ctx, "p_integration": 0.0}, pol),
            )
        for bname, service, bctx, bpol in baselines.values():
            specs.append((bname, service, bctx, bpol, 0.0))
    out = Path(args.output_dir) if args.output_dir else Path("output/experiments") / f"policy_{args.mode}_{datetime.now(timezone.utc):%Y%m%dT%H%M%S}"
    out.mkdir(parents=True, exist_ok=False)
    raw = []
    with tqdm(total=args.replications * len(specs), desc=args.mode.upper(),
              unit="run", dynamic_ncols=True) as progress:
        for rep in range(args.replications):
            seed = args.seed_start + rep
            max_demand = max(ctx["daily_customers"] for _, _, ctx, _ in cases)
            scenario = build_experiment_scenario(seed, args.demand_csv, max_demand, NUM_DRIVERS, NUM_STORES)
            for name, service, ctx, pol, p in specs:
                progress.set_postfix(rep=f"{rep + 1}/{args.replications}", seed=seed,
                                     scenario=scenario_ids[name] if args.mode == "doe" else name,
                                     refresh=True)
                config = SimulationConfig(p, seed=seed, demand_csv=args.demand_csv,
                    daily_customers=ctx["daily_customers"], num_drivers=NUM_DRIVERS, num_stores=NUM_STORES,
                    food_preparation_multiplier=ctx["food_preparation_multiplier"],
                    grocery_preparation_multiplier=ctx["grocery_preparation_multiplier"],
                    store_selection=pol["store_selection"], pickup_order=pol["pickup_order"],
                    max_extra_service_ticks=pol["max_extra_service_ticks"],
                    order_priority=pol["order_priority"])
                summary = IntegratedDeliveryModel(config, scenario=scenario).run()
                row = {"replication": rep+1, "seed": seed,
                       "scenario_id": (scenario_ids[name] if args.mode == "doe" else
                                       ("P_BASELINE" if service == "food_only" else "P_SELECTED")),
                       **(ctx if args.mode == "sensitivity" else {}),
                       "service_configuration": service,
                       "order_priority": pol["order_priority"],
                       **_metric_values(summary, NUM_DRIVERS)}
                raw.append(row)
                progress.update(1)
    _write(out / "simulation_results.csv", raw)
    return out

def main(argv: list[str] | None = None):
    p = argparse.ArgumentParser(description="Run the 2 x 2 service DOE and export simulation_results.csv.")
    p.add_argument("--mode", choices=("doe", "sensitivity"), default="doe",
                   help="Default: doe. Run sensitivity separately after selecting an order priority.")
    p.add_argument("--replications", type=int, default=DEFAULT_REPLICATIONS)
    p.add_argument("--seed-start", type=int, default=DEFAULT_SEED)
    p.add_argument("--demand-csv", type=Path, default=DEFAULT_DEMAND_CSV)
    p.add_argument("--output-dir", type=Path)
    p.add_argument("--order-priority", choices=POLICY_ORDER_PRIORITY_LEVELS)
    args = p.parse_args(argv)
    print(run(args))

if __name__ == "__main__": main()
