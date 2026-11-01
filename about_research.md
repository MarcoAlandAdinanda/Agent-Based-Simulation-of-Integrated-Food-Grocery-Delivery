# Rumusan Penelitian

## Kontrak pencatatan eksperimen aktif (1 November 2026)

Eksperimen aktif tidak lagi dipisahkan menjadi mode DOE dan sensitivity. Satu eksperimen faktorial terpadu menghasilkan tiga jenis output: `food-only_results.csv`, `integration_results.csv`, dan 18 file `paired_results_{nama_metric}.csv` (20 file fisik). Controller simulasi tidak melakukan ANOVA atau uji statistik. Output memakai dua kategori: **produktivitas** (17 indikator waktu, finansial dan kualitas dari Customer, Driver, Restaurant, Store, Platform) dan **emisi** (satu kolom `total_emission_g_co2` untuk seluruh Driver sepanjang run). Definisi lengkap, agregasi dan batas model mengikuti [katalog KPI](note/experiment_kpi_groups.md). Kontrak ini menggantikan daftar variabel output pada uraian konseptual di bawah; RQ dan formula analisis terdahulu bukan daftar kolom CSV aktif.

Total emission hanya menghitung seluruh perpindahan aktual seluruh Driver sepanjang run x 30 gram CO2, termasuk perjalanan pesanan belum selesai. Emisi idle/menunggu merchant tidak dihitung. Biaya BBM memakai proxy biaya perjalanan Rp200/perpindahan (Rp400/km), bukan pengukuran konsumsi. Seluruh indikator Store kosong/null pada food-only karena tidak berlaku. Handover masih seketika. Hasil eksperimen terdahulu tidak dihitung ulang.


## Latar Belakang dan Tujuan

Penelitian ini bertujuan membandingkan mode *food-only* dan *integrated* dari empat aspek: produktivitas, ekonomi, tingkat layanan (*service level*), dan emisi.

Integrasi yang dimaksud adalah pemenuhan kebutuhan food dan grocery melalui satu rangkaian layanan terintegrasi. Kondisi pembanding atau baseline penelitian adalah sistem *food-only*, yaitu kondisi awal sebelum layanan grocery ditambahkan. Penelitian ini tidak membandingkan sistem terintegrasi dengan dua layanan food dan grocery yang dioperasikan secara terpisah.

## Klasifikasi KPI Berdasarkan Subjek

KPI diklasifikasikan berdasarkan subjek yang kinerja, pengalaman, sumber daya, atau dampaknya diukur, bukan berdasarkan nomor *research question*. Klasifikasi kanonis penelitian adalah:

| Subjek | Ruang lingkup KPI |
| --- | --- |
| **Customer** | Penyelesaian, pembatalan, order belum selesai, dan waktu layanan untuk seluruh permintaan food maupun khusus order integrated. |
| **Driver** | Produktivitas, utilisasi, waktu tunggu pickup, perjalanan, pendapatan, biaya operasi, dan profit. |
| **Merchant** | Komponen yang diterima/diproses/diserahkan, pembatalan saat persiapan, disposal/return, nilai produk terdampak, dan revenue Restaurant/Store. |
| **Platform** | Revenue residual Platform dan turunannya per order. |
| **Environment** | Emisi total, intensitas emisi, emisi per order/output, dan efek emisi marginal. |
| **System** | Output lintas-subjek seperti total completed service units dan perubahan output layanan. |

Satu KPI memiliki tepat satu subjek kanonis. *Research question* menggunakan satu atau beberapa KPI dari klasifikasi tersebut sebagai lensa analisis. Dengan demikian, RQ tetap menentukan kontrast, interpretasi, dan pengujian statistik, tetapi tidak menjadi kategori pemilik KPI. Sebagai contoh, RQ produktivitas menggunakan KPI Driver dan System, RQ ekonomi menggunakan KPI Platform, Driver, dan Merchant, sedangkan RQ service level menggunakan KPI Customer serta KPI tunggu pickup milik Driver.

Waktu tunggu pickup diklasifikasikan sebagai KPI Driver karena observasinya menghitung aktivasi Driver yang menunggu handover di Merchant. Dampaknya terhadap Customer tetap dapat digunakan dalam analisis service level tanpa mengubah subjek KPI. KPI Merchant dan status komponen terutama menjadi indikator diagnostik untuk menjelaskan perubahan KPI Customer dan Driver.

