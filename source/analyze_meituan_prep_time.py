"""Analyze Meituan's estimated meal-ready timestamp as a time interval.

Run with the conda environment named ``abms``::

    conda run -n abms python source/analyze_meituan_prep_time.py

The interval is estimate_meal_prepare_time - order_push_time. It is NOT an
observed cooking duration: the first field is an estimated ready timestamp.
"""

from __future__ import annotations

import csv
import json
import os
import tempfile
from pathlib import Path

os.environ.setdefault("MPLCONFIGDIR", tempfile.mkdtemp(prefix="meituan-mpl-"))
import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
from scipy import special


ROOT = Path(__file__).resolve().parents[1]
SOURCE = (
    ROOT
    / "dataset/Meituan Dataset/all_waybill_info_meituan_0322.csv"
    / "all_waybill_info_meituan_0322.csv"
)
OUT = ROOT / "output/meituan_prep_analysis"
SEED = 20260918


def collect() -> tuple[np.ndarray, dict[str, int]]:
    """Keep the accepted waybill for each order and preserve all raw timestamps."""
    OUT.mkdir(parents=True, exist_ok=True)
    values: list[float] = []
    counts = {"source_waybills": 0, "accepted_orders": 0, "missing_ready_time": 0, "negative_prebook": 0}
    seen: set[str] = set()
    with SOURCE.open(newline="", encoding="utf-8-sig") as source, (
        OUT / "estimated_meal_ready_intervals.csv"
    ).open("w", newline="", encoding="utf-8") as target:
        reader = csv.DictReader(source)
        writer = csv.writer(target)
        writer.writerow(
            [
                "order_id",
                "waybill_id",
                "is_prebook",
                "platform_order_time",
                "order_push_time",
                "estimate_meal_prepare_time",
                "estimated_ready_offset_seconds",
                "status",
            ]
        )
        for row in reader:
            counts["source_waybills"] += 1
            if row["is_courier_grabbed"] != "1":
                continue
            order_id = row["order_id"]
            if order_id in seen:
                raise ValueError(f"Multiple accepted waybills for order {order_id}")
            seen.add(order_id)
            counts["accepted_orders"] += 1
            ready = int(row["estimate_meal_prepare_time"])
            push = int(row["order_push_time"])
            if ready == 0:
                offset: int | str = ""
                status = "missing"
                counts["missing_ready_time"] += 1
            else:
                offset = ready - push
                values.append(offset / 60.0)
                status = "negative" if offset < 0 else "zero" if offset == 0 else "positive"
                if status == "negative" and row["is_prebook"] == "1":
                    counts["negative_prebook"] += 1
            writer.writerow(
                [
                    order_id,
                    row["waybill_id"],
                    row["is_prebook"],
                    row["platform_order_time"],
                    push,
                    ready,
                    offset,
                    status,
                ]
            )
    return np.asarray(values, dtype=np.float64), counts


def describe(x: np.ndarray) -> dict[str, float | int]:
    q = np.percentile(x, [0, 1, 5, 25, 50, 75, 95, 99, 100])
    return {
        "n": int(x.size),
        "mean_minutes": float(np.mean(x)),
        "std_minutes": float(np.std(x, ddof=1)),
        "quantiles_minutes": dict(zip(["min", "p01", "p05", "p25", "median", "p75", "p95", "p99", "max"], map(float, q))),
    }


def normality_jarque_bera(x: np.ndarray) -> dict[str, float]:
    """Large-sample Jarque-Bera test; chi-square(2) survival is exp(-JB/2)."""
    centered = x - np.mean(x)
    second = np.mean(centered**2)
    skew = np.mean(centered**3) / second**1.5
    kurt = np.mean(centered**4) / second**2
    jb = x.size / 6 * (skew**2 + (kurt - 3) ** 2 / 4)
    return {"statistic": float(jb), "pvalue": float(np.exp(-jb / 2)), "skewness": float(skew), "kurtosis": float(kurt)}


