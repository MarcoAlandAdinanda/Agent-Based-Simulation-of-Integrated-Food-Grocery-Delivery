# Simulasi baseline Food-Grocery

Engine: `src/simulation_engine.py`. Visualizer: `src/simulation_visualizer.py`.
Kedua script lama tidak diubah dan tidak diimpor oleh engine baru.

Mekanisme model mengacu pada
`source/Integrated_Food_Grocery_Delivery_Model_Documentation.pdf`.
Nilai default parameter mengacu pada Bab 3 `Draft Skripsi Marco.pdf`.
Permintaan harian untuk konfigurasi saat ini ditetapkan pada 300 Customer.

## Menjalankan

Gunakan environment conda `abms` yang sudah tersedia, dari direktori proyek:

```powershell
conda activate abms
python -B src/simulation_engine.py
python -B src/simulation_engine.py --delivery-mode separated
python -B src/simulation_visualizer.py --delivery-mode integrated
```

Mode default adalah `integrated`. Seluruh pelanggan membuat satu order gabungan
food dan grocery. Dengan `--delivery-mode separated`, setiap pelanggan membuat
dua order yang dicocokkan dan diantar secara independen. Engine dan visualizer
memakai pilihan mode yang sama. Mode dipilih sekali per run untuk menghindari
variasi akibat pengacakan integrasi antarpelanggan.

## Visualizer web lokal

Jalankan dari direktori proyek dengan environment Python yang sama:

```powershell
python -B src/simulation_web_visualizer.py --delivery-mode integrated
```

Browser membuka `http://127.0.0.1:8765` dengan skenario Integrated_5. Gunakan
`--delivery-mode separated` untuk langsung membuka Separated. Untuk Integrated,
pilih level **Store selection** dan **Pickup order** di panel konfigurasi,
lalu klik **Apply and start a new run**. Kombinasi kedua faktor mengikuti
sembilan skenario Tahap 1. Seed dan jumlah agen bisa disesuaikan untuk satu run
visualisasi. **Step** maju satu tick saat dijeda. **Reset**
mengulang konfigurasi dan seed aktif. Klik kurir pada peta untuk memeriksa
tujuan dan sisa rutenya. Hentikan server dengan Ctrl+C.

### Mode Verification

Pilih **Verification** pada **Map mode** di samping judul **Simulation map**.
Pilih salah satu dari sembilan kelompok pengujian dan variannya jika tersedia.
Kelompok **Store Selection** dan **Pickup Order** menggabungkan opsi kebijakan.
**Preparation & Handover** memeriksa kesiapan dan serah terima. Transisi status
ikut diperiksa pada **Integrated Delivery** dan **Order Cancellation**. Gunakan
**Step** atau **Play**. Pada kasus pemilihan toko dan urutan pickup, amati
jejak posisi aktual dari merchant hingga Driver tiba di Customer. Panel
**Performance indicators** menampilkan enam KPI dengan format yang sama seperti
mode Simulation. **Event timeline** mencatat kejadian simulasi per tick.
**Reset case** mengulang input dan seed yang sama. **Jump to checkpoint**
menjalankan tick sebelumnya pada kasus terminasi sehingga pengamatan dapat
dimulai menjelang penutupan kedatangan.

Pada **Order Matching**, tiga pesanan masuk saat Driver sedang mengantar
pesanan pertama. **Matching activity** menampilkan aktivitas Driver dan
pesanan yang menunggu. Penanda order pada peta menunjukkan posisi Customer.

Pada **Separated Delivery**, kedua Driver mengklaim pesanan pada tick yang
sama, lalu bergerak ke merchant masing-masing. **Parallel deliveries**
menampilkan aktivitas kedua Driver dan tick mulai pengantaran. Peta memakai
warna jejak yang berbeda untuk food dan grocery.

Mode ini menggunakan engine dengan posisi, jadwal, dan input eksogen uji yang
terkontrol. Hasil **Pass** berlaku untuk kasus dan varian yang dijalankan. Run
**Simulation** berjalan terpisah dan dapat dilanjutkan dari tick terakhir.

Visualizer web memakai Canvas dan aset Tailwind CSS serta Inter lokal, jadi
browser dapat digunakan tanpa internet. Run tersimpan di memori selama proses
berjalan. Untuk keluaran eksperimen, jalankan skrip eksperimen seperti biasa.

Jika mengubah HTML atau gaya, bangun ulang CSS dari root proyek:

