# Rumusan dan Desain Penelitian

## Tujuan

Penelitian mengevaluasi aturan pemilihan Store dan urutan pickup pada layanan
integrated, kemudian membandingkan konfigurasi integrated yang dipilih dengan
layanan separated. Kinerja diukur dari sisi Customer, Driver, Restaurant, Store,
Platform, dan emisi armada. Setiap Customer memesan food dan grocery.

## Mekanisme layanan

### Separated

Satu Customer membuat satu order food dan satu order grocery. Kedua order
memiliki `customer_id`/`request_id` yang sama, tetapi mempunyai `order_id`,
matching Driver, perjalanan, ongkir, status, dan settlement yang terpisah.
Keduanya dapat dilayani Driver berbeda.

```text
Customer A -> food order    -> Restaurant -> Customer A
Customer A -> grocery order -> Store      -> Customer A
```

### Integrated

Satu Customer membuat satu order dengan komponen food dan grocery. Satu Driver
mengambil kedua komponen dalam satu rangkaian perjalanan dan mengirimkannya
kepada Customer yang sama.

```text
Customer A -> integrated order -> Store + Restaurant -> Customer A
```

## Desain eksperimen

### Tahap 1 — Konfigurasi integrated

Eksperimen menggunakan faktorial penuh 3 × 3 dengan dua faktor independen.

| Faktor | Level |
|---|---|
| `store_selection` | `near_restaurant`, `near_customer`, `no_restriction` |
| `pickup_order` | `grocery_first`, `food_first`, `nearest_first` |

Sembilan kombinasi diberi `scenario_id` 1–9 menurut urutan level pada tabel,
dengan `pickup_order` berganti lebih dulu dalam setiap level `store_selection`.
Dengan R replikasi per kombinasi, terdapat 9R run dan `seed_id` global 1–9R.
Nilai `seed_id` identik dengan seed engine. Sebagai contoh, 30 replikasi per
kombinasi menghasilkan 270 run.

### Tahap 2 — Integrated terpilih dan separated

Peneliti memilih satu konfigurasi setelah meninjau 12 KPI Tahap 1 dan
memberikan `scenario_id` pilihan ke runner. Kedua kelompok memakai aturan
pemilihan Store yang sama dari konfigurasi pilihan. Urutan pickup terpilih
berlaku pada integrated. Dalam separated, setiap order hanya mengunjungi satu
merchant. Replikasi Tahap 2 menggunakan seed unik mulai dari seed terbesar
Tahap 1 ditambah satu. Dengan R replikasi per kelompok, terdapat 2R run baru.

Kedua tahap menggunakan 300 Customer, 25 Driver, 15 Restaurant, dan 15 Store
per run. Prioritas order adalah `nearest`, pengali persiapan 1,0, jendela
kedatangan 1.440 menit, dan batas tambahan rute dinonaktifkan. Simulasi
melanjutkan order yang sudah masuk setelah tengah malam sampai selesai atau
batal. Separated menghasilkan 600 order operasional untuk 300 Customer.

## Operasionalisasi faktor dan parameter tetap

`near_customer` memilih Store berjarak Manhattan minimum ke Customer.
`near_restaurant` memilih Store berjarak Manhattan minimum ke Restaurant yang
terpilih untuk request yang sama. Pada kedua level ini, indeks Store terendah
memecahkan seri. `no_restriction` memilih satu Store secara acak merata dari
seluruh Store.

`grocery_first` mengunjungi Store dahulu. `food_first` mengunjungi Restaurant
dahulu. `nearest_first` memakai jarak Manhattan dari posisi Driver saat
penugasan. Jika jaraknya sama, Driver mengunjungi Store dahulu. Urutan dikunci
untuk seluruh penugasan. Ongkir integrated tetap dihitung dari jarak Manhattan
Store → Restaurant → Customer untuk ketiga level.

Food dan grocery dipesan pada tick kedatangan Customer (`immediate`) dalam
kedua tahap.

