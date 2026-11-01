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

### Unified four-factor experiment

`src/simulation_experiments.py` runs one unified experiment; it no longer has
separate `doe` and `sensitivity` modes. Four operational factors are crossed at
three levels:

| Factor | Levels |
|---|---|
| `daily_customers` | 225, 300, 375 |
| `num_drivers` | 9, 12, 15 |
| `num_restaurants` | 38, 50, 62 |
| `num_stores` | 11, 15, 19 |

This gives 81 food-grocery scenarios (`S001`--`S081`) per replication.
`p_integration=0.44`, `order_priority=nearest`,
`store_selection=nearest_restaurant`, `pickup_order=grocery_first`, preparation
multipliers 1.0, and `max_extra_service_ticks=None` remain fixed. They are
recorded settings, not experimental factors. Run the complete experiment with:

```powershell
python -B src/simulation_experiments.py --replications 30
```

Store count is structurally not applicable to food-only service. The controller
therefore simulates 27 unique food-only baselines (`B001`--`B027`) over Customers,
Drivers and Restaurants, then links each baseline to the three corresponding
Store levels. There are 108 unique runs per replication (81 food-grocery + 27
food-only), or 3,240 runs at 30 replications. For a symmetric presentation, each
food-only baseline is repeated across its three Store levels in the output table.
This gives 81 displayed food-only rows per replication without adding simulation
runs. Scenario IDs encode replication and condition, for example `R01_S001`.

The terminal shows a `tqdm` progress bar: completed
runs / total runs, elapsed time, estimated remaining time, speed, current
replication, seed and scenario. It advances after each completed simulation run.
Progress goes to stderr and the output path is printed on completion. Install dependencies with
`python -m pip install -r requirements-simulation.txt` if needed.

Each experiment writes three output types, comprising 20 physical CSV files:

- `food-only_results.csv`: 23 columns (`scenario_id`, four factors, 18 KPIs) and
  81 displayed rows per replication. Values are repeated across Store levels
  because only 27 food-only controls are simulated.
- `integration_results.csv`: the same 23-column layout and 81 rows per
  replication.
- Eighteen `paired_results_{metric}.csv` files: one file per KPI, each with
  `scenario_id`, four factors, `food_only`, `integration`, and
  `difference = integration - food_only` (eight columns; 81 rows per
  replication). Food-only and difference are blank for Store-specific KPIs.

The controller contains no statistical-analysis code. ANOVA, significance tests,
confidence intervals and effect sizes are intentionally performed later from the
CSV outputs.

The definitions and missing-parameter rules are in [the KPI catalog](note/experiment_kpi_groups.md).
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
and policy IDs; their IDs must not be interpreted as current `Sxxx`/`Bxxx` IDs.
The experiment controller no longer accepts `--store-selection`,
`--pickup-order`, or `--max-extra-service-ticks`; the standalone engine still
supports these options, `uniform`/nearest Store selection, and `highest_value`
priority.

The controller tables contain separate food-only, integration and per-metric
paired outcomes. Shared scenarios and matched food-only controls are simulated
under the same replication seed. The controller does not write statistical
results, scenario files, detailed engine exports, logs, or manifests.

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
`--num-drivers` (default 12), `--num-restaurants` (default 50), and
`--num-stores` (default 15), all positive integers. Grid size 50x50,
23-minute timeout and 1440-tick horizon remain fixed.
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

CSV eksperimen memakai dua kategori: **produktivitas** (waktu, finansial dan
kualitas Customer, Driver, Restaurant, Store, Platform) serta **emisi**.
Daftar 18 kolom KPI dan definisi penyebut ada di
[note/experiment_kpi_groups.md](note/experiment_kpi_groups.md).
Engine juga menyimpan KPI diagnostik untuk visualizer dan ekspor standalone berikut.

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

Kontrak CSV eksperimen aktif adalah 17 KPI produktivitas dan 1 KPI emisi,
bukan throughput/profit/intensitas stakeholder pada kontrak terdahulu.
Handover berlangsung seketika (0 menit jika ada observasi); matching time
Platform sama dengan search time Customer. Completion/cancellation pada baris
Driver memakai seluruh order dibuat sebagai penyebut karena pembatalan terjadi
sebelum assignment. Detail rata-rata dan total mengikuti katalog KPI.

Satu kolom `total_emission_g_co2` menjumlahkan seluruh perpindahan aktual Driver
sepanjang run x 30 gram CO2/perpindahan (60 g CO2/km), termasuk perjalanan pesanan
yang belum selesai. Emisi saat idle atau menunggu merchant tidak dihitung.
Nilai total numerik, nol bila tidak ada perjalanan; tidak bergantung pada biaya BBM.
`FUEL_COST_PER_KM_RP` memakai proxy Rp400/km dari asumsi biaya perjalanan Rp200/perpindahan. Seluruh indikator Store kosong pada food-only; pada food-grocery, revenue Store nol bila belum ada transaksi.

Definisi diagnostik standalone berikut tetap berlaku:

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
scenario menggunakan skema 8. Controller eksperimen terpadu mengekspor 20 CSV
dalam tiga jenis output dan tidak menghasilkan manifest.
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
