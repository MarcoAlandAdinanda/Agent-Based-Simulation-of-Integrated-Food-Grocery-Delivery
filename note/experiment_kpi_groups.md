# Kontrak output eksperimen 2 x 2 x 2

`src/simulation_experiments.py` menjalankan eksperimen faktorial penuh dengan
tiga faktor perlakuan *between-subject*. Setiap run menghasilkan satu baris pada
`experiment_results.csv` dan memakai seed global yang unik. Controller tidak
menghasilkan file `paired_results_*` atau kolom selisih.

## Faktor

| Faktor | Level |
|---|---|
| `delivery_mode` | `separated`, `integrated` |
| `store_preference` | `near_customer`, `near_restaurant` |
| `grocery_order_timing` | `immediate`, `delayed` |

Delapan kombinasi diberi `scenario_id` integer 1 sampai 8. Setiap run memiliki
`seed_id` integer berurutan secara global mulai dari 1 sampai 8R. Nilai tersebut
sekaligus menjadi random seed aktual simulasi: run pertama memakai seed 1, run
kedua memakai seed 2, dan seterusnya tanpa mengulang saat skenario berganti.
Dengan R replikasi, output memiliki tepat 8R baris.

- `separated`: Customer yang sama membuat satu order food dan satu order
  grocery. Keduanya dicocokkan, dikirim, ditagihkan, dan diselesaikan secara
  independen serta dapat ditangani Driver berbeda.
- `integrated`: satu Customer membuat satu order dengan komponen food dan
  grocery; satu Driver mengambil keduanya dalam satu rangkaian perjalanan.
- `immediate`: grocery dipesan pada tick yang sama dengan food.
- `delayed`: grocery dipesan 10 tick (10 menit) setelah food. Pada integrated,
  persiapan food mulai pada waktu food dipesan, persiapan grocery mulai 10 menit
  kemudian, dan order baru tersedia untuk matching setelah grocery dipesan.
- `near_customer`: Store berjarak Manhattan minimum ke Customer.
- `near_restaurant`: Store berjarak Manhattan minimum ke Restaurant.
  ID/index Store terendah memecahkan jarak seri.

## Kolom CSV

Urutan 14 kolom bersifat tetap:

```text
scenario_id
seed_id
delivery_mode
store_preference
grocery_order_timing
customer_lead_time
driver_idle_time
driver_merchant_wait_duration
driver_profit
restaurant_revenue
store_revenue
platform_revenue
driver_completion_rate
total_emission_g_co2
```

Lima kolom pertama nominal; sembilan kolom terakhir numerik (*scale*). Waktu
memakai menit, nilai finansial memakai rupiah tanpa simbol/pemisah ribuan, dan
completion rate memakai skala 0--100. Emisi memakai gram CO2. Nilai yang tidak
teramati ditulis kosong, bukan nol.

## Definisi variabel dependen

Semua nilai adalah agregat satu run.

### `customer_lead_time`

Rata-rata waktu dari pembuatan order food sampai seluruh kebutuhan Customer
selesai, hanya pada kebutuhan yang selesai lengkap.

- separated: `max(food.completed_tick, grocery.completed_tick) - food.created_tick`;
- integrated: `integrated.completed_tick - food.created_tick`.

Jeda 10 menit pada level `delayed` termasuk dalam pengalaman tunggu Customer.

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

### `total_emission_g_co2`

Total emisi seluruh Driver sepanjang satu run:

```text
total fleet movements * 30 gram CO2 per movement
```

Satu perpindahan grid merepresentasikan 0,5 km dan faktor skenario adalah
60 gram CO2/km. Perhitungan mencakup perjalanan order selesai maupun belum
selesai pada akhir horizon. Idle dan menunggu merchant tidak menambah emisi.

## Seed dan metadata

Setiap run menggunakan seed yang berbeda. `seed_id` dicatat pada CSV utama
sebagai identifier run global yang dimulai dari 1 dan nilainya identik dengan
random seed yang diberikan kepada engine. Pemetaan
`(scenario_id, seed_id)`, level faktor, parameter tetap, dan urutan kolom juga
disimpan di `metadata.json` pada direktori output yang sama.

Output eksperimen terdahulu tidak dihitung ulang dan tetap harus dibaca dengan
kontrak yang berlaku ketika output tersebut dibuat.
