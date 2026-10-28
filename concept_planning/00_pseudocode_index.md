# Dokumentasi Pseudocode ABM Food–Grocery Delivery

Kontrak output eksperimen aktif: 17 indikator produktivitas (waktu, finansial, kualitas) dan 1 indikator total emisi. Definisi lengkap ada di [katalog KPI](../note/experiment_kpi_groups.md); pseudocode berikut menjelaskan mekanisme inti dan diagnostik engine.

Versi konsolidasi: 5 September 2026. Bahasa penjelasan: Indonesia; pseudocode menggunakan nama prosedur dan state berbahasa Inggris.

## 1. Sumber dan status dokumen

Dokumen ini mengonsolidasikan percakapan [Evaluasi Flowchart ABM](chatgpt-conversation://6a9b79eb-f210-83ec-91f9-162cb7ef5c4e), dengan mengutamakan klarifikasi pengguna dan pseudocode terbaru. Ini adalah spesifikasi model dan algoritma, bukan implementasi Python yang telah diuji.

Keputusan perilaku yang sudah disepakati dipertahankan. Koreksi untuk menutup celah logika ditandai pada bagian 5. Hal yang belum ditentukan dalam percakapan tetap menjadi parameter/kebijakan input pada bagian 6; tidak diklaim sebagai keputusan pengguna.

## 2. Peta enam file

| File | Isi |
|---|---|
| [00_pseudocode_index.md](00_pseudocode_index.md) | Hierarki, asumsi, koreksi konsistensi, dan cakupan validasi |
| [01_global_notation.md](01_global_notation.md) | Sumber tunggal notasi lintas agen, lifecycle order, waktu, ruang, dan keuangan |
| [02_simulation_procedure.md](02_simulation_procedure.md) | Algoritma 1: Main Simulation Procedure; kontrak demand, inisialisasi, dan KPI |
| [03_driver_agent.md](03_driver_agent.md) | Algoritma 2: Driver Agent Procedure; Algoritma 3: Check Order |
| [04_customer_agent.md](04_customer_agent.md) | Algoritma 4: Customer Agent Procedure; Algoritma 5: Track Order |
| [05_merchant_agent.md](05_merchant_agent.md) | Algoritma 6: Merchant Agent Procedure; Algoritma 7–10: empat method Merchant |

## 3. Hierarki sepuluh pseudocode

```text
1. Main Simulation Procedure
   ├── 4. Customer Agent Procedure
   │   └── 5. Track Order
   ├── 6. Merchant Agent Procedure
   │   ├── 7. Process Orders
   │   ├── 8. Check Drivers
   │   ├── 9. Handle Handover
   │   └── 10. Handle Timeout
   └── 2. Driver Agent Procedure
       └── 3. Check Order
```

Jumlah: **1 system-level + 3 agent-level + 6 method-level = 10**. Urutan cabang di atas mengikuti aktivasi satu tick. Operasi seperti membuat order, bergerak, dan mencatat KPI dijelaskan sebagai kontrak operasi, bukan algoritma tambahan. Hanya prosedur utama yang memiliki loop waktu; prosedur agen dipanggil sekali per tick.

## 4. Asumsi model yang disepakati

| Aspek | Ketentuan |
|---|---|
| Agen | Driver, Customer, Merchant; tidak ada agen Dispatcher; Order adalah objek data bersama |
| Demand | 300 food customer/hari; tidak ada independent grocery demand 200/hari |
| Integrasi | Satu customer membuat satu order; Bernoulli(p_I) menentukan food-only atau food + grocery |
| Merchant | 50 merchant: 35 restaurant dan 15 grocery store; selalu menerima; permanen dan stationary |
| Multiple order | Progress dan status disimpan per pasangan merchant–order; preparation paralel tanpa batas kapasitas yang dimodelkan |
| Driver | 5 driver permanen; satu order aktif per driver; tetap pada posisi terakhir saat IDLE |
| Rute | Food-only: restaurant → customer; integrated: grocery store → restaurant → customer |
| Matching | Driver memilih available order dengan jarak Chebyshev terkecil ke first pickup merchant; tie memakai FIFO |
| Timeout | Customer membatalkan hanya jika belum memiliki driver pada umur order 60 menit; assigned order tidak timeout |
| Handover | Merchant menulis HANDED_OVER; Driver membaca status tersebut sebelum melanjutkan rute |
| Tracking | Customer hanya membaca status order, tidak melacak posisi/progress merchant |
| Aktivasi | Generate → Customer → Merchant → Driver → Resolve → KPI → Advance |
| Lingkungan | MultiGrid 50 × 50, non-toroidal; beberapa agen boleh berbagi cell; posisi awal uniform random |
| Waktu | 1 tick = 1 menit; 1440 tick/hari; seed default 42 |
| Gerak | Maksimum satu langkah aktual per driver per tick; 8 tetangga + diam; minimisasi jarak Euclidean ke tujuan |
| Skala | Setiap langkah dimodelkan sebagai 0,5 km; biaya Rp200 dan emisi 30 g CO2 per langkah aktual, berdasarkan faktor 60 g CO2/km |
| Keuangan | Delivery fee customer terpisah dari operating cost driver; PB1 10% untuk food dan grocery |

## 5. Koreksi dan konvensi konsistensi pada konsolidasi ini

Bagian ini menjelaskan perubahan teknis terhadap contoh pseudocode lama, bukan keputusan perilaku baru yang dianggap telah disepakati.

1. **Jam timeout:** gunakan w_c = t − b_o selama belum assigned. Order yang lahir pada tick b_o berumur nol pada tick tersebut; timeout pertama pada b_o + 60, bukan b_o + 59. Customer dieksekusi sebelum Driver sehingga cancellation pada batas itu mendahului matching.
2. **Jam preparation:** receipt terjadi pada b_o; progress positif pertama terjadi pada b_o + 1. Preparation p = 0 langsung READY pada receipt. Merchant yang semula IDLE menerima dan memproses dengan jalur yang sama seperti Merchant ACTIVE, sehingga tidak ada penundaan berdasarkan state merchant sebelumnya.
3. **Handover sesuai tahap pickup:** READY + driver assigned + posisi sama saja tidak cukup pada MultiGrid. Tambahkan pemeriksaan order aktif driver dan state pickup yang benar. Restaurant pada integrated order juga mensyaratkan grocery sudah HANDED_OVER. Ini mencegah handover prematur ketika merchant berbagi cell atau driver melintas.
4. **Assignment tunggal:** Check Order memilih sekaligus mengklaim order; caller tidak mengklaim ulang. Driver berikutnya membaca available pool terbaru. FIFO pada creation tick yang sama dilengkapi ID order monotonik berdasarkan urutan pembuatan.
5. **Satu cabang per aktivasi:** gunakan IF/ELSE IF atau SWITCH tanpa fall-through. State baru dieksekusi pada aktivasi Driver berikutnya, termasuk jika dua tujuan berada pada cell yang sama.
6. **Lifecycle dan histori:** Customer memiliki COMPLETED; Driver memiliki DELIVERED. Customer pada WAITING boleh langsung mengakui DELIVERED apabila status tersebut sudah terlihat. Driver mengosongkan o_d setelah delivery, tetapi d_o disimpan untuk histori. Record order tetap tersedia setelah keluar dari active pool.
7. **Waiting, uang, dan KPI tidak hilang/berulang:** simpan waiting pickup ke record order sebelum reset driver; revenue diselesaikan sekali per completed order. Restaurant/store mencatat pembatalan PREPARING sebagai KPI jumlah unit dan nilai penuh produk, dihitung dari event PREPARATION_STOPPED per komponen. Satu komponen = satu unit; READY dikecualikan. Tidak ada transaksi pembayaran atau perubahan revenue/profit; event terminal tidak dicatat ulang.
8. **Batas horizon:** tidak ada pembatalan paksa atau perpanjangan setelah t = 1439. Order DELIVERED pada tick terakhir tetap DELIVERED jika Customer belum sempat mengakui; laporkan terpisah dari COMPLETED dan pekerjaan belum selesai.
9. **Urutan dan reproduksibilitas:** aktivasi dalam setiap jenis agen memakai ID menaik; seluruh input stokastik skenario dibekukan sebelum run. Seed yang sama saja tidak menjamin skenario sama jika urutan pengambilan angka acak berubah.

## 6. Input yang belum ditetapkan dalam percakapan

| Input/kebijakan | Kontrak dokumentasi |
|---|---|
| p_I | Harus diberikan dalam [0,1]; tidak ada nilai default yang disepakati |
| CSV demand | Profil 24 jam dengan bobot nonnegatif dan jumlah bobot positif; file/kolom aktual belum tersedia |
| Pemilihan restaurant/store oleh customer | Kebijakan input harus menghasilkan merchant bertipe sesuai; aturan nearest pada Check Order adalah pilihan Driver terhadap order, bukan aturan pemilihan merchant oleh Customer |
| Definisi jarak tarif untuk integrated | Fungsi jarak tarif harus dinyatakan sebelum KPI moneter dihitung; belum jelas apakah grocery → restaurant ikut ditagihkan. Jangan otomatis menyamakan dengan seluruh langkah driver |
| Pembulatan tarif/jarak | Gunakan proxy generik Zona I tanpa pembulatan kilometer: max(9000, 2250 L_o). Nilainya adalah titik tengah rentang KP 667/2022, bukan tarif platform tertentu |
| Mode pembanding/replication | Belum ada algoritma mode kedua atau jumlah replication; paket ini mendokumentasikan satu mode matching yang terakhir disepakati |

Pembagian demand integer dengan largest remainder dan penyebaran sisa merata didefinisikan pada file prosedur sebagai konvensi implementasi yang menjaga total 300. Nilai input terbuka tidak diisi diam-diam. Pseudocode perilaku dapat dijalankan setelah input demand/pemilihan/p_I tersedia; KPI tarif memerlukan definisi jarak tarif tambahan. Kebijakan pembatalan PREPARING telah ditetapkan sebagai KPI unit/nilai produk pada masing-masing merchant, tanpa mekanisme kompensasi/refund atau pembayar.

## 7. Pemeriksaan konsistensi

| Skenario/constraint | Hasil yang diwajibkan spesifikasi |
|---|---|
| Dua Driver mengincar satu order | Hanya Driver pertama menurut urutan aktivasi yang mengklaim; lainnya menghitung ulang pool |
| Dua order sama jarak dan birth tick | ID order terkecil menang; FIFO menjadi deterministik |
| Tidak assigned selama 59/60 menit | AVAILABLE pada umur 59; CANCELLED pada umur 60 sebelum giliran Driver |
| Assigned sebelum deadline | Tidak dibatalkan oleh timeout 60 menit |
| Merchant berbagi cell | Food integrated tidak diserahkan sebelum grocery dan tahap FOOD_PICKUP |
| Order cancelled masih PREPARING/READY | Tidak diproses/diserahkan lagi. PREPARING menghasilkan event PREPARATION_STOPPED untuk KPI unit/nilai produk merchant terkait. READY restaurant dicatat sebagai food disposal; READY store sebagai grocery cancellation/return-to-inventory, keduanya tidak masuk KPI PREPARING |
| Merchant menerima banyak order | Masing-masing punya p_mo, e_mo, q_mo, a_mo independen |
| Driver diam | Tidak ada tambahan langkah, operating cost gerak, atau emisi |
| Dua pickup/delivery berjarak nol | Transisi tetap terbatas satu cabang per tick; tidak ada langkah fiktif |
| Record terminal diproses ulang | Tidak ada revenue atau event pembatalan ganda; KPI unit/nilai produk tidak bertambah |
| Hari berakhir dengan pekerjaan tersisa | Record tetap diarsipkan; tidak dipaksa COMPLETED atau CANCELLED |

Pemeriksaan ini mencakup hubungan pembaca/penulis state, definisi notasi, alur lintas agen, dan skenario batas. Validasi empiris, kalibrasi demand, dan pengujian implementasi simulator berada di luar paket dokumentasi ini.
