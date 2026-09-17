"""Paired food-only/integrated replications and integration-probability sensitivity.

Example:
    python -B src/simulation_experiments.py --p-integrated 0.5 --replications 30 --sensitivity
"""

from __future__ import annotations

import argparse
import csv
import hashlib
import json
import math
from dataclasses import asdict
from datetime import datetime, timezone
from decimal import Decimal
from pathlib import Path
from uuid import uuid4

import numpy as np

if __package__:
    from .simulation_engine import (DEFAULT_DEMAND_CSV, ROOT, IntegratedDeliveryModel,
                                    SimulationConfig, build_experiment_scenario)
else:
    from simulation_engine import (DEFAULT_DEMAND_CSV, ROOT, IntegratedDeliveryModel,
                                   SimulationConfig, build_experiment_scenario)


METRICS = (
    "completion_rate", "mean_completion_ticks", "mean_food_pickup_wait_ticks",
    "platform_revenue_per_order", "driver_revenue_per_order",
    "merchant_revenue_per_order", "driver_profit_per_order",
    "emission_units_per_order", "emission_units_per_completed_order",
)
PRIMARY_METRICS = (
    "completion_rate", "mean_completion_ticks", "mean_food_pickup_wait_ticks",
    "platform_revenue_per_order", "emission_units_per_order",
)


def _metric_values(summary: dict) -> dict[str, float | None]:
    generated = summary["generated_orders"]
    completed = summary["completed_orders"]
    if generated <= 0:
        raise ValueError("A complete experiment run must generate orders.")
    return {
        "completion_rate": completed / generated,
        "mean_completion_ticks": summary["mean_completion_total_ticks"],
        "mean_food_pickup_wait_ticks": summary["mean_food_pickup_wait_ticks"],
        "platform_revenue_per_order": float(Decimal(summary["platform_revenue"]) / generated),
        "driver_revenue_per_order": float(Decimal(summary["driver_revenue"]) / generated),
        "merchant_revenue_per_order": float(Decimal(summary["merchant_revenue"]) / generated),
        "driver_profit_per_order": float(Decimal(summary["driver_profit"]) / generated),
        "emission_units_per_order": summary["emission_units"] / generated,
        "emission_units_per_completed_order": (summary["emission_units"] / completed
                                                if completed else None),
    }


def _write_csv(path: Path, rows: list[dict], columns: list[str]) -> None:
    with path.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=columns)
        writer.writeheader()
        writer.writerows(rows)


def _read_probabilities(args: argparse.Namespace) -> list[float]:
    if not math.isfinite(args.p_integrated) or not 0 < args.p_integrated <= 1:
        raise ValueError("--p-integrated must be finite and greater than 0, up to 1.")
    probabilities = {0.0, args.p_integrated}
    if args.sensitivity:
        for token in args.p_values.split(","):
            try:
                value = float(token.strip())
            except ValueError as exc:
                raise ValueError(f"Invalid sensitivity probability: {token!r}") from exc
            if not math.isfinite(value) or not 0 <= value <= 1:
                raise ValueError("Sensitivity probabilities must be finite values in [0,1].")
            probabilities.add(value)
    return sorted(probabilities)


def _bootstrap_interval(differences: list[float], seed: int) -> tuple[float | None, float | None]:
    """Percentile interval for the mean, resampling complete replication pairs."""
    if len(differences) < 2:
        return None, None
    values = np.asarray(differences, dtype=float)
    rng = np.random.default_rng(seed)
    indices = rng.integers(0, len(values), size=(10000, len(values)))
    means = values[indices].mean(axis=1)
    lower, upper = np.quantile(means, [0.025, 0.975])
    return float(lower), float(upper)


