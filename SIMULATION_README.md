# Simulasi baseline Food-Grocery

Engine: `src/simulation_engine.py`. Visualizer: `src/simulation_visualizer.py`.
Kedua script lama tidak diubah dan tidak diimpor oleh engine baru.

Sumber mekanisme satu-satunya adalah
`source/Integrated_Food_Grocery_Delivery_Model_Documentation.pdf`.
Pilihan yang masih terbuka dalam PDF diisi dengan keputusan pengguna pada rancangan
yang disetujui; seluruh pilihan tersebut juga tersimpan dalam metadata setiap run.

## Menjalankan

Gunakan environment conda `abms` yang sudah tersedia, dari direktori proyek:

```powershell
conda activate abms
python -B src/simulation_engine.py --p-integration 0.5
python -B src/simulation_visualizer.py --p-integration 0.5
```

`0.5` di atas hanya contoh input eksperimen. Secara bawaan `P_INTEGRATION = 0.44`,
yang berasal dari nilai rata-rata data survei primer,
di `src/simulation_parameters.py`; argumen CLI dapat menggantinya. Jika nilainya
diubah menjadi `None`, `--p-integration` menjadi wajib. Gunakan `0` untuk food-only atau `1` untuk seluruh order
integrated. Setiap order tetap mengandung food, dan tidak ada demand grocery
terpisah atau penggabungan dua order independen.

## Mengubah parameter terpusat

Ubah nilai di `src/simulation_parameters.py` sebelum menjalankan simulasi.
File tersebut memuat ukuran populasi dan grid, waktu, distribusi durasi dan
nilai produk, tarif, pajak, biaya, emisi, serta default desain eksperimen.
`P_INTEGRATION = None` mewajibkan input probabilitas melalui CLI;
nilai `0.44` saat ini menjadi default CLI.
Controller eksperimen memerlukan nilai utama lebih besar dari nol karena
membandingkannya dengan baseline `p=0`. Pola permintaan per jam tetap dibaca
dari `DEFAULT_DEMAND_CSV`, sedangkan total order harian diatur oleh
`DAILY_CUSTOMERS` atau `--daily-customers`. Restart proses Python setelah
mengubah file. Metadata run menyimpan nilai parameter dan hash file parameter.

### Main experiment: policy DOE 2 x 2

`src/simulation_experiments.py` is the main experiment script. Its default mode is
DOE 2 x 2 (4 policy cells), with context sensitivity invoked separately.
The DOE tests these factors:

| Factor | Levels |
|---|---|
| `store_selection` | `nearest_restaurant`, `nearest_customer` |
| `order_priority` | `nearest`, `oldest` |

Both modes fix `pickup_order=grocery_first` and `max_extra_service_ticks=None`
(no added-travel limit). These are recorded settings, not experimental factors.
The DOE holds context at p=0.44, 300 daily orders, preparation multipliers 1.0,
12 Drivers and 15 Grocery Stores. One food-only control per replication is shared by
all DOE cells, using the reference policy (`uniform`, no route limit,
`grocery_first`, `nearest`). Sensitivity instead pairs each context with a
food-only run using the same manually selected policy. Example:

```powershell
python -B src/simulation_experiments.py --replications 30
```

For an output-table preview, `--replications 1` is allowed; it runs all 4 DOE
cells plus the shared baseline for one seed (5 runs; 150 runs at 30 replications).
A single replication is descriptive
only: paired confidence intervals and significance tests are unavailable.

After reviewing the DOE, run sensitivity as a separate command and explicitly
pass the selected policy from the DOE. Only `--store-selection` and
`--order-priority` are required, each selected from the DOE levels. The controller
does not select a policy automatically. The sensitivity grid varies
integration probability, daily demand, and the two preparation multipliers one
at a time; each context is paired with food-only under the same seed, context,
and selected policy. Its levels remain p=0.22/0.44/0.66, daily orders=150/300/450,
and each preparation multiplier=0.75/1.0/1.25. The reference is p=0.44, 300 daily
orders and both multipliers=1.0: 9 integrated contexts and 7 unique food-only
controls per replication. Driver and Store counts remain fixed:

```powershell
python -B src/simulation_experiments.py --mode sensitivity --replications 30 `
  --store-selection nearest_restaurant --order-priority nearest
