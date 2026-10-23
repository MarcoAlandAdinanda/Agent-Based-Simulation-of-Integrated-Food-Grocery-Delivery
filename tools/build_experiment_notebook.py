from pathlib import Path

import nbformat as nbf


ROOT = Path(__file__).resolve().parents[1]
NOTEBOOK_PATH = ROOT / "notebooks" / "experiment_results_analysis.ipynb"


def md(text: str):
    return nbf.v4.new_markdown_cell(text.strip())


def code(text: str):
    return nbf.v4.new_code_cell(text.strip())


cells = [
    md(r"""
# Analisis Hasil Eksperimen Integrated Food–Grocery Delivery

**Desain berikutnya:** 30 replikasi, 28 kondisi, 840 model runs
**Perbandingan utama:** integrasi `p = 0.44` terhadap food-only baseline  
**Unit replikasi:** independently seeded day block

Notebook ini merupakan laporan analitis yang dapat dijalankan ulang. Sumber resmi inferensi adalah keluaran pipeline eksperimen; perhitungan di notebook merekonsiliasi nilai utama, menyusun visualisasi, dan mengekspor tabel yang siap digunakan dalam penulisan skripsi.

## tl;dr

- Integrasi referensi meningkatkan produktivitas sebesar **0,0935 service unit/driver-hour** (CI 95% 0,0841–0,1035), tetapi menurunkan food completion rate sebesar **11,66 percentage points** (CI 95% −12,28 hingga −11,02 pp).
- Mean waktu penyelesaian food menjadi KPI waktu utama; nilainya dihitung ulang dari keluaran skema 13 dan dibaca bersama food completion rate.
- Pendapatan platform per order meningkat sekitar **Rp1.297**, sedangkan intensitas emisi turun sekitar **207,7 unit emisi per service unit**.
- Kelima KPI primer signifikan setelah koreksi Holm. Besaran efek statistik besar, tetapi interpretasi kebijakan harus mempertimbangkan trade-off layanan, asumsi kesetaraan service unit, dan status parameter sensitivitas sebagai eksploratif.
"""),
    md(r"""
## Context & Methods

### Research Questions

1. **Produktivitas:** Bagaimana perbedaan produktivitas layanan antara mode *food-only* dan *integrated*?
2. **Ekonomi:** Bagaimana perbedaan pendapatan platform, driver, dan merchant serta keuntungan driver antara mode *food-only* dan *integrated*?
3. **Service level:** Bagaimana perbedaan tingkat penyelesaian, pembatalan, dan waktu layanan antara mode *food-only* dan *integrated*?
4. **Emisi:** Bagaimana perbedaan total emisi dan emisi per unit layanan yang diselesaikan antara mode *food-only* dan *integrated*?

Keempat RQ ini mengikuti rumusan terbaru dalam `about_research.md`. Hasil dalam notebook tetap berasal dari eksperimen historis; pembaruan rumusan tidak berarti analisis telah dijalankan ulang. Perbandingan service level kedua mode menggunakan seluruh permintaan food. Pengalaman pesanan integrated dan interaksi faktor menjadi analisis pendukung.

### Taksonomi KPI berdasarkan subjek

KPI dimiliki oleh subjek yang diukur: **Customer, Driver, Merchant, Platform,
Environment**, atau **System**. Pertanyaan analitis memilih KPI lintas-subjek,
tetapi bukan kategori KPI. Kolom `subject` dan `manifest["kpi_subjects"]`
menjadi sumber klasifikasi kanonis. Status primary dan metode paired merupakan
atribut analisis yang terpisah.

### Metode

- Perbandingan kondisi menggunakan pasangan replikasi dengan seed yang sama.
- Efek didefinisikan sebagai **integrated − matching baseline**.
- Pipeline menghasilkan percentile bootstrap CI 95% dari 10.000 resamples.
- Normalitas paired differences diuji dengan Shapiro–Wilk; pipeline memilih paired t-test atau Wilcoxon signed-rank.
- Koreksi Holm diterapkan pada lima KPI primer dalam setiap kondisi.

### Key assumptions

- Satu komponen food dan satu komponen grocery dihitung sebagai service unit yang setara dan tidak berbobot.
- Satu replikasi adalah satu blok hari yang independen; kondisi dengan seed replikasi yang sama bersifat dependen.
- Kondisi `p_0.44` adalah integrasi referensi dan `baseline` adalah food-only.
- Preparation multipliers tetap pada nilai referensi 1 dan bukan faktor sensitivitas aktif.
- Tick dipertahankan sebagai satuan waktu model; konversi ke menit hanya boleh dilakukan jika definisi tick telah dikunci di dokumentasi model.
"""),
    md("### 1. Setup"),
    code(r"""
from pathlib import Path
import json
import sys

import numpy as np
import pandas as pd
import matplotlib.pyplot as plt
from matplotlib.ticker import FuncFormatter
from IPython.display import display, Markdown
from scipy import stats

pd.set_option("display.max_columns", 30)
pd.set_option("display.width", 140)
pd.set_option("display.float_format", lambda value: f"{value:,.4f}")

COLORS = {
    "baseline": "#6B7280",
    "integrated": "#2563EB",
    "positive": "#D97706",
    "negative": "#2563EB",
    "reference": "#111827",
    "grid": "#D1D5DB",
}

plt.rcParams.update({
    "figure.figsize": (9, 5.2),
    "figure.dpi": 120,
    "savefig.dpi": 180,
    "axes.spines.top": False,
    "axes.spines.right": False,
    "axes.titleweight": "bold",
    "axes.grid": True,
    "axes.axisbelow": True,
    "grid.color": COLORS["grid"],
    "grid.alpha": 0.45,
    "font.size": 10,
})

REFERENCE_CONDITION = "p_0.44"
BASELINE_CONDITION = "baseline"
EXPERIMENT_ID = "experiment_20260924T141907_63b13e9e"
RANDOM_SEED = 42
"""),
    md("### 2. Resolve source and output paths"),
    code(r"""
def find_project_root(start: Path) -> Path:
    for candidate in [start, *start.parents]:
        expected = candidate / "output" / "experiments" / EXPERIMENT_ID / "manifest.json"
        if expected.exists():
            return candidate
    raise FileNotFoundError(f"Project root containing {EXPERIMENT_ID!r} was not found from {start}.")


PROJECT_ROOT = find_project_root(Path.cwd().resolve())
EXPERIMENT_DIR = PROJECT_ROOT / "output" / "experiments" / EXPERIMENT_ID
ANALYSIS_DIR = PROJECT_ROOT / "output" / "analysis" / EXPERIMENT_ID
FIGURE_DIR = ANALYSIS_DIR / "figures"
TABLE_DIR = ANALYSIS_DIR / "tables"

FIGURE_DIR.mkdir(parents=True, exist_ok=True)
TABLE_DIR.mkdir(parents=True, exist_ok=True)

print(f"Project root  : {PROJECT_ROOT}")
print(f"Experiment    : {EXPERIMENT_DIR}")
print(f"Analysis out  : {ANALYSIS_DIR}")
"""),
    md("## Data\n\n### 3. Load manifest and analysis tables"),
    code(r"""
with (EXPERIMENT_DIR / "manifest.json").open(encoding="utf-8") as file:
    manifest = json.load(file)

run_summaries = pd.read_csv(EXPERIMENT_DIR / "run_summaries.csv")
paired_differences = pd.read_csv(EXPERIMENT_DIR / "paired_differences.csv")
paired_statistics = pd.read_csv(EXPERIMENT_DIR / "paired_statistics.csv")
sensitivity_effects = pd.read_csv(EXPERIMENT_DIR / "sensitivity_effects.csv")
emission_statistics = pd.read_csv(EXPERIMENT_DIR / "emission_statistics.csv")
service_level_statistics = pd.read_csv(EXPERIMENT_DIR / "service_level_statistics.csv")

datasets = {
    "run_summaries": run_summaries,
    "paired_differences": paired_differences,
    "paired_statistics": paired_statistics,
    "sensitivity_effects": sensitivity_effects,
    "emission_statistics": emission_statistics,
    "service_level_statistics": service_level_statistics,
}

inventory = pd.DataFrame([
    {
        "dataset": name,
        "rows": len(frame),
        "columns": frame.shape[1],
        "duplicate_rows": int(frame.duplicated().sum()),
    }
    for name, frame in datasets.items()
])
display(inventory)
"""),
    md("### 4. Record experiment provenance"),
    code(r"""
experiment_info = pd.Series({
    "experiment_id": EXPERIMENT_ID,
    "schema_version": manifest["experiment_schema_version"],
    "created_at_utc": manifest["created_at_utc"],
    "replications": manifest["replications"],
    "conditions": len(manifest["conditions"]),
    "model_runs": manifest["model_runs"],
    "seed_range": f'{manifest["seed_start"]}–{manifest["seed_start"] + manifest["replications"] - 1}',
    "reference_p": manifest["integrated_p"],
    "sensitivity": manifest["sensitivity"],
    "demand_sha256": manifest["demand_sha256"],
    "engine_sha256": manifest["engine_sha256"],
    "controller_sha256": manifest["controller_sha256"],
})
display(experiment_info.to_frame("value"))
"""),
    md(r"""
### 5. Validate experiment integrity

Analisis dihentikan jika replikasi, kondisi, pasangan, rentang rate, atau confidence interval tidak konsisten. Dengan demikian, grafik dan kesimpulan tidak dibangun dari eksperimen parsial.
"""),
    code(r"""
expected_replications = manifest["replications"]
expected_conditions = len(manifest["conditions"])

checks = {
    "manifest_replications_is_30": expected_replications == 30,
    "manifest_model_runs_match": manifest["model_runs"] == expected_replications * expected_conditions,
    "run_summary_row_count_match": len(run_summaries) == manifest["model_runs"],
    "all_replications_present": run_summaries["replication"].nunique() == expected_replications,
    "all_conditions_present": run_summaries["condition_id"].nunique() == expected_conditions,
    "one_run_per_replication_condition": not run_summaries.duplicated(["replication", "condition_id"]).any(),
    "paired_rows_have_30_pairs": paired_statistics["observed_pairs"].eq(expected_replications).all(),
    "sensitivity_rows_have_30_pairs": sensitivity_effects["observed_pairs"].eq(expected_replications).all(),
    "confidence_intervals_ordered": (paired_statistics["ci95_lower"] <= paired_statistics["ci95_upper"]).all(),
}

rate_columns = [
    column for column in run_summaries.columns
    if column.endswith("_rate") or column == "driver_utilization"
]
checks["rates_within_zero_one"] = all(
    run_summaries[column].dropna().between(0, 1).all()
    for column in rate_columns
)

validation_summary = pd.DataFrame(
    [{"check": name, "passed": bool(value)} for name, value in checks.items()]
)
display(validation_summary)
validation_summary.to_csv(TABLE_DIR / "data_validation_summary.csv", index=False)

failed_checks = validation_summary.loc[~validation_summary["passed"], "check"].tolist()
assert not failed_checks, f"Data validation failed: {failed_checks}"
"""),
    md("### 6. Define metric groups and readable labels"),
    code(r"""
METRIC_LABELS = {
    "service_units_per_driver_hour": "Service units / driver-hour",
    "food_completion_rate": "Food completion rate",
    "mean_food_completion_ticks": "Mean food completion (ticks)",
    "platform_revenue_per_order": "Platform revenue / order (Rp)",
    "emission_intensity_per_service_unit": "Emission intensity / service unit",
    "service_units_per_busy_driver_hour": "Service units / busy driver-hour",
    "service_units_per_km": "Service units / km",
    "driver_utilization": "Driver utilization",
    "food_cancellation_rate": "Food cancellation rate",
    "food_unfinished_rate": "Food unfinished rate",
    "driver_profit_per_order": "Driver profit / order (Rp)",
    "driver_profit_per_driver": "Driver profit / driver (Rp)",
    "total_emission_units": "Total emission units",
    "integrated_completion_rate": "Integrated completion rate",
    "integrated_cancellation_rate": "Integrated cancellation rate",
    "integrated_unfinished_rate": "Integrated unfinished rate",
    "mean_integrated_completion_ticks": "Mean integrated completion (ticks)",
}

PRIMARY_METRICS = manifest["primary_metrics"]
KPI_BY_SUBJECT = manifest["kpi_subjects"]
FINANCIAL_VIEW_METRICS = [
    "platform_revenue_per_order",
    "driver_profit_per_order",
    "driver_profit_per_driver",
]
"""),
    md("## Results\n\n### 7. Descriptive statistics by condition"),
    code(r"""
descriptive_statistics = (
    run_summaries
    .groupby("condition_id")[PRIMARY_METRICS]
    .agg(["mean", "std", "median", "min", "max"])
)
descriptive_statistics.to_csv(TABLE_DIR / "descriptive_statistics.csv")

reference_descriptives = (
    run_summaries.loc[
        run_summaries["condition_id"].isin([BASELINE_CONDITION, REFERENCE_CONDITION]),
        ["condition_id", *PRIMARY_METRICS],
    ]
    .groupby("condition_id")
    .agg(["mean", "std"])
)
display(reference_descriptives.round(4))
"""),
    md("### 8. Primary paired results"),
    code(r"""
primary_results = (
    paired_statistics
    .loc[
        (paired_statistics["condition_id"] == REFERENCE_CONDITION)
        & paired_statistics["primary_metric"].eq(True),
        [
            "metric", "observed_pairs", "mean_delta", "ci95_lower", "ci95_upper",
            "significance_test", "adjusted_p_value_holm", "cohen_dz",
            "statistically_significant_holm",
        ],
    ]
    .set_index("metric")
    .loc[PRIMARY_METRICS]
    .reset_index()
)
primary_results["metric_label"] = primary_results["metric"].map(METRIC_LABELS)
primary_results.to_csv(TABLE_DIR / "primary_paired_statistics.csv", index=False)
display(primary_results.round(4))
"""),
    md(r"""
Confidence interval harus dibaca bersama arah metrik. Nilai positif menguntungkan untuk produktivitas dan pendapatan, tetapi merugikan untuk completion time dan emisi. Nilai negatif menguntungkan untuk intensitas emisi, tetapi merugikan untuk completion rate.
"""),
    code(r"""
def forest_plot(frame, title, xlabel, filename, scale=1.0):
    plot_data = frame.copy().iloc[::-1]
    estimate = plot_data["mean_delta"].to_numpy() * scale
    lower = plot_data["ci95_lower"].to_numpy() * scale
    upper = plot_data["ci95_upper"].to_numpy() * scale
    labels = plot_data["metric_label"].tolist()

    fig, ax = plt.subplots(figsize=(9, max(3.2, 0.62 * len(plot_data) + 1.4)))
    ax.errorbar(
        estimate,
        np.arange(len(plot_data)),
        xerr=np.vstack([estimate - lower, upper - estimate]),
        fmt="o",
        color=COLORS["integrated"],
        ecolor=COLORS["integrated"],
        capsize=4,
        linewidth=1.8,
    )
    ax.axvline(0, color=COLORS["reference"], linestyle="--", linewidth=1)
    ax.set_yticks(np.arange(len(plot_data)), labels)
    ax.set_title(title)
    ax.set_xlabel(xlabel)
    ax.grid(axis="y", visible=False)
    fig.tight_layout()
    fig.savefig(FIGURE_DIR / filename, bbox_inches="tight")
    plt.show()


forest_plot(
    primary_results.query("metric == 'service_units_per_driver_hour'"),
    "Efek integrasi referensi terhadap produktivitas",
    "Mean paired difference (integrated − baseline), CI 95%",
    "primary_productivity_effect.png",
)

food_primary = primary_results.query(
    "metric in ['food_completion_rate', 'mean_food_completion_ticks']"
).set_index("metric")

food_panels = [
    ("food_completion_rate", 100, "Food completion rate", "Percentage points"),
    ("mean_food_completion_ticks", 1, "Mean food completion", "Ticks"),
]
fig, axes = plt.subplots(1, 2, figsize=(11, 3.8))
for ax, (metric, scale, title, unit) in zip(axes, food_panels):
    row = food_primary.loc[metric]
    estimate = row["mean_delta"] * scale
    lower = row["ci95_lower"] * scale
    upper = row["ci95_upper"] * scale
    ax.errorbar(
        [estimate], [0],
        xerr=[[estimate - lower], [upper - estimate]],
        fmt="o", color=COLORS["integrated"], capsize=5, linewidth=2,
    )
    ax.axvline(0, color=COLORS["reference"], linestyle="--", linewidth=1)
    ax.set_title(title)
    ax.set_xlabel(f"Mean paired difference ({unit}), CI 95%")
    ax.set_yticks([])
    ax.grid(axis="y", visible=False)

fig.suptitle("Efek integrasi referensi terhadap layanan food", y=1.03, fontweight="bold")
fig.tight_layout()
fig.savefig(FIGURE_DIR / "primary_food_service_effects.png", bbox_inches="tight")
plt.show()
"""),
    md(r"""
### 9. Distribution and consistency across replications

Confidence interval menjelaskan ketidakpastian rata-rata. Plot berikut memperlihatkan heterogenitas paired effect pada seluruh 30 replikasi.
"""),
    code(r"""
reference_differences = paired_differences.query(
    "condition_id == @REFERENCE_CONDITION"
).copy()

distribution_metrics = [
    ("delta_service_units_per_driver_hour", "Δ productivity", "Service units / driver-hour"),
    ("delta_food_completion_rate", "Δ food completion rate", "Proportion"),
    ("delta_mean_food_completion_ticks", "Δ mean food completion", "Ticks"),
]

fig, axes = plt.subplots(1, 3, figsize=(14, 4.2))
for ax, (column, title, ylabel) in zip(axes, distribution_metrics):
    values = reference_differences[column].dropna()
    box = ax.boxplot(values, vert=True, widths=0.45, patch_artist=True, showmeans=True)
    box["boxes"][0].set(facecolor="#DBEAFE", edgecolor=COLORS["integrated"])
    box["medians"][0].set(color=COLORS["reference"], linewidth=1.8)
    ax.scatter(np.ones(len(values)) + np.linspace(-0.07, 0.07, len(values)), values,
               s=16, alpha=0.55, color=COLORS["integrated"])
    ax.axhline(0, color=COLORS["reference"], linestyle="--", linewidth=1)
    ax.set_title(title)
    ax.set_ylabel(ylabel)
    ax.set_xticks([])

fig.suptitle("Distribusi paired effects pada 30 replikasi", y=1.03, fontweight="bold")
fig.tight_layout()
fig.savefig(FIGURE_DIR / "paired_effect_distributions.png", bbox_inches="tight")
plt.show()

consistency = pd.DataFrame({
    "metric": [item[1] for item in distribution_metrics],
    "share_positive_pct": [
        100 * reference_differences[item[0]].gt(0).mean()
        for item in distribution_metrics
    ],
})
display(consistency.round(1))
"""),
    md("### 10. Paired productivity comparison"),
    code(r"""
productivity_pairs = (
    run_summaries.loc[
        run_summaries["condition_id"].isin([BASELINE_CONDITION, REFERENCE_CONDITION]),
        ["replication", "condition_id", "service_units_per_driver_hour"],
    ]
    .pivot(index="replication", columns="condition_id", values="service_units_per_driver_hour")
)

fig, ax = plt.subplots(figsize=(7.5, 5.2))
for _, row in productivity_pairs.iterrows():
    ax.plot(
        [0, 1],
        [row[BASELINE_CONDITION], row[REFERENCE_CONDITION]],
        color="#9CA3AF",
        alpha=0.45,
        linewidth=1,
    )

means = productivity_pairs[[BASELINE_CONDITION, REFERENCE_CONDITION]].mean()
ax.plot([0, 1], means, color=COLORS["integrated"], marker="o", linewidth=3, markersize=7, label="Mean")
ax.set_xticks([0, 1], ["Food-only baseline", "Integrated p = 0.44"])
ax.set_ylabel("Service units per driver-hour")
ax.set_title("Produktivitas meningkat pada setiap pasangan replikasi")
ax.legend(frameon=False)
ax.grid(axis="x", visible=False)
fig.tight_layout()
fig.savefig(FIGURE_DIR / "paired_productivity.png", bbox_inches="tight")
plt.show()
"""),
    md("### 11. Productivity–service trade-off"),
    code(r"""
fig, ax = plt.subplots(figsize=(8.2, 5.7))
x = reference_differences["delta_service_units_per_driver_hour"]
y = reference_differences["delta_food_completion_rate"] * 100

ax.scatter(x, y, s=50, color=COLORS["integrated"], alpha=0.75, edgecolor="white", linewidth=0.6)
ax.axvline(0, color=COLORS["reference"], linestyle="--", linewidth=1)
ax.axhline(0, color=COLORS["reference"], linestyle="--", linewidth=1)
ax.set_title("Trade-off produktivitas dan food completion rate")
ax.set_xlabel("Δ service units per driver-hour")
ax.set_ylabel("Δ food completion rate (percentage points)")

for _, row in reference_differences.nlargest(2, "delta_service_units_per_driver_hour").iterrows():
    ax.annotate(
        f'Rep {int(row["replication"]):02d}',
        (row["delta_service_units_per_driver_hour"], row["delta_food_completion_rate"] * 100),
        xytext=(5, 5), textcoords="offset points", fontsize=8,
    )

fig.tight_layout()
fig.savefig(FIGURE_DIR / "productivity_service_tradeoff.png", bbox_inches="tight")
plt.show()

correlation = stats.pearsonr(x, y)
print(f"Pearson r = {correlation.statistic:.3f}; p = {correlation.pvalue:.4g}")
print("Catatan: korelasi antarefek replikasi bersifat deskriptif dan bukan estimasi kausal tambahan.")
"""),
    md("### 12. Economic outcomes"),
    code(r"""
economic_results = paired_statistics.loc[
    (paired_statistics["condition_id"] == REFERENCE_CONDITION)
    & paired_statistics["metric"].isin(FINANCIAL_VIEW_METRICS),
    ["metric", "mean_delta", "ci95_lower", "ci95_upper", "raw_p_value", "cohen_dz"],
].copy()
economic_results["metric_label"] = economic_results["metric"].map(METRIC_LABELS)
display(economic_results.round(3))

def rupiah_tick(value, _):
    if abs(value) >= 10_000:
        return f"Rp{value / 1_000:,.0f}k"
    if abs(value) >= 1_000:
        return f"Rp{value / 1_000:,.1f}k"
    return f"Rp{value:,.0f}"


plot_data = economic_results.iloc[::-1]
fig, axes = plt.subplots(1, len(plot_data), figsize=(13, 4.2))
for ax, (_, row) in zip(axes, plot_data.iterrows()):
    ax.errorbar(
        [row["mean_delta"]], [0],
        xerr=[[row["mean_delta"] - row["ci95_lower"]], [row["ci95_upper"] - row["mean_delta"]]],
        fmt="o", color=COLORS["positive"], capsize=5, linewidth=2,
    )
    ax.axvline(0, color=COLORS["reference"], linestyle="--", linewidth=1)
    ax.set_title(row["metric_label"], fontsize=10)
    ax.set_yticks([])
    ax.xaxis.set_major_formatter(FuncFormatter(rupiah_tick))
    ax.grid(axis="y", visible=False)

fig.suptitle("Perubahan hasil ekonomi: integrated − baseline (CI 95%)", y=1.02, fontweight="bold")
fig.tight_layout()
fig.savefig(FIGURE_DIR / "economic_effects.png", bbox_inches="tight")
plt.show()
"""),
    md(r"""
### 13. Emissions: intensity, total, and marginal effects

Intensitas dan total emisi menjawab pertanyaan berbeda. Intensitas dapat turun ketika total emisi meningkat apabila output layanan bertambah lebih cepat daripada emisi.
"""),
    code(r"""
emission_reference = emission_statistics.query(
    "condition_id == @REFERENCE_CONDITION"
).copy()
emission_reference["metric_label"] = emission_reference["metric"].map(METRIC_LABELS).fillna(
    emission_reference["metric"].str.replace("_", " ").str.title()
)
display(emission_reference[["metric", "observed_pairs", "mean_value", "ci95_lower", "ci95_upper"]].round(3))

fig, ax = plt.subplots(figsize=(8, 5.6))
x = reference_differences["service_output_change_pct"]
y = reference_differences["total_emission_change_pct"]
ax.scatter(x, y, s=50, color=COLORS["positive"], alpha=0.75, edgecolor="white", linewidth=0.6)
ax.axvline(0, color=COLORS["reference"], linestyle="--", linewidth=1)
ax.axhline(0, color=COLORS["reference"], linestyle="--", linewidth=1)

limit_low = min(x.min(), y.min(), 0)
limit_high = max(x.max(), y.max(), 0)
ax.plot([limit_low, limit_high], [limit_low, limit_high], color="#6B7280", linestyle=":", label="Equal % change")
ax.set_title("Perubahan output layanan versus total emisi")
ax.set_xlabel("Service output change (%)")
ax.set_ylabel("Total emission change (%)")
ax.legend(frameon=False)
fig.tight_layout()
fig.savefig(FIGURE_DIR / "output_emission_tradeoff.png", bbox_inches="tight")
plt.show()
"""),
    md("### 14. Integrated-customer experience"),
    code(r"""
experience_metrics = manifest["integrated_experience_metrics"]
integrated_experience = service_level_statistics.loc[
    (service_level_statistics["condition_id"] == REFERENCE_CONDITION)
    & service_level_statistics["metric"].isin(experience_metrics),
    ["metric", "observed_replications", "mean_value", "ci95_lower", "ci95_upper"],
].copy()
integrated_experience["metric_label"] = integrated_experience["metric"].map(METRIC_LABELS).fillna(
    integrated_experience["metric"].str.replace("_", " ").str.title()
)
integrated_experience.to_csv(TABLE_DIR / "integrated_customer_experience.csv", index=False)
display(integrated_experience.round(4))

rate_experience = integrated_experience[
    integrated_experience["metric"].isin([
        "integrated_completion_rate", "integrated_cancellation_rate", "integrated_unfinished_rate"
    ])
].copy()

fig, ax = plt.subplots(figsize=(8.3, 4.4))
positions = np.arange(len(rate_experience))
ax.barh(positions, rate_experience["mean_value"] * 100, color=["#2563EB", "#D97706", "#9CA3AF"])
ax.set_yticks(positions, rate_experience["metric_label"])
ax.set_xlabel("Share of integrated orders (%)")
ax.set_title("Integrated-order outcomes at p = 0.44")
ax.set_xlim(0, 100)
for position, value in zip(positions, rate_experience["mean_value"] * 100):
    ax.text(value + 1, position, f"{value:.1f}%", va="center")
fig.tight_layout()
fig.savefig(FIGURE_DIR / "integrated_order_outcomes.png", bbox_inches="tight")
plt.show()
"""),
    md(r"""
### 15. Sensitivity analysis

`mean_change_in_delta` adalah perubahan efek integrasi relatif terhadap kondisi referensi `p_0.44`. Nilai nol berarti efek sama dengan referensi; interval yang melintasi nol menunjukkan bahwa arah perbedaannya belum jelas pada tingkat CI 95% pointwise.
"""),
    code(r"""
sensitivity_primary = sensitivity_effects.loc[
    sensitivity_effects["primary_metric"].eq(True)
].copy()
sensitivity_primary["metric_label"] = sensitivity_primary["metric"].map(METRIC_LABELS)
sensitivity_primary.to_csv(TABLE_DIR / "sensitivity_primary_metrics.csv", index=False)

factor_order = ["integration_probability", "food_preparation", "grocery_preparation", "store_selection"]
metric_order = PRIMARY_METRICS

fig, axes = plt.subplots(len(metric_order), 1, figsize=(11, 17), constrained_layout=True)
for ax, metric in zip(axes, metric_order):
    subset = sensitivity_primary.query("metric == @metric").copy()
    subset["order"] = subset["factor"].map({factor: i for i, factor in enumerate(factor_order)})
    subset = subset.sort_values(["order", "condition_id"])
    positions = np.arange(len(subset))
    estimates = subset["mean_change_in_delta"].to_numpy()
    lower = subset["ci95_lower"].to_numpy()
    upper = subset["ci95_upper"].to_numpy()
    ax.errorbar(
        estimates, positions,
        xerr=np.vstack([estimates - lower, upper - estimates]),
        fmt="o", color=COLORS["integrated"], capsize=3, linewidth=1.5,
    )
    ax.axvline(0, color=COLORS["reference"], linestyle="--", linewidth=1)
    ax.set_yticks(positions, subset["condition_id"])
    ax.set_title(METRIC_LABELS[metric], loc="left", fontsize=11)
    ax.set_xlabel("Change in paired effect relative to p = 0.44 (CI 95%)")
    ax.grid(axis="y", visible=False)

fig.suptitle("Sensitivity of primary outcomes", fontsize=15, fontweight="bold")
fig.savefig(FIGURE_DIR / "sensitivity_primary_metrics.png", bbox_inches="tight")
plt.show()
"""),
    md("### 16. Robustness and assumption diagnostics"),
    code(r"""
diagnostic_metrics = [
    "delta_service_units_per_driver_hour",
    "delta_food_completion_rate",
    "delta_mean_food_completion_ticks",
]

fig, axes = plt.subplots(len(diagnostic_metrics), 2, figsize=(11, 11))
diagnostic_rows = []

for row_index, column in enumerate(diagnostic_metrics):
    values = reference_differences[column].dropna()
    axes[row_index, 0].hist(values, bins=9, color="#DBEAFE", edgecolor=COLORS["integrated"])
    axes[row_index, 0].axvline(0, color=COLORS["reference"], linestyle="--")
    axes[row_index, 0].set_title(f"Distribution: {column.replace('delta_', '').replace('_', ' ')}")
    stats.probplot(values, dist="norm", plot=axes[row_index, 1])
    axes[row_index, 1].set_title(f"Normal Q–Q: {column.replace('delta_', '').replace('_', ' ')}")
    shapiro = stats.shapiro(values)
    diagnostic_rows.append({
        "metric": column,
        "n": len(values),
        "mean": values.mean(),
        "median": values.median(),
        "shapiro_p_value": shapiro.pvalue,
    })

fig.tight_layout()
fig.savefig(FIGURE_DIR / "paired_difference_diagnostics.png", bbox_inches="tight")
plt.show()

diagnostics = pd.DataFrame(diagnostic_rows)
display(diagnostics.round(4))
"""),
    md("### 17. Reconcile official statistics with run-level calculations"),
    code(r"""
reconciliation_rows = []
for metric in PRIMARY_METRICS:
    run_level_delta = (
        run_summaries.query("condition_id == @REFERENCE_CONDITION").set_index("replication")[metric]
        - run_summaries.query("condition_id == @BASELINE_CONDITION").set_index("replication")[metric]
    )
    official_delta = primary_results.set_index("metric").loc[metric, "mean_delta"]
    calculated_delta = run_level_delta.mean()
    reconciliation_rows.append({
        "metric": metric,
        "official_mean_delta": official_delta,
        "recalculated_mean_delta": calculated_delta,
        "absolute_difference": abs(official_delta - calculated_delta),
    })

reconciliation = pd.DataFrame(reconciliation_rows)
display(reconciliation)
assert reconciliation["absolute_difference"].max() < 1e-10
"""),
    md("### 18. Build thesis-ready result table"),
    code(r"""
condition_means = (
    run_summaries.loc[
        run_summaries["condition_id"].isin([BASELINE_CONDITION, REFERENCE_CONDITION]),
        ["condition_id", *PRIMARY_METRICS],
    ]
    .groupby("condition_id")
    .mean()
    .T
    .reset_index(names="metric")
    .rename(columns={
        BASELINE_CONDITION: "baseline_mean",
        REFERENCE_CONDITION: "integrated_mean",
    })
)

thesis_table = (
    primary_results
    .merge(condition_means, on="metric", how="left")
    [[
        "metric", "metric_label", "observed_pairs", "baseline_mean", "integrated_mean",
        "mean_delta", "ci95_lower", "ci95_upper", "adjusted_p_value_holm", "cohen_dz",
        "statistically_significant_holm",
    ]]
)

thesis_table.to_csv(TABLE_DIR / "thesis_primary_results.csv", index=False)
display(thesis_table.round(4))
"""),
    md("## Takeaways\n\n### 19. Generate evidence-linked summary"),
    code(r"""
results_by_metric = primary_results.set_index("metric")
means_by_condition = condition_means.set_index("metric")

productivity = results_by_metric.loc["service_units_per_driver_hour"]
completion = results_by_metric.loc["food_completion_rate"]
completion_time = results_by_metric.loc["mean_food_completion_ticks"]
platform_revenue = results_by_metric.loc["platform_revenue_per_order"]
emission_intensity = results_by_metric.loc["emission_intensity_per_service_unit"]

productivity_pct = 100 * productivity["mean_delta"] / means_by_condition.loc[
    "service_units_per_driver_hour", "baseline_mean"
]

summary = f'''
### Evidence-based conclusions

1. **Produktivitas meningkat secara konsisten.** Integrasi `p = 0.44` meningkatkan produktivitas rata-rata sebesar **{productivity['mean_delta']:.4f} service unit/driver-hour** (CI 95% {productivity['ci95_lower']:.4f}–{productivity['ci95_upper']:.4f}), atau sekitar **{productivity_pct:.1f}%** dari mean baseline. Efek signifikan setelah koreksi Holm dan memiliki Cohen's dz {productivity['cohen_dz']:.2f}.

2. **Terdapat trade-off layanan food yang material.** Food completion rate turun **{abs(completion['mean_delta'])*100:.2f} percentage points** (CI 95% {completion['ci95_lower']*100:.2f} hingga {completion['ci95_upper']*100:.2f} pp), sedangkan mean completion time berubah **{completion_time['mean_delta']:.2f} ticks** (CI 95% {completion_time['ci95_lower']:.2f}–{completion_time['ci95_upper']:.2f}).

3. **Pendapatan platform per order meningkat.** Mean paired increase adalah sekitar **Rp{platform_revenue['mean_delta']:,.0f}** (CI 95% Rp{platform_revenue['ci95_lower']:,.0f}–Rp{platform_revenue['ci95_upper']:,.0f}). Ini adalah perubahan model dan belum memasukkan validasi eksternal biaya atau perilaku permintaan.

4. **Intensitas emisi membaik, tetapi bukan sinonim dari penurunan emisi total.** Intensitas turun rata-rata **{abs(emission_intensity['mean_delta']):.1f} unit emisi/service unit** (CI 95% {emission_intensity['ci95_lower']:.1f} hingga {emission_intensity['ci95_upper']:.1f}). Plot output–emission harus digunakan untuk membaca dampak total secara terpisah.

5. **Keputusan operasional tidak boleh didasarkan pada produktivitas saja.** Hasil menunjukkan integrasi menambah output sekaligus memperburuk food-service protection. Pemilihan kebijakan perlu menetapkan guardrail completion rate dan completion time sebelum optimasi probabilitas integrasi.

### Limitations

- Hasil berlaku untuk konfigurasi permintaan, armada, geografi, dan aturan simulasi pada manifest ini.
- Service units bersifat tidak berbobot; satu unit food dan grocery diperlakukan setara.
- Preparation multipliers adalah eksploratif dan belum dikalibrasi empiris.
- Confidence interval sensitivity bersifat pointwise; tidak ada koreksi family-wise yang dinyatakan untuk seluruh grid sensitivitas.
- Signifikansi statistik tidak otomatis berarti dampak praktis dapat diterima.
'''

display(Markdown(summary))
"""),
    md(r"""
### 20. Output index

Seluruh tabel turunan disimpan ke `output/analysis/<experiment_id>/tables`, sedangkan visualisasi disimpan ke folder `figures`. File sumber di `output/experiments` tidak dimodifikasi.
"""),
    code(r"""
output_index = pd.DataFrame({
    "artifact_type": ["table"] * len(list(TABLE_DIR.glob("*.csv"))) + ["figure"] * len(list(FIGURE_DIR.glob("*.png"))),
    "path": [str(path.relative_to(PROJECT_ROOT)) for path in sorted(TABLE_DIR.glob("*.csv"))]
            + [str(path.relative_to(PROJECT_ROOT)) for path in sorted(FIGURE_DIR.glob("*.png"))],
})
display(output_index)
print(f"Generated {len(output_index)} analysis artifacts.")
"""),
]


notebook = nbf.v4.new_notebook(
    cells=cells,
    metadata={
        "kernelspec": {
            "display_name": "Python 3 (project .venv)",
            "language": "python",
            "name": "python3",
        },
        "language_info": {
            "name": "python",
            "version": "3.12",
        },
    },
)

NOTEBOOK_PATH.parent.mkdir(parents=True, exist_ok=True)
nbf.write(notebook, NOTEBOOK_PATH)
print(NOTEBOOK_PATH)
