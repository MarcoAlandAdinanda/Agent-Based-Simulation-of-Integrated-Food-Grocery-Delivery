# KPI output eksperimen: produktivitas dan emisi

`src/simulation_experiments.py` menghasilkan tiga jenis output atau 20 file CSV
fisik dari satu eksperimen faktorial terpadu. Kontrak ini menggantikan 25 KPI
stakeholder sebelumnya; CSV hasil lama tidak diubah atau dihitung ulang.

- `food-only_results.csv`: **23 kolom** = `scenario_id`, empat faktor, dan 18 KPI.
  Terdapat 81 baris per replikasi. Hanya 27 baseline food-only yang disimulasikan;
  setiap hasil ditulis ulang pada tiga level Store untuk menyelaraskan tabel.
- `integration_results.csv`: struktur **23 kolom** yang sama dan 81 baris per
  replikasi.
- Delapan belas `paired_results_{nama_metric}.csv`: masing-masing **8 kolom** =
  `scenario_id`, empat faktor, `food_only`, `integration`, dan `difference`.
  Setiap file berisi 81 baris per replikasi. Store KPI mempunyai `food_only` dan
  `difference` kosong karena tidak berlaku pada layanan food-only.
- Tidak ada output maupun kode ANOVA/uji statistik pada controller simulasi.
  Analisis statistik dilakukan terpisah menggunakan CSV tersebut.
- Empat faktor adalah `daily_customers` 225/300/375, `num_drivers` 9/12/15,
  `num_restaurants` 38/50/62, dan `num_stores` 11/15/19. `p_integration=0.44`
  pada food-grocery; `order_priority=nearest`, Store terdekat Restaurant,
  grocery-first, dan tanpa batas tambahan rute ditahan tetap.
- ID output menggabungkan replikasi dan kondisi, misalnya `R01_S001`.
  `S001`--`S081` menandai kondisi faktorial; pemetaan internal memakai 27
  baseline food-only unik tanpa menambah kolom pada CSV.
- Nilai uang menggunakan Decimal rupiah tanpa pembulatan; waktu menit; persentase 0-100; nilai tidak teramati/parameter belum tersedia ditulis kosong, bukan nol.

## Produktivitas (17 KPI)

Kategori produktivitas mencakup waktu, finansial dan kualitas sesuai tabel penelitian.
Nilai waktu adalah rata-rata observasi, bukan jumlah waktu seluruh armada.
Total pendapatan dan biaya BBM adalah total seluruh agen selama run.

| Aktor | Waktu | Finansial | Kualitas |
|---|---|---|---|
| Customer | `customer_lead_time_minutes`; `customer_search_time_minutes` | `customer_total_price_rp`; `customer_delivery_fee_rp` | |
| Driver | `driver_idle_time_minutes`; `driver_travel_time_minutes`; `driver_merchant_wait_time_minutes` | `driver_total_revenue_rp`; `driver_fuel_cost_rp` | `driver_completion_rate_pct`; `driver_cancellation_rate_pct` |
| Restaurant | `restaurant_handover_time_minutes` | `restaurant_total_revenue_rp` | |
| Store | `store_handover_time_minutes` | `store_total_revenue_rp` | |
| Platform | `platform_matching_time_minutes` | `platform_revenue_rp` | |

### Definisi dan batas observasi