Batas pencocokan kurir adalah 8 menit sejak order dibuat. Untuk food
terpisah maupun order gabungan, hitungan dimulai saat food dipesan. Untuk
grocery terpisah, hitungan dimulai saat grocery dipesan. Batas ini hanya
berlaku selama kurir belum ditugaskan. Ambang tetap 8 menit membulatkan rerata
7,5 menit dari asumsi *matching patience* pada studi acuan.
[Referensi matching](https://doi.org/10.1016/j.trb.2024.103082)

Durasi persiapan food mengikuti normal terpotong pada 5–120 menit dengan
parameter normal asal μ = 17 menit dan σ = 10 menit.
[Referensi persiapan food](https://doi.org/10.3390/urbansci8010017)

Durasi persiapan grocery mengikuti lognormal dengan μ = 2,3029 dan σ = 0,6806
pada skala log natural menit. Parameter diperoleh melalui metode momen dari
rerata 12,61 menit dan simpangan baku 9,68 menit untuk waktu pemenuhan per
pesanan pada Tabel 6 studi acuan. Kedua durasi dibulatkan ke atas ke menit utuh.
[Referensi persiapan grocery](https://doi.org/10.3390/su16104270)

Nilai setiap komponen food dan grocery ditetapkan sebesar Rp50.000 untuk
mengendalikan variasi nilai pesanan. Satu run memakai satu mode pengiriman
secara konsisten. CLI simulator memakai `integrated` sebagai default dan
menerima `--delivery-mode separated` untuk mode terpisah.

## Variabel dependen

Sebanyak 12 variabel dependen berskala numerik dicatat satu kali per run.

| Variabel | Definisi ringkas |
|---|---|
| `customer_lead_time` | Rata-rata waktu dari order food sampai kedua kebutuhan Customer selesai |
| `driver_idle_time` | Rata-rata idle Driver di antara dua penugasan |
| `driver_merchant_wait_duration` | Rata-rata jumlah waktu tunggu pickup food dan grocery per kebutuhan selesai |
| `driver_profit` | Total revenue Driver dikurangi total biaya perjalanan |
| `restaurant_revenue` | Total revenue seluruh Restaurant dari settlement selesai |
| `store_revenue` | Total revenue seluruh Store dari settlement selesai |
| `platform_revenue` | Total revenue Platform dari settlement selesai |
| `driver_completion_rate` | Persentase kebutuhan Customer yang selesai lengkap |
| `total_emission_g_co2` | Total CO₂ armada dalam gram, dari faktor 42 g/km |
| `total_emission_g_co` | Total CO armada dalam gram, dari faktor 0,834 g/km |
| `total_emission_g_nox` | Total NOₓ armada dalam gram, dari faktor 0,033 g/km |
| `total_emission_g_pm` | Total PM armada dalam gram, dari faktor 0,0035 g/km |

Keempat total emisi dihitung dengan mengalikan jarak aktual armada selama run
dengan faktor masing-masing polutan. Jarak pickup dan perjalanan yang belum
selesai ikut dihitung.

Untuk separated, satu kebutuhan Customer selesai hanya jika order food dan
grocery sama-sama `COMPLETED`. Untuk integrated, kebutuhan selesai jika order
gabungan `COMPLETED`. Definisi ini mempertahankan penyebut yang sama meskipun
separated menghasilkan dua order operasional per Customer.

Lead time separated dihitung sebagai waktu penyelesaian terakhir dari kedua
order dikurangi waktu pembuatan order food. Lead time integrated dihitung dari
waktu pembuatan food sampai order gabungan selesai.

Definisi lengkap, satuan, serta aturan observasi tersedia pada
[katalog output eksperimen](note/experiment_kpi_groups.md).

## Kontrak data

Controller menulis satu baris per run ke `experiment_results.csv`. Tahap 1
menggunakan 16 kolom dengan urutan berikut.

```text
scenario_id, seed_id, store_selection, pickup_order,
customer_lead_time, driver_idle_time,
driver_merchant_wait_duration, driver_profit, restaurant_revenue,
store_revenue, platform_revenue, driver_completion_rate,
total_emission_g_co2, total_emission_g_co, total_emission_g_nox, total_emission_g_pm
```

Tahap 2 menggunakan 15 kolom, yaitu `scenario_id`, `seed_id`, `delivery_mode`,
dan 12 KPI dalam urutan yang sama. Kolom ID dan faktor berskala nominal.
Waktu dilaporkan dalam menit, nilai finansial dalam rupiah, completion rate
pada skala 0–100, dan emisi dalam gram per polutan. `metadata.json` menyimpan skenario,
parameter tetap, pemetaan seed, dan untuk Tahap 2 rujukan ke konfigurasi pilihan.
Tahap 2 memakai metadata Tahap 1 yang dibuat dengan parameter pencocokan,
persiapan, nilai produk, dan emisi yang berlaku pada saat perbandingan.

Output dari desain terdahulu, termasuk faktorial 2 × 2 × 2 dan eksperimen
food-only, tetap dibaca menggunakan kontrak desain asalnya.

## Analisis

Unit analisis adalah satu hari simulasi. Untuk Tahap 1, model faktorial
independen mengestimasi dua efek utama dan interaksinya untuk setiap KPI.

```text
Y ~ store_selection * pickup_order
```

Tahap 2 membandingkan integrated terpilih dan separated sebagai dua sampel
independen menggunakan data baru dari Tahap 2. Analisis dan pemilihan
konfigurasi dilakukan di luar controller simulasi.

Rata-rata waktu harus dibaca bersama `driver_completion_rate` karena waktu hanya
menggunakan kebutuhan Customer yang selesai lengkap. Revenue dan profit adalah
total per run, sedangkan tiga metrik waktu adalah rata-rata observasi yang
memenuhi definisinya.

## Batas model

Model menggunakan grid Manhattan tanpa hambatan, satu tick per menit, dan
merchant tanpa batas kapasitas. Handover berlangsung seketika setelah komponen
siap dan Driver berada pada state pickup. Biaya perjalanan merupakan proxy
Rp200 per perpindahan 0,5 km atau Rp400/km, bukan pengukuran konsumsi BBM.
Nilai produk, persiapan, tarif, pajak, dan pembagian revenue merupakan input
model. Durasi persiapan dari studi rujukan diadaptasi ke skenario penelitian ini.
