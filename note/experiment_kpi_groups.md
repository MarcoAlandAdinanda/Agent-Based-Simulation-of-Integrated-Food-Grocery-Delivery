# Kontrak output eksperimen dua tahap

Setiap run menghasilkan satu baris pada `experiment_results.csv` dan memakai seed
yang unik dalam desain dua tahap. Analisis dilakukan di luar controller.

## Faktor

| Faktor | Level |
|---|---|
| Tahap 1 `store_selection` | `near_restaurant`, `near_customer`, `no_restriction` |
| Tahap 1 `pickup_order` | `grocery_first`, `food_first`, `nearest_first` |
| Tahap 2 `service_configuration` | `Integrated_5`, `Separated` |

Tahap 1 menggunakan `scenario_id` 1–9 dan `seed_id` 1–9R untuk R replikasi per
kombinasi. Tahap 2 mempunyai 2R baris untuk R replikasi per konfigurasi.
Default kedua tahap adalah R = 50, sehingga Tahap 2 memiliki 100 run dengan seed 501–600.
Pada kedua tahap, `seed_id` adalah seed engine. Seed Tahap 2 tidak boleh beririsan
dengan seed dalam metadata Tahap 1; controller menolak kondisi tersebut.

| `scenario_id` Tahap 2 | `service_configuration` | Skenario asal Tahap 1 | `store_selection` | `pickup_order` | Seed (R = 50) |
|---|---|---|---|---|---|
| 1 | `Integrated_5` | 5 | `near_customer` | `food_first` | 501–550 |
| 2 | `Separated` | — | `no_restriction` (acak seragam) | Satu pickup per order | 551–600 |

Tahap 2 membandingkan `Integrated_5` dengan `Separated`, yang memilih Store
secara acak seragam.

- `separated`: Customer yang sama membuat satu order food dan satu order
  grocery. Keduanya dicocokkan, dikirim, ditagihkan, dan diselesaikan secara
  independen serta dapat ditangani Driver berbeda.
- `integrated`: satu Customer membuat satu order dengan komponen food dan
  grocery; satu Driver mengambil keduanya dalam satu rangkaian perjalanan.
- `immediate`: grocery dipesan pada tick yang sama dengan food.
- `near_customer`: Store berjarak Manhattan minimum ke Customer.
- `near_restaurant`: Store berjarak Manhattan minimum ke Restaurant.
  ID/index Store terendah memecahkan jarak seri.
- `no_restriction`: satu Store dipilih secara acak merata dari seluruh Store.
- `grocery_first` dan `food_first`: Store atau Restaurant dikunjungi dahulu.
- `nearest_first`: merchant pertama dipilih menurut jarak Manhattan dari posisi
  Driver saat penugasan. Store didahulukan jika seri. Urutan dikunci per order.

## Kolom CSV

Tahap 1 memakai 13 kolom dengan urutan berikut.

```text
scenario_id
seed_id
store_selection
pickup_order
customer_lead_time
driver_idle_time
driver_merchant_wait_duration
driver_profit
restaurant_revenue
store_revenue
platform_revenue
driver_completion_rate
total_emission_g_co2e
```

Tahap 2 mengganti `store_selection` dan `pickup_order` dengan satu kolom
`service_configuration`, sehingga ada 12 kolom. Konfigurasi lengkap masing-masing
level dicatat di metadata. Kolom ID dan faktor nominal. Sembilan kolom terakhir numerik (*scale*). Waktu
memakai menit, nilai finansial memakai rupiah tanpa simbol/pemisah ribuan, dan
completion rate memakai skala 0--100. Emisi memakai gram CO₂e. Nilai yang tidak
teramati ditulis kosong, bukan nol.

## Definisi variabel dependen

Semua nilai adalah agregat satu run.

### `customer_lead_time`

Rata-rata waktu dari pembuatan order food sampai seluruh kebutuhan Customer
selesai, hanya pada kebutuhan yang selesai lengkap.

- separated: `max(food.completed_tick, grocery.completed_tick) - food.created_tick`;
- integrated: `integrated.completed_tick - food.created_tick`.

### `driver_idle_time`

Rata-rata episode idle yang selesai di antara dua penugasan Driver. Idle awal
sebelum penugasan pertama dan idle tersensor pada akhir horizon tidak masuk
rata-rata.

### `driver_merchant_wait_duration`

Untuk setiap kebutuhan Customer selesai, waktu tunggu pickup food dan grocery
dijumlahkan; nilai output adalah rata-rata total tersebut antarkebutuhan selesai.
Pada separated waktu dapat berasal dari dua Driver, sedangkan pada integrated
berasal dari satu Driver.

### `driver_profit`

Total revenue seluruh Driver dikurangi total biaya perjalanan aktual armada.
Biaya menggunakan `FUEL_COST_PER_KM_RP`; nilai dapat negatif.

### `restaurant_revenue`, `store_revenue`, `platform_revenue`

Total revenue yang benar-benar diposting saat settlement order `COMPLETED` untuk
seluruh Restaurant, seluruh Store, dan Platform. Separated mempunyai dua order
dan dua settlement potensial per Customer; integrated mempunyai satu order dan
satu settlement.

### `driver_completion_rate`

Persentase kebutuhan Customer yang selesai lengkap:

```text
100 * completed_customer_requests / daily_customers
```

Separated selesai hanya jika order food dan grocery sama-sama `COMPLETED`.
Integrated selesai jika order gabungan `COMPLETED`. Penyebut berbasis kebutuhan
Customer agar unit perbandingan konsisten walaupun separated mempunyai dua order
operasional.

### Total emisi armada

`total_emission_g_co2e` adalah jarak aktual seluruh Driver (km) dikalikan
83,06 g CO₂e/km.

Setiap perpindahan aktual merepresentasikan 0,5 km. Perhitungan mencakup
perjalanan menuju pickup dan semua perpindahan lain, termasuk order yang
belum selesai. Idle dan menunggu merchant tidak menambah emisi.

## Seed dan metadata

Setiap run menggunakan seed yang berbeda. `seed_id` dicatat pada CSV utama
sebagai identifier run dengan nilai yang identik dengan seed engine. Pemetaan
`(scenario_id, seed_id)`, level faktor, parameter tetap, dan urutan kolom juga
disimpan di `metadata.json` pada direktori output yang sama. Bagian
`model_parameters` mencatat ambang pencocokan, distribusi persiapan, nilai
tetap food dan grocery, tarif pengantaran, serta faktor emisi. Metadata Tahap 2 juga mencatat file Tahap 1 dan skenario
integrated 5 yang dipilih peneliti, serta `replications_per_condition`.
Kedua tahap memakai parameter tersebut secara
konsisten.

Output eksperimen terdahulu tidak dihitung ulang dan tetap harus dibaca dengan
kontrak yang berlaku ketika output tersebut dibuat.