def fit_candidates(x: np.ndarray) -> tuple[list[dict], dict[str, dict]]:
    """Compare continuous approximations using a fixed, independent test split."""
    rng = np.random.default_rng(SEED)
    indices = rng.permutation(x.size)
    n_train = int(0.8 * x.size)
    train, test = x[indices[:n_train]], x[indices[n_train:]]
    mean = float(np.mean(train))
    sd = float(np.std(train))
    logs = np.log(train)
    logmean = float(np.mean(logs))
    logsd = float(np.std(logs))

    # Gamma MLE: solve log(k) - digamma(k) = log(mean(x)) - mean(log(x)).
    target = np.log(mean) - logmean
    gamma_shape = max(0.01, 0.5 / target)
    for _ in range(50):
        residual = np.log(gamma_shape) - special.digamma(gamma_shape) - target
        derivative = 1 / gamma_shape - special.polygamma(1, gamma_shape)
        next_shape = gamma_shape - residual / derivative
        gamma_shape = max(0.001, float(next_shape))
        if abs(residual) < 1e-11:
            break
    gamma_scale = mean / gamma_shape

    # Weibull MLE: profile out the scale and solve the one-dimensional score.
    weibull_shape = max(0.1, 1.2 / logsd)
    for _ in range(50):
        weights = np.exp(weibull_shape * logs - np.max(weibull_shape * logs))
        weighted_logmean = float(np.sum(weights * logs) / np.sum(weights))
        weighted_logvar = float(np.sum(weights * (logs - weighted_logmean) ** 2) / np.sum(weights))
        score = 1 / weibull_shape + logmean - weighted_logmean
        next_shape = weibull_shape - score / (-1 / weibull_shape**2 - weighted_logvar)
        weibull_shape = max(0.01, float(next_shape))
        if abs(score) < 1e-11:
            break
    weibull_scale = float(np.mean(train**weibull_shape) ** (1 / weibull_shape))

    candidates = {
        "Normal": {"parameters": [mean, sd]},
        "Lognormal": {"parameters": [logmean, logsd]},
        "Gamma": {"parameters": [gamma_shape, gamma_scale]},
        "Weibull": {"parameters": [weibull_shape, weibull_scale]},
    }

    def logpdf(name: str, v: np.ndarray) -> np.ndarray:
        a, b = candidates[name]["parameters"]
        if name == "Normal":
            return -np.log(b * np.sqrt(2 * np.pi)) - 0.5 * ((v - a) / b) ** 2
        if name == "Lognormal":
            return -np.log(v * b * np.sqrt(2 * np.pi)) - 0.5 * ((np.log(v) - a) / b) ** 2
        if name == "Gamma":
            return (a - 1) * np.log(v) - v / b - special.gammaln(a) - a * np.log(b)
        return np.log(a / b) + (a - 1) * np.log(v / b) - (v / b) ** a

    def cdf(name: str, v: np.ndarray) -> np.ndarray:
        a, b = candidates[name]["parameters"]
        if name == "Normal":
            return special.ndtr((v - a) / b)
        if name == "Lognormal":
            return special.ndtr((np.log(v) - a) / b)
        if name == "Gamma":
            return special.gammainc(a, v / b)
        return -np.expm1(-((v / b) ** a))

    results = []
    sorted_test = np.sort(test)
    n_test = sorted_test.size
    for name, model in candidates.items():
        predicted = cdf(name, sorted_test)
        ks = max(
            np.max(np.arange(1, n_test + 1) / n_test - predicted),
            np.max(predicted - np.arange(n_test) / n_test),
        )
        results.append(
            {
                "distribution": name,
                "parameters": [float(v) for v in model["parameters"]],
                "test_mean_negative_log_likelihood": float(-np.mean(logpdf(name, test))),
                "test_ks_statistic": float(ks),
            }
        )
    results.sort(key=lambda item: item["test_mean_negative_log_likelihood"])
    for name in candidates:
        candidates[name]["pdf"] = lambda v, name=name: np.exp(logpdf(name, v))
    return results, candidates


def draw(x: np.ndarray, positive: np.ndarray, candidates: dict, best: str) -> None:
    fig, axes = plt.subplots(1, 2, figsize=(13.5, 5.2), constrained_layout=True)
    fig.suptitle("Meituan: estimated meal-ready offset from order push", fontsize=15)

    ax = axes[0]
    bins = np.arange(-30, 46, 1)
    shown = x[(x >= -30) & (x <= 45)]
    ax.hist(shown, bins=bins, color="#325a88", edgecolor="white", linewidth=0.35)
    ax.set_title("All nonmissing accepted orders")
    ax.set_xlabel("Ready timestamp − order-push timestamp (minutes)")
    ax.set_ylabel("Waybills / orders per 1-minute bin")
    ax.axvline(0, color="#b45f25", linewidth=1.5)
    ax.grid(axis="y", alpha=0.18)
    ax.text(
        0.98,
        0.96,
        f"n = {x.size:,}\nBelow −30 min: {np.sum(x < -30):,}\nAbove 45 min: {np.sum(x > 45):,}",
        transform=ax.transAxes,
        ha="right",
        va="top",
        fontsize=9,
        bbox={"facecolor": "white", "alpha": 0.9, "edgecolor": "#dddddd"},
    )

    ax = axes[1]
    ax.hist(positive, bins=np.arange(0, 46, 0.5), density=True, color="#c6d4e4", edgecolor="none", label="Observed")
    xx = np.linspace(0.01, 45, 900)
    colors = {"Normal": "#a76344", "Lognormal": "#80589a", "Gamma": "#55713b", "Weibull": "#a77a17"}
    for name, model in candidates.items():
        ax.plot(xx, model["pdf"](xx), color=colors[name], lw=2 if name == best else 1.2, alpha=1 if name == best else 0.8, label=name + (" (best held-out fit)" if name == best else ""))
    ax.set_xlim(0, 45)
    ax.set_title("Positive offsets: continuous fits")
    ax.set_xlabel("Estimated ready offset (minutes)")
    ax.set_ylabel("Density")
    ax.grid(axis="y", alpha=0.18)
    ax.legend(fontsize=8, frameon=False)
    fig.savefig(OUT / "estimated_meal_ready_histogram.png", dpi=180)
    plt.close(fig)


