from pathlib import Path

import nbformat as nbf


ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "notebooks" / "paired_customer_lead_time_analysis.ipynb"

nb = nbf.v4.new_notebook()
nb["metadata"] = {
    "kernelspec": {"display_name": "Python 3", "language": "python", "name": "python3"},
    "language_info": {"name": "python", "version": "3"},
}

cells = []

cells.append(nbf.v4.new_markdown_cell("""# Analisis customer lead time: food-only vs integrasi

Notebook sederhana ini menganalisis `paired_results_customer_lead_time_minutes.csv`.

Tujuan:

1. memeriksa struktur dan kualitas data;
2. merangkum *customer lead time* pada sistem food-only dan integrasi;
3. menguji apakah selisih `integration - food_only` berbeda dari nol;
4. melihat efek marginal empat faktor eksperimen.

**Desain inferensi.** Setiap replikasi (`R01`–`R50`) diperlakukan sebagai unit inferensi. Ini penting karena nilai food-only digunakan ulang pada beberapa level `num_stores`, sehingga 4.050 baris tidak independen. Nilai positif pada `difference` berarti integrasi mempunyai lead time lebih lama (lebih buruk untuk KPI ini)."""))

cells.append(nbf.v4.new_code_cell("""from pathlib import Path
import itertools

import numpy as np
import pandas as pd
import matplotlib.pyplot as plt
from scipy import stats

pd.set_option("display.float_format", lambda x: f"{x:,.4f}")
plt.style.use("seaborn-v0_8-whitegrid")
RNG = np.random.default_rng(42)

DATA_REL = Path("output/experiments/factorial_experiment_20261103T002703/paired_results_customer_lead_time_minutes.csv")
candidates = [Path.cwd() / DATA_REL, Path.cwd().parent / DATA_REL]
DATA_PATH = next((p.resolve() for p in candidates if p.exists()), None)
if DATA_PATH is None:
    raise FileNotFoundError(f"Dataset tidak ditemukan. Kandidat: {candidates}")

print("Dataset:", DATA_PATH)"""))

cells.append(nbf.v4.new_markdown_cell("""## 1. Memuat dan memvalidasi data

Kontrak data berikut menghentikan analisis bila kolom wajib hilang, ada nilai kosong, atau nilai `difference` tidak sama dengan `integration - food_only`."""))

cells.append(nbf.v4.new_code_cell("""df = pd.read_csv(DATA_PATH)

required = {
    "scenario_id", "daily_customers", "num_drivers", "num_restaurants",
    "num_stores", "food_only", "integration", "difference"
}
assert required.issubset(df.columns), f"Kolom kurang: {required - set(df.columns)}"
assert not df[list(required)].isna().any().any(), "Ada nilai kosong pada kolom wajib."
assert np.allclose(df["difference"], df["integration"] - df["food_only"]), \
    "Kolom difference tidak konsisten."

df["replication"] = df["scenario_id"].str.extract(r"^(R\\d+)_", expand=False)
assert df["replication"].notna().all(), "Replikasi gagal diambil dari scenario_id."
assert not df["scenario_id"].duplicated().any(), "scenario_id harus unik."

factors = ["daily_customers", "num_drivers", "num_restaurants", "num_stores"]
design = {
    "baris": len(df),
    "replikasi": df["replication"].nunique(),
    "skenario_per_replikasi": df.groupby("replication").size().unique().tolist(),
    **{f"level_{f}": sorted(df[f].unique().tolist()) for f in factors},
}
pd.Series(design, name="nilai").to_frame()"""))

cells.append(nbf.v4.new_code_cell("""quality = pd.DataFrame({
    "dtype": df.dtypes.astype(str),
    "missing": df.isna().sum(),
    "unik": df.nunique(),
})
quality"""))

cells.append(nbf.v4.new_markdown_cell("""## 2. Statistik deskriptif dan visualisasi

Ringkasan pertama memakai seluruh kombinasi skenario untuk mendeskripsikan data. Inferensi pada bagian berikutnya tetap memakai ringkasan per replikasi."""))

cells.append(nbf.v4.new_code_cell("""summary = df[["food_only", "integration", "difference"]].describe().T
summary[["count", "mean", "std", "min", "25%", "50%", "75%", "max"]]"""))

