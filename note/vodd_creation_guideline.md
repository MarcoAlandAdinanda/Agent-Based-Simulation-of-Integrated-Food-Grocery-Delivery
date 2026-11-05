# Guideline Pembuatan vODD

## Agent-Based Simulation of Integrated Food-Grocery Delivery

Panduan ini membantu peneliti membuat *visual Overview, Design concepts, and Details* (vODD) secara mandiri untuk model simulasi integrasi layanan grocery ke dalam operasi food delivery. Panduan berfokus pada penyusunan gambar formal-minimal untuk skripsi atau jurnal, bukan menggantikan dokumentasi ODD tertulis.

Teks penjelasan dalam panduan menggunakan bahasa Indonesia. Teks yang direkomendasikan untuk dimasukkan ke gambar vODD ditulis dalam bahasa Inggris.

---

## 1. Tujuan vODD

vODD harus memberi pembaca gambaran cepat mengenai:

1. tujuan model;
2. entitas dan keadaan penting saat simulasi dimulai;
3. proses yang dijalankan dan urutannya;
4. skala spasial dan temporal;
5. keluaran utama yang diamati;
6. bukti, data, dan asumsi yang membentuk model; dan
7. skenario eksperimen yang dibandingkan.

vODD bukan diagram seluruh kode, tabel semua parameter, atau pengganti ODD lengkap. Detail teknis yang tidak diperlukan untuk memahami narasi model harus tetap berada dalam dokumentasi ODD, tabel parameter, atau lampiran.

---

## 2. Prinsip narasi model

### 2.1 Narasi utama

Gunakan **siklus hidup Order** sebagai tulang punggung visual. Customer, Driver, Restaurant, dan Grocery Store ditampilkan berdasarkan perannya dalam mengubah status Order.

Alur utamanya adalah:

```text
Order creation -> preparation and fulfilment -> delivery -> completion
```

Status Order dapat ditampilkan secara halus sebagai:

```text
AVAILABLE -> ASSIGNED -> DELIVERED -> COMPLETED
```

Tambahkan `CANCELLED` sebagai hasil terminal alternatif. Jangan mengubah vODD menjadi diagram state machine yang terlalu rinci.

### 2.2 Mekanisme penelitian

Perbedaan utama kedua tipe layanan harus terlihat jelas:

```text
Food-only:  Restaurant -> Customer
Integrated: Grocery Store -> Restaurant -> Customer
```

Integrated Order selalu menggunakan kebijakan **store-first**. Urutan pickup tidak dioptimalkan berdasarkan jarak. Tujuannya adalah menggunakan interval persiapan food untuk mengambil grocery yang sebelumnya dapat menjadi waktu tunggu Driver di Restaurant.

Mekanisme tersebut adalah hipotesis yang diuji oleh model, bukan temuan yang telah terbukti sebelumnya.

---

## 3. Struktur standar gambar

Gunakan layout horizontal dengan tiga panel utama:

```text
                         PURPOSE

   INITIALISATION        SUBMODELS           OBSERVATIONS
                         process loop

                         PATTERNS

                         SCENARIOS
```

Susunan yang lebih presisi:

- **Purpose**: banner di bagian paling atas.
- **Initialisation**: panel kiri.
- **Submodels**: panel tengah dan paling dominan.
- **Observations**: panel kanan.
- **Patterns**: baris ringkas di bawah panel yang relevan.
- **Scenarios**: strip di bagian paling bawah.

Gunakan satu loop proses. Model tidak memerlukan *nested*, *sequential*, atau *parallel vODD loops*. Persiapan food dan grocery yang berjalan paralel cukup dijelaskan di dalam salah satu submodel.

---

## 4. Purpose

Gunakan satu kalimat pendek. Jangan memasukkan seluruh research question atau daftar KPI.

Teks yang direkomendasikan:

> **Evaluate the performance and trade-offs of store-first grocery integration in food-delivery operations to support platform adoption decisions.**

Kalimat ini menempatkan model sebagai alat *decision support*. Model tidak secara otomatis menentukan apakah Platform harus mengadopsi integrasi.

---

## 5. Initialisation

### 5.1 Order sebagai entitas pusat

Tampilkan Order lebih menonjol daripada entitas lain dengan warna aksen yang konsisten.

