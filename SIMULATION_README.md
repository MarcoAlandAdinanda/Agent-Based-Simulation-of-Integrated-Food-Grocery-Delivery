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

`0.5` di atas hanya contoh input eksperimen. `--p-integration` wajib diberikan;
tidak ada nilai default. Gunakan `0` untuk food-only atau `1` untuk seluruh order
integrated. Setiap order tetap mengandung food, dan tidak ada demand grocery
terpisah atau penggabungan dua order independen.

Keduanya menerima `--seed` (default 42), `--demand-csv`, dan `--output-dir`.
Lokasi CSV default ditentukan relatif terhadap proyek, bukan working directory.
Kolom yang digunakan adalah `hour` dan `avg_demand`; bobot dirata-ratakan per jam
melintasi seluruh baris hari, kemudian dinormalisasi. CSV default berisi tujuh hari.

Ukuran grid 50x50, populasi 5 Driver / 35 Restaurant / 15 Store, 300 Customer,
timeout 60 menit, dan horizon 1440 tick tetap. Tidak ada flag untuk mengubah
baseline tersebut atau menjalankan multi-replikasi secara otomatis.

Visualizer juga menerima `--interval-ms` (default 50), `--hide-driver-ids`, dan
`--hide-routes`. Matplotlib memerlukan backend GUI untuk jendela interaktif.
Pause/Resume mengontrol playback; Step menjalankan satu tick lalu berhenti;
Speed hanya mengubah kecepatan animasi. Reset mengekspor run sebelumnya terlebih
dahulu lalu membuat model baru dengan konfigurasi dan seed identik. Reset ditolak
jika isi CSV telah berubah, agar hasil pengulangan tetap dapat direproduksi.

## Hasil dan arti metrik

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
| `merchants.csv` | Posisi/status akhir, komponen, event pembatalan dan revenue merchant |
| `summary.json` | Rekap akhir/parsial dengan keterangan kompensasi |
| `metadata.json` | Konfigurasi, seed, versi library, hash input/PDF, kebijakan dan jadwal demand |

Satu hari menghasilkan 1440 record KPI, dengan label tick 0 sampai 1439, serta
300 record order. Customer yang sudah `COMPLETED` atau `CANCELLED` dikeluarkan
dari grid, tetapi riwayat order dan komponen tetap tersimpan. Merchant permanen
tidak dihapus setelah pickup.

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
langsung. Dashboard membulatkan tampilan saja. Emisi menggunakan unit model
PDF (60 per perpindahan), tanpa asumsi tambahan tentang satuan massa.

Kompensasi pembatalan dicatat `UNRESOLVED`, nominal belum diketahui, dan tidak
ada transaksi kompensasi yang diposting. Revenue/profit yang dilaporkan belum
memperhitungkan kompensasi. Rumus pajak dan revenue adalah asumsi model PDF.

## Batas waktu dan reproduksibilitas

Urutan tick: generate, Customer, Store, Restaurant, Driver, resolve, KPI.
Driver diacak setiap tick oleh RNG model. Customer membatalkan order AVAILABLE
tepat pada usia 60 menit sebelum matching tick tersebut. Order ASSIGNED tidak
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
yang diperiksa: Python 3.14.7, Mesa 3.5.1, NumPy 2.5.2, pandas 3.0.5,
Matplotlib 3.11.1. Daftar dependensi yang sama tersedia dalam
`requirements-simulation.txt`.