## Research Questions

Penelitian ini memiliki empat research question yang setara, tanpa pembagian pertanyaan utama dan subpertanyaan.

### RQ 1 — Produktivitas

> **RQ 1:** Bagaimana perbedaan produktivitas layanan antara mode *food-only* dan *integrated*?

Aspek yang digunakan untuk menilai produktivitas meliputi:

- utilisasi Driver;
- jumlah unit layanan yang diselesaikan;
- unit layanan selesai per jam Driver; dan
- unit layanan selesai per kilometer perjalanan.

KPI produktivitas utama yang disepakati adalah jumlah unit layanan selesai per Driver-jam:

\[
P = \frac{N_F + N_G}{M \times T}
\]

dengan \(N_F\) sebagai jumlah layanan food selesai, \(N_G\) sebagai jumlah layanan grocery selesai, \(M\) sebagai jumlah Driver, dan \(T\) sebagai durasi operasi dalam jam. Satu food dan satu grocery masing-masing dihitung sebagai satu unit layanan yang setara tanpa pembobotan. Dalam model, satu order food-only yang berstatus `COMPLETED` menghasilkan satu unit, sedangkan satu order integrated yang berstatus `COMPLETED` menghasilkan dua unit. Status `HANDED_OVER` tidak dihitung sebagai layanan selesai.

Perubahan produktivitas dilaporkan sebagai selisih absolut dan relatif terhadap baseline food-only:

\[
\Delta P = P_{integrated} - P_{food-only}
\]

\[
\Delta P_{\%} = \frac{P_{integrated} - P_{food-only}}{P_{food-only}} \times 100\%
\]

Utilisasi Driver tidak digunakan sebagai satu-satunya indikator karena utilisasi yang lebih tinggi juga dapat disebabkan oleh bertambahnya beban perjalanan atau waktu tunggu. KPI pendukung mencakup unit layanan selesai per busy Driver-hour dan per kilometer.

### RQ 2 — Ekonomi

> **RQ 2:** Bagaimana perbedaan pendapatan platform, driver, dan merchant serta keuntungan driver antara mode *food-only* dan *integrated*?

Indikator ekonomi yang dibandingkan adalah:

- pendapatan Platform per order (`platform_revenue_per_order`);
- pendapatan Driver per order (`driver_revenue_per_order`);
- pendapatan Merchant per order (`merchant_revenue_per_order`);
- keuntungan Driver per order (`driver_profit_per_order`); dan
- keuntungan Driver per Driver (`driver_profit_per_driver`).

Pendapatan Merchant merupakan gabungan pendapatan Restaurant dan Grocery Store. Keuntungan Driver dihitung sebagai pendapatan Driver setelah dikurangi biaya operasional perjalanan. Penyebut seluruh indikator per order adalah jumlah order yang dihasilkan dalam run, termasuk order batal dan belum selesai. Setiap indikator dibandingkan dengan definisi dan penyebut yang sama pada kedua mode.

### RQ 3 — Service Level

> **RQ 3:** Bagaimana perbedaan tingkat penyelesaian, pembatalan, dan waktu layanan antara mode *food-only* dan *integrated*?

Aspek *service level* yang dapat dievaluasi meliputi:

- completion rate;
- cancellation rate;
- unfinished-order rate pada akhir horizon simulasi;
- rata-rata waktu penyelesaian dan waktu tunggu pickup pada order yang memiliki observasi lengkap.

Evaluasi RQ 3 menggunakan pengujian statistik berpasangan. Setiap hasil skenario integrated dipasangkan dengan baseline *food-only* dari *seed*, permintaan, posisi awal, dan urutan aktivasi Driver yang sama. Untuk setiap KPI dihitung selisih (d_r=Y_{integrated,r}-Y_{food-only,r}), lalu diuji hipotesis dua arah (H_0): pusat selisih sama dengan nol, pada tingkat signifikansi α = 0,05. Uji Shapiro–Wilk diterapkan pada selisih antarpasangan. Jika normalitas tidak ditolak digunakan *paired t-test*; jika ditolak digunakan *Wilcoxon signed-rank test*. Untuk keluarga KPI utama dalam satu kondisi digunakan koreksi Holm. Selain *p-value* mentah dan terkoreksi, hasil melaporkan selisih rata-rata, interval bootstrap 95%, dan *Cohen's* (d_z) jika terdefinisi. Dengan demikian, pengujian ini menilai signifikansi statistik, bukan margin *non-inferiority* atau threshold kelayakan praktis.