Gunakan isi berikut:

**Order - central entity**

- Food-only or integrated
- Lifecycle status
- Linked Customer, Merchants, and Driver
- Elapsed service time

Tipe Order ditetapkan sekali saat Order dibuat. Setiap Order menjalani undian Bernoulli secara independen:

```text
Integrated Order ~ Bernoulli(p_integrated)
```

Nilai `p_integrated` merupakan probabilitas individual, bukan kuota tetap. Pada `p_integrated = 0.44`, jumlah aktual integrated Order dalam satu replikasi tidak harus tepat 44%.

### 5.2 Customer

**Customer**

- Location
- Service state

Customer tetap ditampilkan sebagai agen tersendiri karena memantau Order, menerima delivery, dan berkaitan dengan aturan pembatalan.

### 5.3 Driver

**Driver**

- Location
- Activity state
- Current Order

Platform tidak ditampilkan sebagai agen. Driver mengklaim Order yang tersedia secara langsung sesuai aturan model.

### 5.4 Merchants

Gabungkan Restaurant dan Grocery Store dalam satu kelompok `Merchants`, tetapi gunakan dua ikon atau sublabel berbeda.

**Merchants**

- Restaurants and Grocery Stores
- Fixed locations
- Component preparation and handover states

Status komponen Merchant dapat dijelaskan dalam ODD tertulis sebagai:

```text
PREPARING -> READY -> HANDED_OVER
```

### 5.5 Lingkungan spasial

**Spatial environment**

- Abstract 50 x 50-cell service area
- 0.5 km per cell
- Four-directional movement

Grid merupakan ruang abstrak, bukan representasi kota tertentu. Jangan menggunakan peta kota, jaringan jalan nyata, atau elemen yang menyiratkan adanya kemacetan apabila mekanisme tersebut tidak dimodelkan.

### 5.6 Jumlah agen

Jangan menempatkan jumlah populasi sebagai fakta empiris di dalam kotak entitas. Angka seperti 300 Customer needs, 50 Drivers, 15 Restaurants, dan 15 Grocery Stores merupakan **reference experimental settings** dan lebih tepat ditempatkan pada panel Scenarios.

---

## 6. Submodels

Susun lima proses berikut searah jarum jam mengelilingi satu loop.

### 6.1 Generate Customers and Orders

Teks pendek:

- Follow the hourly demand pattern
- Assign food-only or integrated Order type
- Select the required Merchants

Jangan memasukkan rumus distribusi lengkap ke dalam gambar.

### 6.2 Update Customers and Enforce Deadlines

Teks pendek:

- Confirm delivered Orders
- Cancel overdue Orders

Jika ruang memungkinkan, tambahkan secara ringkas:

- 23-minute Driver-assignment deadline
- 60-minute total-service deadline

Delivery yang tiba tepat pada menit ke-60 masih diterima. Detail urutan pemeriksaan dan penanganan cancellation diletakkan dalam ODD tertulis, bukan dalam gambar.

### 6.3 Prepare and Hand Over Order Components

Teks pendek:

- Prepare food and grocery in parallel
- Hand over ready components

Gunakan dua garis atau ikon sederhana untuk menunjukkan bahwa Restaurant dan Grocery Store mulai menyiapkan komponen secara paralel.

### 6.4 Claim and Fulfil Orders

Teks pendek:

- Idle Drivers claim available Orders
- Follow the route defined by Order type

Tambahkan ilustrasi rute kecil:

```text
Food-only:  Restaurant -> Customer
Integrated: Grocery Store -> Restaurant -> Customer
```

Berikan penekanan pada `store-first`, tetapi jangan menggambar optimasi rute karena urutan pickup tidak dipilih berdasarkan jarak.

### 6.5 Finalise Orders and Settle Outcomes

Teks pendek:

- Close terminal Orders
- Allocate revenue for completed Orders
- Record cancellation losses

Biaya perjalanan dan emisi yang sudah terjadi tetap dihitung untuk Order yang kemudian dibatalkan. Driver tidak menerima kompensasi untuk Order yang dibatalkan. Return atau disposal setelah cancellation diabstraksikan dan tidak disimulasikan. Detail ini dapat dijelaskan pada caption atau ODD apabila tidak muat dalam gambar.