- Lead time: rata-rata `completed_tick - created_tick` pada order COMPLETED, termasuk acknowledgement Customer. Order batal/belum selesai dikecualikan.
- Search time Customer dan matching time Platform: rata-rata `assigned_tick - created_tick` pada order yang mendapat driver. Kedua kolom sama karena model tidak memiliki tahap matching terpisah. Ini waktu simulasi, bukan waktu komputasi algoritma. Order tanpa assignment dikecualikan.
- Total price: rata-rata jumlah nilai produk food dan grocery per order COMPLETED, sebelum pajak dan ongkir. Delivery fee: rata-rata ongkir order COMPLETED. Bukan total pembayaran Customer termasuk pajak.
- Idle time: rata-rata episode ketersediaan Driver yang berakhir dengan assignment. Episode awal mulai tick 0; setelah delivery mulai tick berikutnya. Episode belum berakhir pada akhir horizon dikecualikan.
- Travel time: rata-rata jumlah aktivasi state perjalanan FOOD_TRAVEL, GROCERY_TRAVEL dan DELIVER per order yang telah DELIVERED/COMPLETED. Termasuk aktivasi perjalanan tanpa perpindahan ketika driver sudah berada di tujuan; tidak termasuk claim atau transisi pickup. Order yang belum sampai Customer dikecualikan.
- Merchant wait time: rata-rata total aktivasi menunggu persiapan/handover food + grocery per order yang telah DELIVERED/COMPLETED. Jadi integrated menjumlah kedua kunjungan. Bukan waktu dari barang siap hingga Driver tiba.
- Handover time Restaurant/Store: **0 menit** bila ada komponen diserahkan, kosong bila belum ada. Engine menyerahkan barang seketika saat guard terpenuhi; belum ada proses serah-terima berdurasi. Jangan menyamakannya dengan waktu menunggu merchant atau barang siap.
- Total revenue Driver/Restaurant/Store/Platform: jumlah pemasukan yang benar-benar diposting saat settlement COMPLETED. Platform tetap memakai residual pembayaran setelah bagian Driver dan Merchant sesuai mekanisme yang ada.
- Fuel cost: seluruh kilometer aktual armada (termasuk order belum selesai) x `FUEL_COST_PER_KM_RP`. Default memakai proxy biaya perjalanan yang sudah ada: Rp200/perpindahan atau Rp400/km (`COST_PER_STEP / KM_PER_STEP`). Ini asumsi biaya BBM model, bukan hasil pengukuran konsumsi kendaraan. Tidak menghitung biaya saat diam dan tidak menambahkan biaya kedua pada settlement/profit.
- Completion/cancellation rate pada baris Driver: jumlah order COMPLETED/CANCELLED dibagi seluruh order dibuat x 100. Ini ukuran hasil layanan armada, bukan probabilitas keberhasilan setelah assignment. Pembatalan model saat ini terjadi sebelum assignment; memakai assigned orders sebagai penyebut cancellation akan menyesatkan. Sisa persentase adalah order belum selesai, sehingga kedua rate tidak harus berjumlah 100.
- Food-only (p_integration=0): seluruh indikator Store kosong/null karena layanan grocery tidak berlaku. Pada food-grocery, revenue Store tetap numerik (nol bila belum ada transaksi) dan handover kosong bila belum ada penyerahan, atau nol menit bila ada penyerahan seketika.

## Emisi (1 KPI)

Satu-satunya kolom emisi adalah `total_emission_g_co2`: **total gram CO2 seluruh
Driver sejak awal sampai akhir run**, tanpa pembagian per km, order atau Driver.

Total emission = seluruh perpindahan aktual armada x EMISSION_PER_STEP.

Faktor perjalanan adalah 30 gram CO2 per perpindahan (0,5 km), setara 60 g CO2/km.
Penjumlahan mencakup seluruh Driver dan seluruh perjalanan dari awal hingga akhir
run: menuju pickup pertama, antar-merchant, menuju Customer, termasuk perjalanan
pesanan yang belum selesai pada akhir horizon. Tidak dibagi jumlah Driver/order/km.

Emisi saat idle atau menunggu merchant tidak dihitung. Waktu tunggu tetap dicatat
sebagai indikator produktivitas. Total emission selalu numerik: nol bila tidak ada
perpindahan, positif bila ada perjalanan. Tidak bergantung pada parameter biaya BBM.
Kolom ini sama dengan `emission_units` pada diagnostik engine (gram CO2).
CSV hasil lama tidak ditulis ulang; jalankan ulang untuk memperoleh nilai terbaru.

Parameter biaya BBM ada di `src/simulation_parameters.py`; `SimulationConfig`
menerima `fuel_cost_per_km_rp` untuk run programatis. Nilai harus finite dan
nonnegatif atau None. Metadata standalone merekam parameter ini. Parameter, asumsi
mesin menyala, dan perhitungan emisi idling sudah dihapus dari kode aktif.
KPI diagnostik engine tetap tersedia untuk visualizer/ekspor standalone;
hanya 18 KPI di atas masuk CSV eksperimen. Arsip analisis lama memakai kontrak lamanya.