```

Each experiment writes only `simulation_results.csv` under a new output directory.
Each row contains the replication, seed, condition, policy/context settings and
per-run KPIs. DOE policy IDs are `P01`=nearest_restaurant/nearest,
`P02`=nearest_restaurant/oldest, `P03`=nearest_customer/nearest,
`P04`=nearest_customer/oldest. Baselines use `P_BASELINE`; sensitivity uses
`P_SELECTED` for the manually supplied policy. Statistical analysis is performed
separately from the experiment controllers.
The engine's optional added-time eligibility measure is the integrated Manhattan
route minus the food-only route for that Driver/order; this limit is disabled in
the two-factor experiment. For the tested priority rules,
`nearest` uses Manhattan distance to the first pickup, then waiting age and ID;
`oldest` uses waiting age, then pickup distance and ID. Drivers attempt matches
in the model's shuffled activation order; this is not centralized global
Driver-order assignment. An order without an eligible idle Driver remains
available for later matching and can still reach the model's existing timeout.
The legacy movement columns `store_to_restaurant_moves` and
`restaurant_to_customer_moves` record the inter-merchant and final-to-customer
legs, respectively, even when food-first reverses which merchant is visited
first; `first_pickup_moves` always records Driver-to-first-pickup movement.
Historical 54-cell outputs, including
`output/experiments/policy_doe_50rep_20261014`, retain their original files, design
and policy IDs; their IDs must not be interpreted using the new four-cell mapping.
The policy controller no longer accepts `--pickup-order` or
`--max-extra-service-ticks`; the standalone engine still supports these options,
`uniform` Store selection, and `highest_value` priority.

The experiment controller exports only `simulation_results.csv`, containing policy
and context settings, replication seeds and per-run KPIs. Shared scenarios and
matched food-only controls are simulated under the same replication seed.
It does not write scenario files, detailed run exports, logs, manifests or
statistical tables.

Additional metrics include cancellation rate, unfinished-order rate, driver
utilization and daily profit per driver. The primary productivity metric is
`service_units_per_driver_hour`: one completed food component plus one completed
grocery component, divided by Drivers and elapsed hours. Food and grocery are
equal, unweighted service units. Read conditional time means with
completion rate and observation counts.

Keduanya menerima `--seed` (default 42), `--demand-csv`, dan `--output-dir`.
Lokasi CSV default ditentukan relatif terhadap proyek, bukan working directory.
Kolom yang digunakan adalah `hour` dan `avg_demand`; bobot dirata-ratakan per jam
melintasi seluruh baris hari, kemudian dinormalisasi. CSV default berisi tujuh hari.

The engine and visualizer accept `--daily-customers` (default 300),
`--num-drivers` (default 12), and `--num-stores` (default 15), all positive integers. Grid size 50x50, 50
Restaurants, 15 Stores, 23-minute timeout and 1440-tick horizon remain fixed.
Use the experiment controller for batch runs.

## Jarak dan gerak empat arah

Baseline 13 September 2026 menggunakan Manhattan, yaitu `abs(dx) + abs(dy)`,
untuk matching ke merchant pertama (Restaurant untuk food-only, Store untuk
integrated). Jarak sama diputuskan dengan waktu pembuatan lalu ID order.
Driver bergerak satu sel horizontal atau vertikal; diagonal tidak diperbolehkan.
Di antara empat tetangga dan sel saat ini yang berada di dalam grid, driver
memilih skor Euclidean kuadrat terkecil terhadap target, lalu tuple `(x, y)`.
Skor ini menentukan arah saja, bukan kilometer yang diakumulasikan.

Jarak tarif adalah 0,5 kali jumlah Manhattan Restaurant–Customer dan, untuk
integrated, Manhattan Store–Restaurant. Pickup pertama dari posisi driver tidak
ditagihkan. Quote dibuat saat order lahir, dengan ongkir
`max(9000, 2250 * billable_distance_km)` tanpa pembulatan kilometer. Nilai
Rp9.000 dan Rp2.250/km adalah titik tengah rentang Zona I KP 667/2022 yang
dipakai sebagai proxy generik jasa sepeda motor berbasis aplikasi, bukan tarif
resmi GrabFood atau platform tertentu. Seluruh ongkir menjadi revenue bruto
Driver karena data publik payout delivery spesifik platform tidak tersedia;
biaya seluruh gerak aktual tetap mengurangi profit Driver.
Sebaliknya, jarak aktual mencakup seluruh perpindahan yang sudah terjadi,
termasuk pickup pertama dan perjalanan order yang belum selesai.

Setiap perpindahan bernilai 0,5 km, biaya Rp200, dan emisi 30 g CO2.
Perjalanan `(0,0)` ke `(3,4)` membutuhkan 7 langkah: 3,5 km, Rp1.400, dan
210 g CO2. Menunggu tidak menambah jarak/biaya perjalanan/emisi.
Jumlah langkah bukan total waktu pelayanan karena ada aktivasi claim,
pickup, transisi state, dan acknowledgement.

Ini merupakan abstraksi jalan ortogonal tanpa hambatan, bukan jaringan jalan
nyata. Mode Chebyshev lama tidak tersedia; helper Python `manhattan()` menggantikan
`chebyshev()` tanpa alias. Garis visualizer tetap penghubung antartarget, bukan
jejak langkah. Hasil baseline baru dapat berbeda dari hasil diagonal lama.

Visualizer juga menerima `--interval-ms` (default 50), `--hide-driver-ids`, dan
`--hide-routes`. Matplotlib memerlukan backend GUI untuk jendela interaktif.
Pause/Resume mengontrol playback; Step menjalankan satu tick lalu berhenti;
Speed hanya mengubah kecepatan animasi. Reset mengekspor run sebelumnya terlebih
dahulu lalu membuat model baru dengan konfigurasi dan seed identik. Reset ditolak
jika isi CSV telah berubah, agar hasil pengulangan tetap dapat direproduksi.

## Hasil dan arti metrik

KPI dikategorikan berdasarkan subjek yang diukur, bukan berdasarkan research
question: `customer`, `driver`, `merchant`, `platform`, `environment`, dan
`system`. Research question memilih KPI lintas-subjek untuk suatu analisis,
tetapi tidak mengubah kepemilikan KPI. Contohnya, completion dan cancellation
adalah KPI Customer; produktivitas, utilisasi, pickup wait, revenue dan profit
adalah KPI Driver; revenue serta pembatalan persiapan adalah KPI Merchant;
revenue residual adalah KPI Platform; emisi adalah KPI Environment; dan
perubahan total output layanan adalah KPI System. Pickup wait dimiliki Driver
karena observasinya menghitung aktivasi Driver yang menunggu handover.

Controller eksperimen hanya mengekspor `simulation_results.csv`; pengelompokan KPI
dan pengujian statistik dilakukan terpisah dari proses simulasi.

Setiap run menghasilkan direktori baru di `output/simulations`. `--output-dir`
dapat menunjuk direktori baru atau kosong; keluaran yang sudah ada tidak ditimpa.
Untuk Reset dengan direktori eksplisit, run berikutnya memakai direktori sejajar
dengan akhiran `_reset_1`, `_reset_2`, dan seterusnya.

| File | Isi |
|---|---|
| `kpi_ticks.csv` | KPI akhir setiap tick dan urutan aktivasi Driver |
| `orders.csv` | Semua order, timestamp, quote pembayaran, status dan settlement |
| `components.csv` | Komponen food/grocery, persiapan, handover, dan event pembatalan |
| `drivers.csv` | Posisi/status akhir, pekerjaan, perjalanan, utilisasi, revenue dan profit |
| `merchants.csv` | Posisi/status akhir, komponen, event pembatalan, KPI pembatalan PREPARING dan revenue merchant |
| `summary.json` | Rekap akhir/parsial termasuk agregat KPI pembatalan restaurant/store |
| `metadata.json` | Konfigurasi, seed, versi library, hash input/PDF, kebijakan dan jadwal demand |

Satu hari menghasilkan 1440 record KPI, dengan label tick 0 sampai 1439, serta
300 record order. Customer yang sudah `COMPLETED` atau `CANCELLED` dikeluarkan
dari grid, tetapi riwayat order dan komponen tetap tersimpan. Merchant permanen
tidak dihapus setelah pickup.

Produktivitas utama adalah `completed_service_units / (num_drivers *
elapsed_ticks / 60)`. Satu order food-only `COMPLETED` menghasilkan satu unit
food; satu order integrated `COMPLETED` menghasilkan satu unit food dan satu
unit grocery. Komponen `HANDED_OVER` belum dihitung selesai. KPI pendukung
`service_units_per_busy_driver_hour` dan `service_units_per_km` memakai definisi
unit layanan yang sama.

KPI emisi utama adalah `emission_intensity_per_service_unit`, yaitu total unit
emisi dibagi `completed_service_units`. Total emisi tetap tersedia sebagai
`emission_units`. Untuk setiap paired comparison, controller menghitung tambahan
emisi per completed grocery, tambahan emisi per tambahan output layanan bersih,
persentase perubahan output dan emisi, serta emission-output elasticity. Rasio
per tambahan output hanya diisi ketika output bersih meningkat. Seluruh angka
menggunakan gram CO2 berdasarkan asumsi skenario motor rendah karbon dengan
faktor emisi 60 g CO2/km; nilai ini bukan hasil pengukuran kendaraan penelitian.

Service level memakai dua dimensi. Food service protection mencakup seluruh
permintaan food dan menggunakan food completion rate serta mean completion time
sebagai KPI utama. Integrated customer experience menggunakan integrated
completion rate serta mean integrated completion time. Cancellation, unfinished,
mean pickup wait, dan mean food post-pickup delivery menjadi KPI pendukung. Controller
merangkum pengalaman integrated lintas replikasi dalam
`service_level_statistics.csv`. On-time completion rate tidak digunakan karena
tidak ada target waktu empiris atau SLA yang ditetapkan.

Pada keluaran eksperimen, seluruh KPI food memakai nama kanonis berawalan
`food_`: `food_completion_rate`, `food_cancellation_rate`,
`food_unfinished_rate`, `mean_food_completion_ticks`,
`mean_food_pickup_wait_ticks`, dan `mean_food_post_pickup_delivery_ticks`.
Nama generik lama `completion_rate`,
`cancellation_rate`, `active_rate`, dan `mean_completion_ticks` tidak lagi
ditulis ke tabel eksperimen. Perubahan ini menghilangkan alias yang sebelumnya
bernilai sama hanya karena semua order dalam model mengandung food.

- Assignment waiting: `assigned - created`.
- Delivery service: `delivered - created`.
- Acknowledgement delay: `completed - delivered`.
- Completion total: `completed - created`.
- Cancellation waiting: `cancelled - created`.
- Pickup waiting: jumlah aktivasi pickup yang belum menerima handover. Rata-rata
  menggunakan pickup yang sudah selesai; kolom `*_so_far` juga menyertakan
  penantian order yang masih berlangsung.
- Utilisasi: tick sibuk dibagi tick yang telah dijalankan. Tick berhasil claim,
  perjalanan, pickup, dan delivery termasuk sibuk.

Nilai waktu yang belum teramati adalah sel CSV kosong / JSON `null`, bukan nol.
Setiap rata-rata waktu disertai jumlah observasi. `delivered_orders` berarti
status DELIVERED saat ini, sedangkan `delivered_cumulative` mencakup semua event
delivery, termasuk order yang kemudian COMPLETED.

Rekonsiliasi status: generated = available + assigned + delivered + completed +
cancelled. Active = available + assigned + delivered. Revenue hanya diposting
sekali saat COMPLETED; `customer_payment` adalah quote, bukan bukti settlement.
`settled_customer_payment` hanya menjumlahkan order yang sudah COMPLETED.

Perhitungan uang menggunakan Decimal tanpa pembulatan antara. Uang dalam JSON
disimpan sebagai string desimal agar presisi terjaga; CSV menyimpan teks desimal
langsung. Dashboard membulatkan tampilan saja. Emisi dinyatakan dalam gram CO2
berdasarkan faktor 60 g CO2/km, yaitu 30 g CO2 per perpindahan aktual sejauh 0,5 km.

### KPI pembatalan saat persiapan

Setiap restaurant/store memiliki dua KPI kumulatif, tersedia pada snapshot
merchant dan `merchants.csv`:

- `preparing_cancelled_units`: jumlah komponen yang dibatalkan saat masih
  `PREPARING`. Satu komponen food/grocery dihitung sebagai satu unit.
- `preparing_cancelled_product_value`: jumlah nilai penuh `item_value` dari
  komponen tersebut, dalam rupiah sebelum pajak, ongkir, dan komisi. Produk
  bernilai Rp0 tetap menambah satu unit.

KPI dihitung dari event `PREPARATION_STOPPED` yang tersimpan pada komponen,
sehingga pembacaan atau ekspor berulang tidak menggandakan hitungan.
`components.csv` menyimpan merchant ID, nilai produk, dan event sebagai jejak
pencatatan. Pada order integrated, status food/grocery dievaluasi independen;
hanya merchant dengan komponen yang masih PREPARING yang dihitung. Pembatalan
READY tetap tercatat sebagai food disposal atau grocery return.

`kpi_ticks.csv` dan `summary.json` menyediakan agregat terpisah dengan awalan
`restaurant_` dan `store_` untuk kedua nama KPI tersebut. Tanpa pembatalan
PREPARING, jumlah unit dan nilai produk adalah nol. Snapshot/ekspor parsial
menggunakan seluruh event yang sudah terjadi sampai waktu tersebut.

Pembatalan customer mendahului pembaruan merchant: jika pembatalan bertepatan
dengan tick persiapan selesai dan komponen masih PREPARING, komponen dihitung.
Rata-rata persiapan baseline adalah sekitar 12,90 menit untuk food dan 31 menit untuk
grocery, sedangkan timeout 23 menit. KPI ini dapat bernilai nol walaupun ada
pembatalan READY.

Ini adalah pencatatan nilai produk yang dibatalkan sebagai KPI agen; tidak ada
mekanisme pembayar, pembayaran kompensasi, atau refund. KPI tidak mengubah
revenue/profit. Rumus pajak dan revenue tetap mengikuti asumsi model PDF.

Metadata standalone menggunakan `schema_version: 7`; run dengan shared experiment
scenario menggunakan skema 8. Controller eksperimen utama DOE 2 x 2 hanya
mengekspor `simulation_results.csv` dan tidak menghasilkan manifest.
Field compensation lama pada order,
komponen, merchant, dan rekap diganti dengan KPI serta kebijakan
`cancellation_accounting`; status UNRESOLVED untuk compensation tidak dipakai
lagi. Hasil simulasi lama tetap tersimpan dengan skema sebelumnya dan tidak
ditimpa. Konsumen ekspor perlu membaca versi skema dalam `metadata.json`.

Versi skema menyatakan struktur data, bukan baseline jarak. Baseline Manhattan
tetap menggunakan kolom tabel yang sama; periksa `policies.matching`,
`policies.billable_distance`, `policies.movement`, serta hash PDF untuk
membedakan model pada ekspor lama dan baru. Ekspor lama tidak dimigrasikan.

## Batas waktu dan reproduksibilitas

Urutan tick: generate, Customer, Store, Restaurant, Driver, resolve, KPI.
Driver diacak setiap tick oleh RNG model. Customer membatalkan order AVAILABLE
tepat pada usia 23 menit sebelum matching tick tersebut. Order ASSIGNED tidak
timeout. Persiapan siap pada `created + duration`, termasuk durasi nol.

Hanya cabang state awal Driver yang dieksekusi per tick. Karena merchant aktif
sebelum Driver, kedatangan pada tick t baru bisa menerima handover pada tick
berikutnya. Customer mengakui delivery pada tick berikutnya juga.

Horizon berhenti setelah tick 1439 tanpa drain. Order yang baru DELIVERED pada
tick 1439 tetap belum COMPLETED dan belum memperoleh revenue. Biaya dan emisi
perjalanan yang sudah dilakukan tetap dihitung untuk seluruh order.

Menutup visualizer lebih awal mengekspor kondisi PARTIAL tanpa melanjutkan run.
Render, Pause, dan Speed tidak mengonsumsi RNG model atau mengubah mekanisme.
Konfigurasi, input, seed dan versi dependensi yang sama menghasilkan data
simulasi identik; timestamp ekspor dan nama direktori tidak termasuk data tersebut.

## Antarmuka Python dan pengujian

```python
from src.simulation_engine import SimulationConfig, IntegratedDeliveryModel