### 6.6 Skala temporal

Tulis di tengah loop:

> **1-minute timestep**

Tulis pada jalur keluar dari Submodels menuju Observations:

> **1 simulated day - 1,440 timesteps**

### 6.7 Pernyataan mekanisme

Tempatkan satu kalimat kecil di bawah atau di dekat proses fulfilment:

> **Store-first grocery pickup uses the food-preparation interval that might otherwise become Driver waiting time.**

Kalimat ini lebih tepat berada di Submodels daripada Patterns karena merupakan desain mekanisme yang diuji.

---

## 7. Observations

Panel Observations hanya menampilkan output yang diperlukan untuk memahami keputusan penelitian. Jangan memasukkan seluruh kolom output simulasi.

### 7.1 Operational productivity

Output utama:

- Completed service units per Driver-hour

Satu completed food component dan satu completed grocery component masing-masing dihitung sebagai satu service unit.

### 7.2 Food service protection

- Food completion rate
- Mean food completion time

Kelompok ini menunjukkan apakah tambahan grocery mengganggu layanan food yang sudah ada.

### 7.3 Integrated service performance

- Integrated-order completion rate
- Mean integrated completion time

Pisahkan kelompok ini dari food service protection agar performa integrated Order tidak menutupi perubahan pada seluruh permintaan food.

### 7.4 Environmental impact

- Total emissions
- Emissions per completed service unit
- Marginal emissions per completed grocery

Jangan hanya menampilkan total emissions karena skenario integrated juga menghasilkan lebih banyak service units.

### 7.5 Driver economic outcome

- Average profit per Driver-day
- Change from the food-only baseline

Aspek ekonomi bersifat tambahan dan digunakan sebagai guardrail agar peningkatan produktivitas tidak dicapai dengan menurunkan profit rata-rata Driver. Hasil ekonomi harus ditafsirkan sesuai asumsi tarif, biaya perjalanan, dan tidak adanya kompensasi cancellation.

### 7.6 Failure and loss diagnostics

Tempatkan sebagai kelompok yang secara visual lebih kecil:

- Cancellations by cause
- Unfinished Orders
- Cancelled product value

Cancelled product value merupakan output diagnostik, bukan headline penelitian.

---

## 8. Patterns

Patterns menjelaskan bukti yang digunakan untuk membangun model. Jangan mencampurkan bukti empiris dengan hipotesis yang sedang diuji.

### 8.1 Empirical inputs

- Hourly demand distribution
- Survey-based reference integration probability: `p_integrated = 0.44`
- Food and grocery preparation-time distributions

Pastikan hanya parameter yang benar-benar memiliki sumber yang disebut sebagai empirical inputs. Parameter default tanpa sumber harus diberi label assumption atau reference setting.

### 8.2 Literature-supported operational pattern

Gunakan pernyataan:

> **Mismatch between food readiness and Driver arrival can cause pickup waiting, delivery delays, and operational inefficiency.**

Pernyataan ini didukung oleh literatur mengenai ketidakpastian food processing time, dispatch, dan pengalaman kerja kurir.

Jangan menyatakan bahwa literatur telah membuktikan store-first grocery integration efektif. Efektivitas mekanisme tersebut merupakan pertanyaan yang diuji dalam penelitian ini.

### 8.3 Output validation

Jangan membuat kotak empirical output validation jika output simulasi belum dibandingkan dengan pola atau data sistem nyata. Verifikasi kode dan sensitivity analysis bukan validasi empiris.

---

## 9. Scenarios

### 9.1 Food-only baseline

- `p_integrated = 0`

Baseline merepresentasikan operasi food-only sebelum grocery ditambahkan.

### 9.2 Reference integration

- `p_integrated = 0.44`
- 300 Orders per day
- 50 Drivers
- 15 Restaurants
- 15 Grocery Stores
- Fixed store-first fulfilment

Berikan label **Reference experimental setting** agar angka-angka tersebut tidak terlihat sebagai fakta empiris.

### 9.3 Sensitivity analysis

Gunakan label ringkas:

- Integration probability
- Store-selection assumptions
- Other influential uncertain reference settings

Tidak perlu menampilkan semua level atau kombinasi parameter di dalam vODD. Rincian desain eksperimen diletakkan pada metode atau tabel skenario.

