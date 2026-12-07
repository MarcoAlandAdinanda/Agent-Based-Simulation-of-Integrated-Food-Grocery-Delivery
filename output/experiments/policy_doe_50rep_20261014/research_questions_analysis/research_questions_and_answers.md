# Pertanyaan penelitian dan analisis DOE policy

Sumber utama: `../run_summaries.csv` (2,750 baris).

## Rancangan dan audit

DOE full-factorial 3×3×2×3: 54 sel kebijakan × 50 replikasi/seed = 2,700 run kebijakan; ditambah 50 kontrol food-only. Manifest menetapkan seed 42–91 dan konteks p_integration=0.44, 300 pelanggan/hari, serta multiplier persiapan food/grocery 1.0.

Unit independen untuk inferensi adalah replikasi hari/seed; sel dalam seed yang sama dipasangkan melalui skenario eksogen bersama. Tidak ada duplikasi pasangan replikasi-kondisi. Hasil berlaku untuk simulasi dan konteks yang diuji, bukan estimasi efek kausal pada operasi nyata.

## Pertanyaan penelitian yang dapat dijawab

1. **Bagaimana level empat faktor kebijakan memengaruhi KPI layanan, finansial, dan lingkungan?** Faktor: pemilihan Store, batas tambahan waktu rute, urutan pickup, dan prioritas order. Dijawab oleh efek marginal per level pada `factor_marginal_effects.csv`.
2. **Apakah efek faktor tergantung pada faktor kebijakan lain?** Full factorial memungkinkan estimasi interaksi dua faktor; KPI utama tersedia di `primary_kpi_interactions.csv`.
3. **Kombinasi kebijakan mana yang paling sesuai untuk sasaran tertentu dan apa trade-off-nya?** Tabel 54 sel memungkinkan pembandingan; tidak ada bobot utilitas yang ditetapkan untuk memilih satu kebijakan universal.
4. **Apa yang berubah pada konfigurasi berperforma tinggi dibanding kontrol food-only?** Kontrol dipasangkan per seed; `p53_vs_baseline.csv` menyajikan beda mean dan CI t berpasangan.

## Jawaban ringkas

### RQ1. Efek marginal faktor

Nilai berikut adalah perubahan KPI relatif grand mean semua sel DOE, dirata-ratakan per replikasi. CI 95% pointwise bootstrap dan p-value mentah belum terkoreksi untuk semua pengujian.

| Faktor/level | Produktivitas (unit/driver-jam) | Food selesai | Food batal | Waktu selesai food (tick) | Pendapatan platform/order | Intensitas emisi/unit layanan |
|---|---:|---:|---:|---:|---:|---:|
| store_selection=uniform | -0.0748 | -0.0237 | +0.0247 | +1.05 | -643.57 | +128.08 |
| store_selection=nearest_restaurant | +0.0553 | +0.0167 | -0.0175 | -0.90 | +307.46 | -99.70 |
| store_selection=nearest_customer | +0.0194 | +0.0071 | -0.0072 | -0.15 | +336.11 | -28.38 |
| max_extra_service_ticks=10 | -0.0312 | -0.0030 | +0.0044 | -1.73 | -353.68 | +31.53 |
| max_extra_service_ticks=20 | +0.0083 | +0.0019 | -0.0021 | +0.16 | +84.83 | -11.70 |
| max_extra_service_ticks=30 | +0.0229 | +0.0011 | -0.0024 | +1.57 | +268.85 | -19.83 |
| pickup_order=grocery_first | -0.0048 | -0.0067 | +0.0054 | +2.56 | -69.93 | +7.07 |
| pickup_order=food_first | +0.0048 | +0.0067 | -0.0054 | -2.56 | +69.93 | -7.07 |
| order_priority=highest_value | +0.0050 | -0.0328 | +0.0328 | +2.52 | +319.67 | -15.73 |
| order_priority=nearest | +0.0376 | +0.0410 | -0.0407 | -7.64 | +228.23 | -110.96 |
| order_priority=oldest | -0.0425 | -0.0082 | +0.0079 | +5.12 | -547.90 | +126.69 |