Eksperimen menggunakan satu faktorial penuh empat faktor: jumlah order harian 225/300/375, Driver 9/12/15, Restaurant 38/50/62, dan Grocery Store 11/15/19. Probabilitas integrasi 0,44 dan kedua pengali persiapan 1,0 ditahan tetap. `order_priority=nearest`, Store terdekat ke Restaurant, urutan pickup grocery-first, dan tanpa batas tambahan rute merupakan pengaturan tetap, bukan faktor. Seluruh kondisi dalam satu replikasi memakai skenario eksogen dan seed yang sama.

Setiap replikasi menjalankan 81 skenario food-grocery dan 27 baseline food-only unik. Jumlah Store tidak berlaku pada food-only, sehingga satu baseline untuk kombinasi Customer–Driver–Restaurant digunakan kembali pada tiga level Store. Terdapat 108 run unik per replikasi atau 3.240 run untuk 30 replikasi. Untuk menjaga struktur tabel simetris, `food-only_results.csv`, `integration_results.csv`, dan setiap file paired masing-masing memuat 81 baris per replikasi dengan ID seperti `R01_S001`. Selisih paired didefinisikan sebagai `integration - food_only`; analisis statistik dilakukan di luar controller simulasi.

Service level dinilai melalui dua dimensi yang disepakati. Dimensi pertama adalah **food service protection** untuk seluruh permintaan food, dengan KPI utama food completion rate dan mean food completion time. KPI pendukungnya adalah food cancellation rate, food unfinished rate, mean food pickup waiting time, serta mean food post-pickup delivery time. Food post-pickup delivery time dihitung dari handover food sampai order tiba di Customer.

Pada tabel eksperimen, KPI dimensi ini selalu menggunakan nama eksplisit berawalan `food_`. Alias generik seperti `completion_rate`, `cancellation_rate`, `active_rate`, dan `mean_completion_ticks` tidak digunakan agar populasi pengukuran tetap jelas dan definisinya tidak bergantung pada asumsi bahwa seluruh order selalu mengandung food.

Dimensi kedua adalah **integrated customer experience**, dengan KPI utama integrated-order completion rate dan mean integrated completion time. KPI pendukungnya adalah integrated cancellation rate, integrated unfinished rate, serta mean pickup waiting time untuk komponen food dan grocery pada order integrated.

On-time completion rate tidak digunakan karena penelitian tidak memiliki data empiris atau SLA yang dapat digunakan untuk menetapkan target waktu yang defensibel. Seluruh metrik waktu dilaporkan sebagai mean aritmetika per run agar setiap replikasi menghasilkan satu nilai yang dapat digunakan dalam analisis berpasangan. Metrik waktu harus dibaca bersama completion, cancellation, dan unfinished rate karena mean hanya menggunakan order dengan observasi waktu yang lengkap.

### RQ 4 — Emisi

> **RQ 4:** Bagaimana perbedaan total emisi dan emisi per unit layanan yang diselesaikan antara mode *food-only* dan *integrated*?

Pengukuran emisi perlu menggunakan denominator yang memungkinkan perbandingan secara adil. Kandidat ukuran meliputi:

- total emisi sistem;
- emisi per order yang diselesaikan;
- emisi per komponen food atau grocery yang diselesaikan;
- emisi per kebutuhan food–grocery yang dipenuhi; dan
- tambahan emisi untuk setiap tambahan komponen grocery yang berhasil dilayani.

KPI emisi utama yang disepakati adalah emission intensity:

\[
EI = \frac{E}{N_F + N_G}
\]

dengan \(E\) sebagai total unit emisi, sedangkan \(N_F+N_G\) adalah completed service units. Perubahan absolut dan relatif terhadap baseline adalah:

\[
\Delta EI = EI_{integrated} - EI_{food-only}
\]

\[
\Delta EI_{\%} = \frac{EI_{integrated}-EI_{food-only}}{EI_{food-only}}\times100\%
\]