---

## 10. Aturan desain formal-minimal

### 10.1 Format

- Gunakan orientasi horizontal.
- Rancang untuk lebar dua kolom jurnal.
- Simpan master dalam format vektor yang dapat diedit, seperti SVG.
- Ekspor versi PDF untuk publikasi dan PNG beresolusi tinggi untuk pratinjau.

### 10.2 Warna

- Gunakan latar putih.
- Gunakan abu-abu gelap untuk header.
- Gunakan satu warna aksen *color-blind safe* untuk Order dan alur utamanya.
- Pastikan informasi tetap terbaca dalam grayscale.
- Jangan membedakan kategori hanya dengan warna; gunakan label, bentuk, atau pola garis.

### 10.3 Tipografi

- Gunakan satu keluarga font sans-serif yang mudah dibaca.
- Gunakan maksimal tiga tingkat ukuran: title, section header, dan body.
- Hindari singkatan yang belum didefinisikan.
- Hindari paragraf panjang di dalam gambar.
- Pastikan teks tetap terbaca setelah gambar diperkecil ke ukuran publikasi.

### 10.4 Ikon dan garis

- Gunakan ikon garis sederhana untuk Customer, Driver, Restaurant, Grocery Store, Order, dan grid.
- Hindari ilustrasi dekoratif, foto, gradient, bayangan, atau efek tiga dimensi.
- Gunakan ketebalan garis yang konsisten.
- Gunakan panah searah jarum jam untuk loop proses.

### 10.5 Konsistensi istilah

Gunakan istilah berikut secara konsisten:

- `Driver`, bukan bergantian dengan `Courier`;
- `Grocery Store`, bukan `Mart`;
- `food-only Order`;
- `integrated Order`;
- `store-first fulfilment`;
- `service unit`;
- `completed`, `cancelled`, dan `unfinished`.

Gunakan kapitalisasi konsisten untuk entitas model: `Order`, `Customer`, `Driver`, `Restaurant`, dan `Grocery Store`.

---

## 11. Urutan pembuatan secara mandiri

1. Buat kanvas horizontal dengan rasio sekitar 16:9 atau rasio lebar jurnal.
2. Tambahkan Purpose banner di atas.
3. Bagi area utama menjadi tiga kolom: Initialisation, Submodels, dan Observations.
4. Susun semua entitas dalam Initialisation dan tonjolkan Order.
5. Gambar satu loop di Submodels, lalu tempatkan lima proses searah jarum jam.
6. Tambahkan dua rute fulfilment di dekat proses `Claim and Fulfil Orders`.
7. Tambahkan resolusi dan extent temporal.
8. Kelompokkan Observations berdasarkan fungsi keputusan, bukan berdasarkan file output.
9. Tambahkan dua kotak Patterns: empirical inputs dan literature-supported operational pattern.
10. Tambahkan strip Scenarios di bagian bawah.
11. Kurangi teks sampai setiap kotak hanya berisi informasi esensial.
12. Uji keterbacaan pada ukuran publikasi dan dalam grayscale.
13. Cocokkan setiap istilah dengan ODD tertulis serta implementasi aktual.
14. Ekspor SVG, PDF, dan PNG.

---

## 12. Checklist pemeriksaan akhir

### Isi

- [ ] Purpose hanya satu kalimat dan tidak memberikan keputusan adopsi otomatis.
- [ ] Order terlihat sebagai pusat narasi.
- [ ] Customer, Driver, Restaurant, dan Grocery Store ditampilkan.
- [ ] Platform tidak ditampilkan sebagai agen aktif.
- [ ] Food-only dan integrated Order dibedakan.
- [ ] Rute store-first terlihat jelas.
- [ ] Persiapan food dan grocery ditunjukkan berjalan paralel.
- [ ] Lima Submodels berada dalam urutan yang benar.
- [ ] Spatial resolution, spatial extent, temporal resolution, dan temporal extent tersedia.
- [ ] Observations hanya memuat KPI utama dan diagnostik terpilih.
- [ ] Input empiris dibedakan dari asumsi serta reference settings.
- [ ] Baseline dan reference integration terlihat jelas.
- [ ] Sensitivity analysis tidak mendominasi gambar.

### Akurasi