```powershell
$build = Join-Path $PWD 'tmp/web-visualizer-build'
$assets = Join-Path $PWD 'src/web_visualizer'
npm.cmd install --prefix $build tailwindcss@4.1.18 @tailwindcss/cli@4.1.18
Copy-Item "$assets/index.html","$assets/tailwind.css","$assets/app.js" -Destination $build
& "$build/node_modules/.bin/tailwindcss.cmd" -i "$build/tailwind.css" -o "$assets/app.css" --minify
```

## Mengubah parameter terpusat

Ubah nilai di `src/simulation_parameters.py` sebelum menjalankan simulasi.
File tersebut memuat ukuran populasi dan grid, waktu, distribusi durasi,
nilai tetap produk, tarif, pajak, biaya, emisi, serta default desain eksperimen.
Pola permintaan per jam tetap dibaca
dari `DEFAULT_DEMAND_CSV`, sedangkan total order harian diatur oleh
`DAILY_CUSTOMERS` atau `--daily-customers`. Restart proses Python setelah
mengubah file. Metadata run menyimpan nilai parameter dan hash file parameter.

| Parameter | Nilai |
|---|---|
| Batas pencocokan kurir | 8 menit, pembulatan dari rerata 7,5 menit pada [studi acuan matching](https://doi.org/10.1016/j.trb.2024.103082) |
| Durasi persiapan food | Normal terpotong pada 5–120 menit, dengan `mu=17` dan `sigma=10` pada distribusi normal asal. [Studi acuan food](https://doi.org/10.3390/urbansci8010017) |
| Durasi persiapan grocery | Normal terpotong pada 5–120 menit, dengan `mu=12.61` dan `sigma=9.68` pada distribusi normal asal. [Studi acuan grocery](https://doi.org/10.3390/su16104270) |
| Nilai produk | Rp50.000 per komponen food atau grocery untuk mengendalikan variasi harga |

Durasi diambil secara independen per komponen dan dibulatkan ke atas ke menit
utuh. Pengali durasi default adalah 1,0 untuk kedua komponen.

### Tahap 1 — Faktorial integrated 3 × 3

`src/simulation_experiments.py` menyilangkan dua faktor kategoris.

| Faktor | Level |
|---|---|
| `store_selection` | `near_restaurant`, `near_customer`, `no_restriction` |
| `pickup_order` | `grocery_first`, `food_first`, `nearest_first` |

Sembilan skenario (`scenario_id` 1–9) dijalankan dengan replikasi seimbang.
Setiap run memakai `seed_id` yang identik dengan seed aktual, berurutan dari 1
sampai 9R. Jalankan Tahap 1 dengan perintah berikut.

```powershell
python -B src/simulation_experiments.py --output-dir output/experiments/stage1
```

Dengan R replikasi terdapat 9R run. Sebanyak 50 replikasi menghasilkan 450 run. Jumlah
Customer, Driver, Restaurant, dan Store ditahan pada nilai referensi 300, 30, 50,
dan 50. Order grocery dibuat bersamaan dengan food (`immediate`), prioritas order
`nearest`, dan pengali persiapan 1,0.

The terminal shows a `tqdm` progress bar: completed
runs / total runs, elapsed time, estimated remaining time, speed, current
replication, seed and scenario. It advances after each completed simulation run.
Progress goes to stderr and the output path is printed on completion. Install dependencies with
`python -m pip install -r requirements-simulation.txt` if needed.

Tahap 1 menulis `experiment_results.csv` dengan 13 kolom dan `metadata.json`.
CSV memiliki satu baris per run dengan dua ID, dua faktor dan sembilan KPI.
Gunakan direktori output baru untuk tiap eksekusi. Jika tanpa `--output-dir`,
controller membuat direktori bertanggal di `output/experiments`.

### Tahap 2 — Satu faktor, dua konfigurasi independen

Tahap 2 membandingkan `Integrated_5` dari Tahap 1 dengan `Separated`.
Kolom `scenario_id` memberi nomor urut perlakuan pada Tahap 2.

| ID Tahap 2 | Level | ID asal Tahap 1 | Pemilihan toko | Urutan pickup | Seed (50 replikasi) |
|---|---|---|---|---|---|
| 1 | `Integrated_5` | 5 | `near_customer` | `food_first` | 501–550 |
| 2 | `Separated` | — | `no_restriction` (acak seragam) | Satu pickup per order | 551–600 |

Gunakan metadata Tahap 1 yang dihasilkan dengan parameter terbaru.

```powershell
python -B src/simulation_experiments.py --stage-one-metadata output/experiments/stage1/metadata.json --output-dir output/experiments/stage2_integrated5_vs_separated
```

Default kedua tahap adalah 50 replikasi per perlakuan (100 run untuk Tahap 2).
Konfigurasi integrated 5
dipilih otomatis dan diverifikasi terhadap metadata Tahap 1. Parameter tetap
dan lokasi CSV permintaan mengikuti metadata tersebut; parameter model harus
sesuai dengan implementasi saat ini.

Semua kelompok membentuk food dan grocery pada tick yang sama. Konfigurasi
integrated membuat satu order gabungan dan mengikuti urutan pickup masing-masing.
Separated membuat dua order per Customer dengan satu pickup per order.

Setiap run menggunakan seed berbeda, dimulai dari 501 dan berlanjut antarkelompok.
Controller menolak seed yang beririsan dengan daftar seed Tahap 1 sebelum membuat
direktori output. Untuk uji singkat, `--replications 1` menghasilkan dua run
dengan seed 501–502.

Dengan default 50 replikasi, Tahap 2 menulis `experiment_results.csv` dengan
100 baris data dan 12 kolom. Kolomnya mencakup
`scenario_id`, `seed_id`, `service_configuration`, lalu sembilan KPI dengan nama,
definisi, satuan dan agregasi yang sama seperti Tahap 1. `metadata.json` mencatat
konfigurasi lengkap, pemetaan ke skenario asal Tahap 1, jumlah replikasi,
parameter, serta daftar seed aktual. Gunakan direktori output baru setiap kali.

Analisis dua kelompok independen dilakukan di luar controller dan membandingkan
konfigurasi layanan, termasuk pemilihan toko dan urutan pickup.

See [the KPI catalog](note/experiment_kpi_groups.md) for output definitions.
The engine's optional added-time eligibility measure is the integrated Manhattan
route minus the food-only route for that Driver/order; this limit is disabled in
both experiment stages. For the tested priority rules,
`nearest` uses Manhattan distance to the first pickup, then waiting age and ID;
`oldest` uses waiting age, then pickup distance and ID. Drivers attempt matches
in the model's shuffled activation order; this is not centralized global
Driver-order assignment. An order without an eligible idle Driver remains
available for later matching and can still reach the model's existing timeout.
The legacy movement columns `store_to_restaurant_moves` and
`restaurant_to_customer_moves` record the inter-merchant and final-to-customer
legs, respectively, even when food-first reverses which merchant is visited
first. `first_pickup_moves` always records Driver-to-first-pickup movement.
`nearest_first` resolves the first pickup from the Driver's Manhattan distance
at assignment, with grocery first on ties. That sequence stays fixed for the
assigned order. The integrated tariff uses Store-to-Restaurant plus
Restaurant-to-Customer distance for all three pickup policies. The standalone
engine exposes `nearest_first` via `--pickup-order` and uses `uniform` for the
same Store policy labelled `no_restriction` in the experiment.

Output faktorial 2 × 2 × 2 dan desain yang lebih lama mengikuti kontrak
masing-masing ketika dibuat.

Keduanya menerima `--seed` (default 42), `--demand-csv`, dan `--output-dir`.
Lokasi CSV default ditentukan relatif terhadap proyek, bukan working directory.
Kolom yang digunakan adalah `hour` dan `avg_demand`; bobot dirata-ratakan per jam
melintasi seluruh baris hari, kemudian dinormalisasi. CSV default berisi tujuh hari.

The engine and visualizer accept `--daily-customers` (default 300),
`--num-drivers` (default 30), `--num-restaurants` (default 50), and
`--num-stores` (default 50), all positive integers. Grid size 50x50,
8-minute assignment timeout and 1440-tick customer arrival window remain fixed.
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
`max(11200, 2800 * billable_distance_km)` tanpa pembulatan kilometer. Model
memakai batas atas Zona II KP 667/2022 sebagai acuan tarif generik. Driver
menerima 92% ongkir dan Platform menerima 8%. Biaya seluruh gerak aktual
mengurangi profit Driver.
Sebaliknya, jarak aktual mencakup seluruh perpindahan yang sudah terjadi,
termasuk pickup pertama dan perjalanan order yang belum selesai.

Setiap perpindahan aktual bernilai 0,5 km dan biaya Rp200. Emisi dihitung
per polutan dari jarak aktual dan faktor emisi sepeda motor.

| Polutan | Faktor (g/km) | Emisi per perpindahan 0,5 km (g) |
|---|---:|---:|
| CO₂ | 42 | 21 |
| CO | 0,834 | 0,417 |
| NOₓ | 0,033 | 0,0165 |
| PM | 0,0035 | 0,00175 |

Perjalanan `(0,0)` ke `(3,4)` memerlukan tujuh langkah dengan jarak 3,5 km,
biaya Rp1.400 dan emisi CO₂ 147 g. Menunggu tidak menambah jarak, biaya
perjalanan, atau emisi.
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

CSV eksperimen aktif memuat sembilan variabel dependen waktu, finansial, tingkat
penyelesaian, dan emisi untuk Customer, Driver, Restaurant, Store, Platform, dan
lingkungan.
Daftar kolom dan definisi penyebut ada di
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

Kedatangan Customer dijadwalkan pada tick 0 sampai 1439. Record KPI mencakup
tick tambahan sampai seluruh order pelanggan hari itu selesai atau batal.
Mode separated pada standalone menghasilkan dua order per Customer dan mode
integrated menghasilkan satu. Customer dikeluarkan
dari grid setelah seluruh order yang diharapkan mencapai `COMPLETED` atau
`CANCELLED`, tetapi riwayat order dan komponen tetap tersimpan. Merchant permanen
tidak dihapus setelah pickup.

Kontrak aktif adalah tiga faktor nominal dan sembilan outcome scale.
`driver_completion_rate` memakai kebutuhan Customer sebagai penyebut: kedua order
separated harus selesai, sedangkan order integrated harus selesai. Tiga outcome
waktu adalah mean observasi yang memenuhi definisi; revenue dan profit adalah
total per run. `FUEL_COST_PER_KM_RP` memakai proxy Rp400/km dari asumsi biaya
perjalanan Rp200/perpindahan.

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
langsung. Total emisi dihitung dengan faktor 83,06 g CO₂e/km dan tersedia sebagai
`total_emission_g_co2e` di `summary.json`, `kpi_ticks.csv`, dan
`experiment_results.csv`. `orders.csv` dan `drivers.csv` memakai
`emission_g_co2e`. Kolom `emission_units` dan intensitas per unit layanan juga
menggunakan gram CO₂e. Dashboard membulatkan angka untuk tampilan.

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
Komponen yang sudah READY saat pesanan dibatalkan dicatat sebagai peristiwa
pembuangan atau pengembalian sesuai jenis produknya.

Ini adalah pencatatan nilai produk yang dibatalkan sebagai KPI agen; tidak ada
mekanisme pembayar, pembayaran kompensasi, atau refund. KPI tidak mengubah
revenue/profit. Rumus pajak dan revenue tetap mengikuti asumsi model PDF.

Metadata standalone menggunakan `schema_version: 11`. Ekspor engine yang
menggunakan `ExperimentScenario` memakai skema 12. Keduanya mencatat faktor
emisi pada `baseline.emission_factors_g_per_km`. Controller eksperimen
menyimpannya bersama parameter model lain di `model_parameters`.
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
tepat 8 menit sejak order dibuat, sebelum matching tick tersebut. Untuk order
gabungan, waktu dihitung sejak food dipesan, termasuk saat matching baru
tersedia setelah grocery dipesan. Order ASSIGNED tidak timeout. Persiapan siap
pada `created + duration`, termasuk durasi nol.

Hanya cabang state awal Driver yang dieksekusi per tick. Karena merchant aktif
sebelum Driver, kedatangan pada tick t baru bisa menerima handover pada tick
berikutnya. Customer mengakui delivery pada tick berikutnya juga.

Kedatangan Customer berhenti setelah tick 1439. Order aktif dan grocery
tertunda milik Customer yang sudah masuk tetap diproses sampai semua order
selesai atau batal. Biaya, emisi, dan settlement selama periode lanjutan ikut
dihitung.

Menutup visualizer lebih awal mengekspor kondisi PARTIAL tanpa melanjutkan run.
Render, Pause, dan Speed tidak mengonsumsi RNG model atau mengubah mekanisme.
Konfigurasi, input, seed dan versi dependensi yang sama menghasilkan data
simulasi identik; timestamp ekspor dan nama direktori tidak termasuk data tersebut.

## Antarmuka Python dan pengujian

```python
from src.simulation_engine import SimulationConfig, IntegratedDeliveryModel

model = IntegratedDeliveryModel(SimulationConfig(
    p_integration=1.0, delivery_mode="integrated", seed=42))
model.step()           # Jalankan tick domain 0.
view = model.snapshot()  # Salinan data; bukan referensi agen yang bisa diubah.
summary = model.run()  # Tutup kedatangan pada tengah malam, lalu tuntaskan order.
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
300 order serta lolos rekonsiliasi status, jarak, dan keuangan.
Hasil ilustratif lengkap dan bukti pengujian tercantum dalam PDF; bukan target
kinerja atau hasil eksperimen multi-replikasi.