def main() -> None:
    x, counts = collect()
    positive = x[x > 0]
    negative = x[x < 0]
    normality = normality_jarque_bera(x)
    positive_normality = normality_jarque_bera(positive)
    fits, candidates = fit_candidates(positive)
    draw(x, positive, candidates, fits[0]["distribution"])
    summary = {
        "source": str(SOURCE.relative_to(ROOT)),
        "definition": "(estimate_meal_prepare_time - order_push_time) / 60; estimated ready offset, not actual cooking time",
        "time_unit": "minutes",
        "counts": {
            **counts,
            "nonmissing": int(x.size),
            "negative": int(negative.size),
            "zero": int(np.sum(x == 0)),
            "positive": int(positive.size),
        },
        "all_nonmissing": describe(x),
        "positive_only": describe(positive),
        "normality_jarque_bera": {
            "all_nonmissing": normality,
            "positive_only": positive_normality,
        },
        "fit_method": "80/20 seeded holdout; parameters fitted to positive training offsets; ranked by test mean negative log likelihood; KS evaluated on held-out observations",
        "candidate_fits": fits,
        "caveat": "Continuous families are approximations to rounded/spiked intervals; the zero and negative masses are excluded from fitting.",
    }
    (OUT / "summary.json").write_text(json.dumps(summary, indent=2, ensure_ascii=False), encoding="utf-8")
    best_nonnegative = next(item for item in fits if item["distribution"] != "Normal")
    (OUT / "README.md").write_text(
        "# Estimated meal-ready interval: Meituan\n\n"
        "Run: `conda run -n abms python source/analyze_meituan_prep_time.py`\n\n"
        "Definition: `(estimate_meal_prepare_time - order_push_time) / 60` minutes. "
        "This is an estimated offset from dispatch-system entry to meal readiness, "
        "not observed cooking time. One accepted waybill per order is retained.\n\n"
        f"Accepted orders: {counts['accepted_orders']:,}; missing estimate: {counts['missing_ready_time']:,}; "
        f"negative: {negative.size:,}; zero: {np.sum(x == 0):,}; positive: {positive.size:,}. "
        f"Of the negative offsets, {counts['negative_prebook']:,} are prebooked orders.\n\n"
        f"Positive offsets: median {np.median(positive):.2f} min, mean {np.mean(positive):.2f} min, "
        f"5th–95th percentile {np.percentile(positive, 5):.2f}–{np.percentile(positive, 95):.2f} min.\n\n"
        "Jarque–Bera rejects normality for all nonmissing offsets and for positive offsets "
        "(both p-values below machine precision). The positive histogram has discrete spikes, "
        "especially at whole-minute values.\n\n"
        f"On an independent 20% test set, Normal has the lowest mean negative log likelihood "
        f"({fits[0]['test_mean_negative_log_likelihood']:.4f}); "
        f"{best_nonnegative['distribution']} is the best positive-support alternative "
        f"({best_nonnegative['test_mean_negative_log_likelihood']:.4f}). "
        "None reproduces the discrete spikes or the zero and negative masses. "
        "For simulation, sampling the empirical positive values and treating zero/negative "
        "records separately is more faithful than assuming one smooth distribution.\n\n"
        "Files: `estimated_meal_ready_intervals.csv` (row-level extraction), "
        "`estimated_meal_ready_histogram.png` (figure), `summary.json` (full statistics).\n",
        encoding="utf-8",
    )
    print(json.dumps(summary, indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()