- [ ] Tidak ada perilaku atau data yang ditemukan sendiri oleh pembuat gambar.
- [ ] `p_integrated` dijelaskan sebagai probabilitas Bernoulli, bukan kuota.
- [ ] Store-first tidak digambarkan sebagai hasil optimasi jarak.
- [ ] Literature-supported pattern tidak diklaim sebagai bukti efektivitas store-first.
- [ ] Platform tidak digambarkan melakukan dispatch.
- [ ] Reference population sizes tidak diklaim berasal dari data empiris.
- [ ] Terminologi cancellation dan deadline konsisten dengan ODD dan implementasi.

### Visual

- [ ] Layout mengikuti struktur vODD standar.
- [ ] Gambar terbaca dalam grayscale.
- [ ] Warna memiliki kontras yang memadai.
- [ ] Font terbaca pada ukuran jurnal.
- [ ] Tidak ada kotak yang terlalu padat.
- [ ] Ikon dan panah digunakan secara konsisten.
- [ ] File master tetap dapat diedit.

---

## 13. Caption yang dapat diadaptasi

> **Figure X. Visual ODD of the store-first integrated food-grocery delivery agent-based model.** Orders are generated as food-only or integrated using a Bernoulli draw governed by the scenario-specific integration probability. Food and grocery preparation proceed in parallel, while integrated Orders follow a fixed Grocery Store-Restaurant-Customer fulfilment sequence. The model evaluates operational productivity, food service protection, integrated service performance, environmental impacts, Driver economic outcomes, and failure diagnostics. The figure presents a concise model overview; full state variables, parameter values, scheduling rules, and submodel details are provided in the written ODD and accompanying model documentation.

Sesuaikan caption dengan kebijakan jurnal dan hapus informasi yang sudah dijelaskan secara lengkap dalam gambar.

---

## 14. Referensi utama

### Framework vODD

Szangolies, L., Rohwäder, M.-S., Ahmed, H., Jahanmiri, F., Wagner, A., Souto-Veiga, R., Grimm, V., & Gallagher, C. A. (2024). *Visual ODD: A Standardised Visualisation Illustrating the Narrative of Agent-Based Models*. Journal of Artificial Societies and Social Simulation, 27(4), 1. <https://doi.org/10.18564/jasss.5450>

### Literatur pendukung masalah waktu tunggu Driver

- Zhao, Y., Papier, F., & Teo, C.-P. (2024). *Market Thickness in Online Food Delivery Platforms: The Impact of Food Processing Times*. Manufacturing & Service Operations Management, 26(3), 853-872. <https://doi.org/10.1287/msom.2021.0354>
- Simoni, M. D., & Winkenbach, M. (2023). *Crowdsourced on-demand food delivery: An order batching and assignment algorithm*. Transportation Research Part C: Emerging Technologies, 149, 104055. <https://doi.org/10.1016/j.trc.2023.104055>
- Shaikh, R., McGregor, M., Brown, B., & Lampinen, A. (2024). *Fleeting Alliances and Frugal Collaboration in Piecework: A Video-Analysis of Food Delivery Work in India*. Computer Supported Cooperative Work. <https://doi.org/10.1007/s10606-024-09501-1>

Gunakan referensi tersebut untuk mendukung keberadaan masalah ketidakselarasan food readiness dan kedatangan Driver. Jangan menggunakannya sebagai bukti bahwa integrated store-first fulfilment pasti efektif.

---

## 15. Catatan konsistensi sebelum publikasi

Sebelum vODD difinalkan, cocokkan kembali gambar dengan versi implementasi dan ODD terbaru, khususnya:

- keberadaan dua deadline, yaitu 23 menit untuk assignment dan 60 menit untuk total service;
- definisi delivery tepat pada menit ke-60;
- state yang dapat mengalami cancellation;
- pencatatan product loss setelah cancellation;
- aturan tidak adanya kompensasi Driver;
- jumlah populasi pada reference scenario; dan
- daftar sensitivity factors yang benar-benar digunakan.

Jika terdapat perbedaan antara diskusi konseptual, ODD tertulis, dan implementasi, jangan menyesuaikan gambar secara diam-diam. Selesaikan perbedaannya terlebih dahulu, lalu gunakan definisi yang sama pada ketiganya.