cells.append(nbf.v4.new_code_cell("""fig, axes = plt.subplots(1, 2, figsize=(12, 4.5))

axes[0].hist(df["difference"], bins=30, color="#4472C4", edgecolor="white")
axes[0].axvline(0, color="black", linestyle="--", linewidth=1)
axes[0].axvline(df["difference"].mean(), color="#C00000", linewidth=2,
                label=f"Mean = {df['difference'].mean():.2f}")
axes[0].set(title="Distribusi selisih seluruh skenario",
            xlabel="Integration − food-only (menit)", ylabel="Frekuensi")
axes[0].legend()

rep_means = df.groupby("replication", as_index=False)[["food_only", "integration", "difference"]].mean()
axes[1].scatter(rep_means["food_only"], rep_means["integration"], color="#4472C4")
lo = min(rep_means["food_only"].min(), rep_means["integration"].min())
hi = max(rep_means["food_only"].max(), rep_means["integration"].max())
axes[1].plot([lo, hi], [lo, hi], "k--", linewidth=1)
axes[1].set(title="Rata-rata per replikasi", xlabel="Food-only (menit)",
            ylabel="Integrasi (menit)")

plt.tight_layout()
plt.show()"""))

cells.append(nbf.v4.new_markdown_cell("""## 3. Uji utama: rata-rata selisih per replikasi

- **Hipotesis nol:** rata-rata selisih lead time = 0.
- **Uji utama:** *one-sample t-test* pada 50 rata-rata replikasi.
- **Pemeriksaan ketahanan:** Wilcoxon signed-rank, yang tidak mensyaratkan normalitas selisih.
- **Ketidakpastian:** interval kepercayaan t dan bootstrap 95%.

Agregasi per replikasi mencegah *pseudo-replication*."""))

cells.append(nbf.v4.new_code_cell("""x = rep_means["difference"].to_numpy()
n = len(x)
mean_diff = x.mean()
sd_diff = x.std(ddof=1)
se_diff = stats.sem(x)
t_crit = stats.t.ppf(0.975, df=n - 1)
ci_t = (mean_diff - t_crit * se_diff, mean_diff + t_crit * se_diff)

t_res = stats.ttest_1samp(x, popmean=0)
wilcox = stats.wilcoxon(x, alternative="two-sided")
shapiro = stats.shapiro(x)

boot_means = np.array([
    RNG.choice(x, size=n, replace=True).mean() for _ in range(10_000)
])
ci_boot = np.quantile(boot_means, [0.025, 0.975])
dz = mean_diff / sd_diff

main_results = pd.DataFrame({
    "metrik": [
        "N replikasi", "Mean difference (menit)", "SD difference",
        "95% CI t (bawah)", "95% CI t (atas)",
        "95% CI bootstrap (bawah)", "95% CI bootstrap (atas)",
        "t statistic", "p-value t-test", "Cohen's dz",
        "Wilcoxon statistic", "p-value Wilcoxon",
        "Shapiro-Wilk statistic", "p-value Shapiro-Wilk",
    ],
    "nilai": [
        n, mean_diff, sd_diff, ci_t[0], ci_t[1], ci_boot[0], ci_boot[1],
        t_res.statistic, t_res.pvalue, dz, wilcox.statistic, wilcox.pvalue,
        shapiro.statistic, shapiro.pvalue,
    ],
})
main_results"""))

cells.append(nbf.v4.new_code_cell("""alpha = 0.05
direction = "lebih lama" if mean_diff > 0 else "lebih singkat"
decision = "tolak H0" if t_res.pvalue < alpha else "gagal menolak H0"

print(
    f"Rata-rata integration - food-only = {mean_diff:.2f} menit "
    f"(95% CI {ci_t[0]:.2f} hingga {ci_t[1]:.2f})."
)
print(f"Keputusan pada alpha={alpha:.2f}: {decision} (p={t_res.pvalue:.3g}).")
print(f"Secara rata-rata, lead time sistem integrasi {direction} daripada food-only.")
print("Catatan: signifikansi statistik tidak otomatis berarti perbedaan tersebut penting secara operasional.")"""))

cells.append(nbf.v4.new_markdown_cell("""## 4. Efek marginal faktor eksperimen

Untuk setiap faktor, data dirata-ratakan atas faktor lain di dalam setiap replikasi. Uji Friedman kemudian membandingkan ketiga level sebagai pengukuran berulang. Jika uji omnibus signifikan, perbandingan pasangan level dihitung dengan *paired t-test* dan koreksi Holm.

Analisis ini sederhana dan cocok untuk eksplorasi efek utama. Ia **tidak menguji interaksi antarfaktor**; model faktorial/mixed-effects dengan pengelompokan replikasi diperlukan untuk inferensi interaksi formal."""))