def _file_sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def run_experiment(args: argparse.Namespace) -> Path:
    if args.replications < 2:
        raise ValueError("At least two replications are required for a paired interval.")
    if args.seed_start < 0:
        raise ValueError("--seed-start must be nonnegative.")
    probabilities = _read_probabilities(args)
    demand_csv = Path(args.demand_csv).expanduser().resolve()
    if not demand_csv.is_file():
        raise ValueError(f"Demand CSV does not exist: {demand_csv}")
    output_dir = (Path(args.output_dir).expanduser().resolve() if args.output_dir else
                  ROOT / "output" / "experiments" /
                  f"experiment_{datetime.now(timezone.utc):%Y%m%dT%H%M%S}_{uuid4().hex[:8]}")
    if output_dir.exists() and (not output_dir.is_dir() or any(output_dir.iterdir())):
        raise FileExistsError(f"Output directory must be new or empty: {output_dir}")
    if args.visualize_replication is not None and not 1 <= args.visualize_replication <= args.replications:
        raise ValueError("--visualize-replication must identify one requested replication.")
    output_dir.mkdir(parents=True, exist_ok=True)
    scenarios_dir = output_dir / "scenarios"
    runs_dir = output_dir / "runs"
    scenarios_dir.mkdir()
    runs_dir.mkdir()

    raw_rows: list[dict] = []
    pair_rows: list[dict] = []
    scenario_records: list[dict] = []
    visualize_scenario = None
    for replication in range(1, args.replications + 1):
        seed = args.seed_start + replication - 1
        scenario = build_experiment_scenario(seed, demand_csv)
        scenario_name = f"rep_{replication:03d}"
        scenario_path = scenarios_dir / f"{scenario_name}.json"
        scenario_path.write_text(json.dumps(asdict(scenario), indent=2) + "\n", encoding="utf-8")
        scenario_records.append({"replication": replication, "seed": seed,
                                 "sha256": scenario.sha256,
                                 "path": str(scenario_path.relative_to(output_dir))})
        if replication == args.visualize_replication:
            visualize_scenario = scenario
        by_probability = {}
        for probability in probabilities:
            config = SimulationConfig(probability, seed, demand_csv)
            model = IntegratedDeliveryModel(config, scenario=scenario)
            summary = model.run()
            if args.summary_only:
                run_path = None
            else:
                probability_label = str(probability).replace(".", "_")
                run_path = model.export_results(runs_dir / scenario_name / f"p_{probability_label}")
            metrics = _metric_values(summary)
            row = {"replication": replication, "seed": seed, "scenario_sha256": scenario.sha256,
                   "p_integration": probability,
                   "run_dir": str(run_path.relative_to(output_dir)) if run_path else "",
                   "generated_orders": summary["generated_orders"],
                   "integrated_orders": summary["integrated_orders"],
                   "completed_orders": summary["completed_orders"],
                   "cancelled_orders": summary["cancelled_orders"],
                   "active_orders": summary["active_orders"], **metrics}
            row["observed_completion_ticks_count"] = summary["observed_completion_total_ticks_count"]
            row["observed_food_pickup_wait_ticks_count"] = summary["observed_food_pickup_wait_ticks_count"]
            raw_rows.append(row)
            by_probability[probability] = row
        baseline = by_probability[0.0]
        for probability in probabilities:
            if probability == 0:
                continue
            treatment = by_probability[probability]
            pair_row = {"replication": replication, "seed": seed,
                        "scenario_sha256": scenario.sha256,
                        "p_integration": probability,
                        "primary_comparison": probability == args.p_integrated}
            for metric in METRICS:
                before, after = baseline[metric], treatment[metric]
                pair_row[f"baseline_{metric}"] = before
                pair_row[f"integrated_{metric}"] = after
                pair_row[f"delta_{metric}"] = (after - before
                                                if before is not None and after is not None else None)
            pair_rows.append(pair_row)
        print(f"Replication {replication}/{args.replications}: seed {seed}, "
              f"p=0 completed {baseline['completed_orders']}, "
              f"p={args.p_integrated:g} completed {by_probability[args.p_integrated]['completed_orders']}")

    raw_columns = list(raw_rows[0])
    pair_columns = list(pair_rows[0])
    _write_csv(output_dir / "run_summaries.csv", raw_rows, raw_columns)
    _write_csv(output_dir / "paired_differences.csv", pair_rows, pair_columns)
    statistical_rows = []
    for probability in probabilities:
        if probability == 0:
            continue
        probability_pairs = [row for row in pair_rows if row["p_integration"] == probability]
        for metric_index, metric in enumerate(METRICS):
            differences = [row[f"delta_{metric}"] for row in probability_pairs
                           if row[f"delta_{metric}"] is not None]
            lower, upper = _bootstrap_interval(differences, 9_170_000 + metric_index +
                                               int(probability * 1_000_000))
            statistical_rows.append({
                "p_integration": probability, "metric": metric,
                "primary_metric": metric in PRIMARY_METRICS,
                "observed_pairs": len(differences),
                "mean_delta": float(np.mean(differences)) if differences else None,
                "ci95_lower": lower, "ci95_upper": upper,
            })
    _write_csv(output_dir / "paired_statistics.csv", statistical_rows, list(statistical_rows[0]))

    manifest = {
        "created_at_utc": datetime.now(timezone.utc).isoformat(),
        "baseline_p": 0.0, "integrated_p": args.p_integrated,
        "probabilities": probabilities, "sensitivity": args.sensitivity,
        "replications": args.replications, "seed_start": args.seed_start,
        "demand_csv": str(demand_csv), "demand_sha256": _file_sha256(demand_csv),
        "engine_sha256": _file_sha256(Path(__file__).with_name("simulation_engine.py")),
        "controller_sha256": _file_sha256(Path(__file__)),
        "scenario_records": scenario_records,
        "primary_metrics": list(PRIMARY_METRICS),
        "statistics": "integrated minus p=0 within each scenario; 10000 paired bootstrap resamples, percentile 95% interval",
        "interpretation": "Grocery demand exists only for integrated orders; integrated route is store-restaurant-customer.",
    }
    (output_dir / "manifest.json").write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")

    if visualize_scenario is not None:
        if __package__:
            from .simulation_visualizer import GridVisualizer
        else:
            from simulation_visualizer import GridVisualizer
        probability = 0.0 if args.visualize_condition == "baseline" else args.p_integrated
        model = IntegratedDeliveryModel(
            SimulationConfig(probability, visualize_scenario.seed, demand_csv),
            scenario=visualize_scenario,
        )
        GridVisualizer(model, interval_ms=args.interval_ms,
                       output_dir=output_dir / "visualized_run").run()
    return output_dir


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(description="Run paired ABM replications and optional p sensitivity.")
    parser.add_argument("--p-integrated", type=float, required=True,
                        help="Empirical integration probability; 0 < p <= 1.")
    parser.add_argument("--replications", type=int, default=30)
    parser.add_argument("--seed-start", type=int, default=42)
    parser.add_argument("--demand-csv", type=Path, default=DEFAULT_DEMAND_CSV)
    parser.add_argument("--output-dir", type=Path)
    parser.add_argument("--sensitivity", action="store_true")
    parser.add_argument("--p-values", default="0,0.25,0.5,0.75,1",
                        help="Comma-separated sensitivity grid; baseline and empirical p are always included.")
    parser.add_argument("--summary-only", action="store_true",
                        help="Skip detailed seven-file exports for each run.")
    parser.add_argument("--visualize-replication", type=int,
                        help="After the batch, display this one-based replication in the existing visualizer.")
    parser.add_argument("--visualize-condition", choices=("baseline", "integrated"),
                        default="integrated")
    parser.add_argument("--interval-ms", type=int, default=50)
    args = parser.parse_args(argv)
    try:
        destination = run_experiment(args)
    except (ValueError, OSError) as exc:
        parser.error(str(exc))
    print(f"Experiment results: {destination}")


if __name__ == "__main__":
    main()