Interpretasi: `nearest_restaurant` meningkatkan produktivitas dan food completion serta menurunkan pembatalan relatif terhadap rata-rata DOE; `nearest_customer` memiliki efek marginal terbaik untuk profit Driver dan juga meningkatkan revenue platform. `food_first` memperbaiki penyelesaian food dan waktu selesai, tetapi dampak finansial bergantung pada aturan Store. Prioritas `nearest` paling konsisten untuk layanan food dan produktivitas; `oldest` menurunkan kinerja layanan. Batas rute 10 ticks memberi waktu food lebih singkat dan emisi total lebih rendah, namun mengurangi produktivitas/revenue dan completion; 30 ticks cenderung sebaliknya.

### RQ2. Interaksi antarfaktor

Untuk lima KPI utama, CI pointwise interaksi tidak memuat nol pada 31–38 dari 45 pasangan-level per KPI. Pengaruh faktor bergantung pada kombinasinya. Interaksi besar berulang kali melibatkan pemilihan Store × urutan pickup. Efek rata-rata `food_first` tidak menjamin besar efek yang sama di setiap Store rule. Rincian di `primary_kpi_interactions.csv`.

### RQ3. Sel kebijakan dan trade-off

P53 (`nearest_customer`, 30, `food_first`, `nearest`) memiliki mean terbaik pada produktivitas (0.8656 service unit/driver-hour), food completion (0.5817), food cancellation terendah (0.3955), profit Driver/order (Rp21,075.83), dan intensitas emisi terendah (1,252.93 unit/service unit). Bukan yang terbaik untuk semua sasaran: waktu completion terbaik P41 (67.50 ticks), pendapatan platform tertinggi P52 (Rp8,642.76/order), dan total emisi terendah P05 (273,829.8).

Tidak ada satu pemenang universal. P53 memiliki total emisi mean 311,888.4, lebih tinggi 15,022 daripada P01, walau intensitas emisinya lebih rendah. Intensitas emisi tidak menggantikan total emisi.

### RQ4. P53 terhadap baseline food-only

Kontras 50 seed berpasangan: P53 menambah produktivitas 0.220 service unit/driver-hour (95% CI 0.213–0.227), pendapatan platform Rp2,498.67/order (CI Rp2,421.30–2,576.03), dan profit Driver Rp6,958.76/order (CI Rp6,737.91–7,179.60); intensitas emisi turun 428.31 unit/service (CI −441.69 hingga −414.92). Namun food completion turun 0.0381 atau 3.81 poin persentase (CI −4.25 hingga −3.37 pp), cancellation naik 3.55 pp, dan waktu food bertambah 4.40 ticks. Total emisi berubah −393 unit (CI −1,454 sampai +668), sehingga tidak ada bukti jelas bahwa total emisi berbeda dari baseline.

P53 adalah sel dengan mean terbaik untuk beberapa KPI, bukan otomatis rekomendasi universal. Pilihan operasional memerlukan prioritas eksplisit antara produktivitas/keuangan/emisi-intensitas dan layanan pelanggan food. Perbandingan inferensial antar-policy, misalnya P53 vs P41, perlu selisih berpasangan seed yang sama, CI dan koreksi keluarga uji yang sesuai; jangan mengandalkan peringkat mean saja.

## Keterbatasan inferensi

- DOE policy hanya menguji konteks p=0.44, 300 pelanggan/hari, dan preparation multipliers 1.0.
- Batas tambahan rute 10/20/30 ticks provisional di model, bukan ambang operasional tervalidasi.
- Efek faktor/interaksi memakai inferensi pointwise; banyak perbandingan dilakukan, sehingga CI dan p-value eksploratif tidak menjamin signifikansi setelah koreksi menyeluruh.
- Seed adalah unit replikasi; kondisi dalam seed yang sama tidak independen.
- Baseline food-only memakai policy referensi; policy-vs-baseline dan policy-vs-policy adalah kontras berbeda.
- Hasil simulasi berbasis aturan memerlukan validasi empiris sebelum ditafsirkan sebagai dampak nyata.

## Artefak audit

- `factor_marginal_effects.csv`: seluruh level faktor × KPI, CI dan uji mentah.
- `primary_kpi_interactions.csv`: semua interaksi level untuk 5 KPI utama.
- `policy_cell_means.csv`: mean dan SD 54 policy pada KPI terpilih.
- `top10_policy_cells_per_kpi.csv`: 10 sel teratas per sasaran.
- `p53_vs_baseline.csv`: beda berpasangan P53-kontrol dan CI t.
- `all_policy_vs_baseline_statistics.csv`: statistik semua kondisi vs baseline.
- `data_audit.csv`: cek skema, replikasi, baseline, duplikasi.
- Output controller sumber berada di folder induk.