KPI tambahan pertama adalah total emission \(E\), termasuk perubahan absolut \(\Delta E=E_{integrated}-E_{food-only}\) dan persentasenya. KPI tambahan kedua adalah marginal emission:

\[
ME_G = \frac{E_{integrated}-E_{food-only}}{N_{G,integrated}}
\]

untuk tambahan emisi per completed grocery, serta:

\[
ME_S = \frac{E_{integrated}-E_{food-only}}{(N_{F,integrated}+N_{G,integrated})-N_{F,food-only}}
\]

untuk tambahan emisi per tambahan output layanan bersih. \(ME_S\) hanya diinterpretasikan ketika tambahan output layanan bersih bernilai positif. Persentase perubahan output juga dibandingkan dengan persentase perubahan emisi; emission intensity membaik ketika output meningkat lebih cepat daripada emisi.

Karena baseline hanya melayani food, total emisi pada kondisi integrated dapat meningkat akibat bertambahnya output layanan. Oleh sebab itu, klaim lingkungan membedakan perubahan total emisi dari perubahan intensitas emisi. Penurunan intensitas emisi menunjukkan pemanfaatan operasi yang lebih efisien, tetapi tidak selalu berarti total emisi absolut menurun. Interpretasi trade-off tersebut dibahas setelah hasil eksperimen tersedia dan tidak dijadikan threshold keberhasilan yang ditetapkan sebelumnya.

Emisi perjalanan dihitung menggunakan asumsi skenario motor rendah karbon dengan faktor emisi 60 g CO2/km. Nilai ini adalah asumsi penelitian, bukan hasil pengukuran kendaraan dalam penelitian. Dengan kecepatan representatif 30 km/jam, satu menit perjalanan setara dengan 0,5 km. Karena satu tick adalah satu menit dan paling banyak menghasilkan satu perpindahan grid, satu perpindahan grid merepresentasikan 0,5 km. Oleh karena itu:

\[
E_{grid}=60\ \text{g CO}_2/\text{km}\times0{,}5\ \text{km/grid}=30\ \text{g CO}_2/\text{grid}.
\]

Tick tanpa perpindahan tidak menambah emisi.

Probabilitas integrasi referensi \(p=0{,}44\) berasal dari nilai rata-rata data survei primer. Nilai 0,22 dan 0,66 digunakan sebagai level sensitivitas di sekitar kondisi referensi dan bukan sebagai estimasi tambahan dari populasi.

## Kriteria Umum Keberhasilan Integrasi

Hasil perbandingan kedua mode dibahas melalui empat aspek berikut:

1. perbedaan produktivitas operasional dalam memenuhi kebutuhan layanan;
2. perbedaan pendapatan Platform, Driver, dan Merchant serta keuntungan Driver;
3. perbedaan *service level* layanan food, disertai gambaran pengalaman pelanggan integrated; dan
4. perbedaan total emisi dan emisi per unit layanan selesai.

Keempat aspek perlu dinilai secara bersama-sama. Peningkatan satu KPI saja belum cukup untuk menyimpulkan bahwa integrasi memberikan perbaikan sistem secara keseluruhan.

## Batasan dan Pembahasan Lanjutan

Desain eksperimen dan hipotesis statistik tidak mensyaratkan threshold besar efek yang ditentukan peneliti. Keputusan apakah besar efek cukup bermakna untuk implementasi merupakan ranah decision maker setelah membaca hasil penelitian. Pembahasan hasil akan tetap menjelaskan besar dan arah efek, ketidakpastian statistik, serta trade-off antar-KPI tanpa menetapkan keputusan implementasi.

Parameter baseline model mencakup persiapan grocery Normal(31, 19) menit, nilai grocery Normal(Rp42.491, Rp29.634), 15 grocery store, 300 order per hari, 12 Driver, 50 Restaurant, timeout 23 menit, dan pemilihan store uniform. Dalam DOE F1–F6, durasi persiapan food dan grocery setiap order dikalikan dengan level 0,75/1/1,25. Parameter tersebut perlu dibedakan dalam pelaporan antara yang berasal dari data dan yang merupakan asumsi skenario.

Interpretasi trade-off emisi akan disusun secara terpisah pada bagian hasil dan pembahasan setelah keluaran eksperimen tersedia.