model = IntegratedDeliveryModel(SimulationConfig(p_integration=0.5, seed=42))
model.step()           # Jalankan tick domain 0.
view = model.snapshot()  # Salinan data; bukan referensi agen yang bisa diubah.
summary = model.run()  # Lanjutkan sampai tick 1439, tanpa drain.
path = model.export_results()  # Tidak memajukan waktu.
```

Jalankan seluruh pengujian mekanisme dan visualizer tanpa jendela:

```powershell
python -B -m unittest discover -s tests -p "test_simulation*.py" -v
```

Pengujian memakai standard library `unittest`, tidak memerlukan pytest. Stack
yang diperiksa: Python 3.12.14, Mesa 3.5.1, NumPy 2.5.2, SciPy 1.18.1, pandas 3.0.5,
Matplotlib 3.11.1. Daftar dependensi yang sama tersedia dalam
`requirements-simulation.txt`.

Validasi historis baseline Manhattan pada 13 September 2026: **39 pengujian lulus**
(32 engine dan 7 visualizer headless) dalam environment `abms` saat itu.
Pada 19 September 2026, pengujian engine, controller, dan visualizer berjumlah
**49 pengujian lulus** (32 engine, 10 controller, dan 7 visualizer headless).
Pemeriksaan seed 42 untuk `p_integration` 0, 0,5, dan 1 masing-masing menghasilkan
300 order dan 1440 record KPI serta lolos rekonsiliasi status, jarak, dan keuangan.
Hasil ilustratif lengkap dan bukti pengujian tercantum dalam PDF; bukan target
kinerja atau hasil eksperimen multi-replikasi.
