# KPI output eksperimen

`src/simulation_experiments.py` mengekspor satu `simulation_results.csv`. Satu baris adalah satu run pada satu replikasi dan skenario.

- DOE: **30 kolom** = `replication`, `seed`, `scenario_id`, `service_configuration`, `order_priority`, lalu 25 KPI sesuai urutan tabel/daftar kode. Faktor pertama memiliki level `food_only` (`p_integration=0`) dan `food_grocery` (`p_integration=0.44`); faktor kedua memiliki level `nearest` dan `oldest`.
- Sensitivity: **34 kolom** = `replication`, `seed`, `scenario_id`, `p_integration`, `daily_customers`, `food_preparation_multiplier`, `grocery_preparation_multiplier`, `service_configuration`, `order_priority`, lalu 25 KPI yang sama. Empat konteks tetap dicatat untuk membedakan kondisi sensitivity dan pasangan food-only; sensitivity dijalankan terpisah dengan order priority pilihan pengguna.
- `store_selection`, `pickup_order`, dan `max_extra_service_ticks` adalah pengaturan tetap internal, bukan faktor output: nearest Restaurant, grocery-first, dan tanpa batas tambahan rute.
- `condition`, `mode`, dan `policy_id` tidak diekspor. `scenario_id` memakai P01–P04 untuk DOE, serta P_SELECTED/P_BASELINE untuk sensitivity.
- CSV lama tidak dimigrasikan otomatis oleh controller. Ringkasan engine tetap menyimpan KPI diagnostik lama untuk pemakai lain.

Nilai uang berupa rupiah Decimal tanpa pembulatan. Rasio dengan penyebut nol dan rata-rata tanpa pengamatan ditulis kosong. Persentase menggunakan skala 0–100. Satu tick = satu menit. Throughput Driver dan merchant menggunakan jumlah agen dikali lama simulasi, termasuk agen menganggur; pendapatan dan laba adalah total seluruh agen selama run.

| Indikator | Customer | Driver | Restaurant | Store |
|---|---|---|---|---|
| Productivity | `customer_items_per_order` | `driver_throughput_orders_per_hour`; `driver_travel_efficiency_orders_per_km` | `restaurant_throughput_units_per_hour` | `store_throughput_units_per_hour` |
| Service performance | `customer_completion_rate_pct`; `customer_fulfillment_time_minutes` | `driver_assignment_wait_minutes`; `driver_pickup_wait_minutes` | `restaurant_completion_rate_pct`; `restaurant_pickup_wait_minutes` | `store_completion_rate_pct`; `store_pickup_wait_minutes` |
| Economic performance | `customer_delivery_fee_per_order_rp` | `driver_revenue_rp`; `driver_operating_profit_rp` | `restaurant_revenue_rp`; `restaurant_cancellation_loss_rp` | `store_revenue_rp`; `store_cancellation_loss_rp` |
| Emission | `customer_emission_per_completed_order_kg_co2e` | `driver_total_travel_emission_kg_co2e`; `driver_empty_travel_emission_kg_co2e` | `restaurant_emission_per_delivered_unit_kg_co2e` | `store_emission_per_delivered_unit_kg_co2e` |

## Definisi pengukuran

- Item Customer: jumlah komponen seluruh order / jumlah order dibuat. Model mempunyai satu porsi food per order, ditambah satu unit pesanan grocery untuk integrated; tidak memodelkan jumlah barang fisik dalam keranjang grocery.
- Customer selesai: order berstatus COMPLETED / seluruh order dibuat × 100. Waktu pemenuhan: rata-rata created sampai completed pada order selesai. Biaya pengiriman: rata-rata delivery_fee pada order selesai, bukan seluruh pembayaran produk dan pajak.
- Throughput Driver: jumlah order COMPLETED / (jumlah Driver × jam simulasi). Satu integrated tetap satu pesanan. Efisiensi perjalanan: jumlah order COMPLETED / seluruh km armada, termasuk perjalanan order yang belum selesai.
- Tunggu penugasan Driver: rata-rata episode sejak tersedia hingga assignment berikutnya; episode awal dimulai tick 0 dan setelah delivery dimulai tick berikutnya. Episode yang belum berakhir tidak masuk rata-rata. Ini berbeda dari waktu order menunggu assignment.
- Tunggu pickup Driver: rata-rata aktivasi menunggu serah-terima per komponen yang telah diserahkan, termasuk nilai nol; pickup belum selesai dikecualikan.
- Throughput Restaurant/Store: jumlah komponen diserahkan / (jumlah agen jenis tersebut × jam simulasi). Unit Restaurant adalah porsi; unit Store adalah pesanan grocery.
- Penyelesaian Restaurant/Store: komponen diserahkan / komponen diterima × 100. Serah-terima dapat terjadi sebelum Customer COMPLETED. Tunggu pickup merchant: rata-rata handed_over_tick − ready_tick; komponen belum diserahkan dikecualikan.
- Pendapatan: pembayaran yang sudah diselesaikan engine pada COMPLETED. Laba Driver: pendapatan dikurangi biaya seluruh perpindahan aktual.
- Kerugian pembatalan: nilai produk sebelum pajak/komisi pada kejadian PREPARATION_STOPPED, mengikuti pencatatan kerugian yang sudah ada. Ini proksi nilai produk saat persiapan dihentikan, bukan estimasi biaya bahan aktual; kejadian pembuangan food siap dan pengembalian grocery tidak diberi biaya baru. Tidak mengubah settlement atau mengurangi pendapatan sekali lagi.
- Emisi: EMISSION_PER_STEP saat ini 30 gram CO2 per perpindahan aktual, dibagi 1.000 untuk kg. Kolom kg_co2e menggunakan CO2 tersebut sebagai proksi CO2e; tidak mencakup gas lain, produksi energi, atau siklus hidup kendaraan.
- Emisi kosong Driver: perpindahan sampai pickup pertama; sebelum komponen apapun diambil. Driver tidak bergerak saat IDLE. Termasuk perjalanan order yang belum selesai.
- Emisi Customer: seluruh emisi perjalanan armada / jumlah order COMPLETED.
- Emisi Restaurant/Store: setiap rute food-only dialokasikan seluruhnya ke food; rute integrated dibagi rata ke food dan grocery. Alokasi mencakup perjalanan order belum selesai. Total alokasi masing-masing jenis / jumlah komponen jenis tersebut yang sudah diserahkan. Alokasi kedua jenis menjumlah ke total emisi armada; bukan estimasi emisi marginal grocery.
- Pada baseline tanpa grocery, throughput dan pendapatan/kerugian Store bernilai nol; persentase, waktu, dan intensitas Store kosong karena tidak ada pengamatan/penyebut.
