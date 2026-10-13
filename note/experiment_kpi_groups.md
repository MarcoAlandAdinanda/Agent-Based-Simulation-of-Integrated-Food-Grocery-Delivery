# Kelompok KPI Eksperimen

Dokumen ini merangkum KPI yang saat ini diekspor pada setiap run eksperimen. Daftar dan status KPI primer masih dapat diperbarui setelah keputusan penelitian ditetapkan.

Waktu dinyatakan dalam tick simulasi (1 tick = 1 menit). KPI pengalaman integrated bernilai kosong jika run tidak menghasilkan order integrated. Rata-rata waktu dihitung dari order yang memiliki pengamatan.

## Produktivitas dan efisiensi

| KPI | Penjelasan singkat |
|---|---|
| `service_units_per_driver_hour` | Unit layanan selesai per jam untuk setiap Driver yang tersedia. Satu order food selesai = 1 unit; grocery pada order integrated yang selesai = 1 unit tambahan. |
| `service_units_per_busy_driver_hour` | Unit layanan selesai per jam kerja Driver yang tercatat sibuk. |
| `service_units_per_km` | Unit layanan selesai per kilometer perjalanan Driver. |

## Layanan food

Semua KPI pada kelompok ini mencakup seluruh order, karena setiap order simulasi memiliki komponen food.

| KPI | Penjelasan singkat |
|---|---|
| `food_completion_rate` | Proporsi order food yang selesai dari seluruh order. |
| `food_cancellation_rate` | Proporsi order yang dibatalkan dari seluruh order. |
| `food_unfinished_rate` | Proporsi order yang masih aktif saat simulasi berakhir. |
| `mean_food_completion_ticks` | Rata-rata waktu dari order dibuat sampai selesai, untuk order yang selesai. |
| `mean_food_pickup_wait_ticks` | Rata-rata waktu tunggu Driver saat pickup food, untuk pickup yang teramati sampai serah-terima. |
| `mean_food_post_pickup_delivery_ticks` | Rata-rata waktu dari food diserahterimakan kepada Driver sampai order diantar, untuk order yang selesai. |

## Pengalaman order integrated

KPI dibatasi pada order yang terpilih menjadi integrated.

| KPI | Penjelasan singkat |
|---|---|
| `integrated_completion_rate` | Proporsi order integrated yang selesai. |
| `integrated_cancellation_rate` | Proporsi order integrated yang dibatalkan. |
| `integrated_unfinished_rate` | Proporsi order integrated yang masih aktif saat simulasi berakhir. |
| `mean_integrated_completion_ticks` | Rata-rata waktu dari order integrated dibuat sampai selesai, untuk order yang selesai. |
| `mean_integrated_food_pickup_wait_ticks` | Rata-rata waktu tunggu Driver untuk pickup food pada order integrated. |
| `mean_integrated_grocery_pickup_wait_ticks` | Rata-rata waktu tunggu Driver untuk pickup grocery pada order integrated. |

## Keuangan

Nilai per order dihitung dengan membagi nilai agregat run dengan jumlah order yang dihasilkan.

| KPI | Penjelasan singkat |
|---|---|
| `platform_revenue_per_order` | Pendapatan platform rata-rata per order. |
| `driver_revenue_per_order` | Pendapatan Driver rata-rata per order. |
| `merchant_revenue_per_order` | Pendapatan gabungan Restaurant dan Grocery Store rata-rata per order. |
| `driver_profit_per_order` | Pendapatan Driver setelah biaya operasional model, rata-rata per order. |
| `driver_profit_per_driver` | Total profit armada dibagi jumlah Driver; rata-rata profit harian per Driver. |

## Emisi dan utilisasi

| KPI | Penjelasan singkat |
|---|---|
| `emission_intensity_per_service_unit` | Emisi model dibagi unit layanan yang selesai. Satuan emisi mengikuti model dan belum dikalibrasi sebagai CO₂e. |
| `total_emission_units` | Total unit emisi yang dihasilkan selama run. |
| `emission_units_per_order` | Total unit emisi dibagi jumlah order yang dihasilkan. |
| `emission_units_per_completed_order` | Total unit emisi dibagi jumlah order selesai; kosong jika tidak ada order selesai. |
| `driver_utilization` | Proporsi waktu sibuk seluruh Driver terhadap total waktu tersedia armada. |

## Kolom pendamping

`run_summaries.csv` juga menyimpan jumlah order dibuat, integrated, selesai, dibatalkan, dan masih aktif; unit layanan food/grocery yang selesai; serta jumlah pengamatan untuk beberapa KPI waktu. Kolom tersebut membantu membaca penyebut dan cakupan KPI, tetapi bukan KPI tambahan dalam daftar di atas.