cells.append(nbf.v4.new_code_cell("""def holm_adjust(p_values):
    p = np.asarray(p_values, dtype=float)
    order = np.argsort(p)
    adjusted_sorted = np.maximum.accumulate((len(p) - np.arange(len(p))) * p[order])
    adjusted_sorted = np.minimum(adjusted_sorted, 1.0)
    adjusted = np.empty_like(adjusted_sorted)
    adjusted[order] = adjusted_sorted
    return adjusted


factor_summaries = []
omnibus_rows = []
posthoc_rows = []

for factor in factors:
    marginal = df.groupby(["replication", factor], as_index=False)["difference"].mean()
    wide = marginal.pivot(index="replication", columns=factor, values="difference").sort_index(axis=1)
    levels = list(wide.columns)

    for level in levels:
        vals = wide[level]
        factor_summaries.append({
            "factor": factor, "level": level, "mean_difference": vals.mean(),
            "sd_between_replications": vals.std(ddof=1),
            "ci95_low": vals.mean() - stats.t.ppf(0.975, len(vals)-1) * stats.sem(vals),
            "ci95_high": vals.mean() + stats.t.ppf(0.975, len(vals)-1) * stats.sem(vals),
        })

    friedman = stats.friedmanchisquare(*[wide[level] for level in levels])
    omnibus_rows.append({
        "factor": factor, "friedman_chi2": friedman.statistic,
        "df": len(levels) - 1, "p_value": friedman.pvalue,
    })

    pairs = list(itertools.combinations(levels, 2))
    raw = [stats.ttest_rel(wide[a], wide[b]).pvalue for a, b in pairs]
    adjusted = holm_adjust(raw)
    for (a, b), p_raw, p_holm in zip(pairs, raw, adjusted):
        delta = wide[b] - wide[a]
        posthoc_rows.append({
            "factor": factor, "level_a": a, "level_b": b,
            "mean_b_minus_a": delta.mean(), "p_raw": p_raw, "p_holm": p_holm,
        })

factor_summary = pd.DataFrame(factor_summaries)
omnibus = pd.DataFrame(omnibus_rows)
posthoc = pd.DataFrame(posthoc_rows)

omnibus"""))

cells.append(nbf.v4.new_code_cell("""posthoc.sort_values(["factor", "p_holm"])"""))

cells.append(nbf.v4.new_code_cell("""fig, axes = plt.subplots(2, 2, figsize=(12, 8))
for ax, factor in zip(axes.flat, factors):
    s = factor_summary[factor_summary["factor"] == factor].sort_values("level")
    yerr = np.vstack([
        s["mean_difference"] - s["ci95_low"],
        s["ci95_high"] - s["mean_difference"],
    ])
    ax.errorbar(s["level"].astype(str), s["mean_difference"], yerr=yerr,
                fmt="o-", capsize=4, color="#4472C4")
    ax.axhline(0, color="black", linestyle="--", linewidth=1)
    ax.set(title=f"Efek marginal: {factor}", xlabel="Level",
           ylabel="Mean difference (menit), 95% CI")

plt.tight_layout()
plt.show()"""))

cells.append(nbf.v4.new_markdown_cell("""## 5. Kesimpulan otomatis dan batasan

Gunakan kesimpulan otomatis di bawah sebagai ringkasan awal, lalu hubungkan besarnya selisih dengan ambang kepentingan operasional penelitian.

Batasan utama:

- uji utama mengestimasi perbedaan rata-rata di seluruh 81 skenario;
- uji faktor adalah efek marginal, bukan uji interaksi;
- hasil simulasi mencerminkan model dan konfigurasi eksperimen, bukan bukti kausal langsung pada operasi dunia nyata;
- normalitas diperiksa, tetapi keputusan utama juga dibandingkan dengan Wilcoxon dan bootstrap."""))

cells.append(nbf.v4.new_code_cell("""sig_factors = omnibus.loc[omnibus["p_value"] < 0.05, "factor"].tolist()
print(f"Kesimpulan utama: mean difference = {mean_diff:.2f} menit; 95% CI [{ci_t[0]:.2f}, {ci_t[1]:.2f}].")
print(f"Uji t per replikasi: p={t_res.pvalue:.3g}; Wilcoxon: p={wilcox.pvalue:.3g}.")
print("Faktor dengan perbedaan marginal signifikan menurut Friedman:", sig_factors or "tidak ada")
print("Lihat tabel post-hoc Holm untuk mengetahui pasangan level yang berbeda.")"""))

nb["cells"] = cells
OUT.parent.mkdir(parents=True, exist_ok=True)
nbf.write(nb, OUT)
print(OUT)
