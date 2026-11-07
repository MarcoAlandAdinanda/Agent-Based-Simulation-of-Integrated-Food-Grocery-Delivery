# Rumusan dan Desain Penelitian

## Tujuan

Penelitian mengevaluasi pengaruh mekanisme pengantaran food--grocery terhadap
kinerja Customer, Driver, Restaurant, Store, dan Platform. Customer yang sama
selalu memesan food dan grocery. Perbedaan utama adalah apakah kedua kebutuhan
tersebut dikirim sebagai dua order terpisah atau satu pengantaran terintegrasi.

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

Eksperimen menggunakan faktorial penuh 2 x 2 x 2 dengan tiga faktor
*between-subject*:

| Faktor | Level |
|---|---|
| `delivery_mode` | `separated`, `integrated` |
| `store_preference` | `near_customer`, `near_restaurant` |
| `grocery_order_timing` | `immediate`, `delayed` |

Delapan sel eksperimen diberi `scenario_id` integer 1--8. Setiap sel mempunyai
jumlah replikasi yang sama. Seluruh 8R run menggunakan `seed_id` global 1--8R
tanpa pengulangan saat skenario berganti. Nilai `seed_id` identik dengan random
seed engine dan bukan faktor keempat.

Dengan R replikasi per skenario, jumlah run adalah 8R. Sebagai contoh, 30
replikasi menghasilkan 240 run dan 50 replikasi menghasilkan 400 run.

Jumlah Customer, Driver, Restaurant, dan Store bukan faktor. Nilai tetap aktif
adalah 300 Customer, 50 Driver, 15 Restaurant, dan 15 Store per run. Separated
menghasilkan 600 order operasional atau 12 order per Driver; masing-masing aliran
food dan grocery menghasilkan 20 komponen per merchant. Kebijakan
tetap lainnya adalah prioritas order `nearest`, pickup integrated
`grocery_first`, pengali persiapan 1,0, jendela kedatangan 1.440 menit, dan
tanpa batas tambahan rute. Setelah tengah malam, simulasi memproses semua
pesanan pelanggan yang sudah masuk, termasuk grocery tertunda, sampai selesai
atau batal.

## Operasionalisasi faktor

`store_preference=near_customer` memilih Store dengan jarak Manhattan minimum
ke Customer. `near_restaurant` memilih Store dengan jarak Manhattan minimum ke
Restaurant. Jika jarak seri, Store dengan indeks terendah dipilih.

Food selalu dipesan pada tick kedatangan Customer. Pada `immediate`, grocery
dipesan pada tick yang sama. Pada `delayed`, grocery dipesan tepat 10 menit
kemudian.

Dalam separated-delayed, food tersedia untuk matching segera dan order grocery
baru dibuat 10 menit kemudian. Dalam integrated-delayed, persiapan food dimulai
segera, komponen grocery mulai diproses 10 menit kemudian, dan order gabungan
baru tersedia untuk matching setelah grocery dipesan. Dengan demikian integrated
tetap menggunakan satu Driver dan satu pengantaran.

Batas pencocokan kurir adalah 23 menit sejak order dibuat. Untuk food
terpisah maupun order gabungan, hitungan dimulai saat food dipesan. Untuk
grocery terpisah, hitungan dimulai saat grocery dipesan. Batas ini hanya
berlaku selama kurir belum ditugaskan.

## Variabel dependen

Sembilan variabel dependen berskala numerik dicatat satu kali per run:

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
| `total_emission_g_co2` | Total emisi seluruh perpindahan aktual Driver selama run |

Untuk separated, satu kebutuhan Customer selesai hanya jika order food dan
grocery sama-sama `COMPLETED`. Untuk integrated, kebutuhan selesai jika order
gabungan `COMPLETED`. Definisi ini mempertahankan penyebut yang sama meskipun
separated menghasilkan dua order operasional per Customer.

Lead time separated dihitung sebagai waktu penyelesaian terakhir dari kedua
order dikurangi waktu pembuatan order food. Lead time integrated dihitung dari
waktu pembuatan food sampai order gabungan selesai. Karena itu jeda 10 menit
pada `delayed` termasuk dalam waktu tunggu Customer.

Definisi lengkap, satuan, serta aturan observasi tersedia pada
[katalog output eksperimen](note/experiment_kpi_groups.md).

## Kontrak data

Controller menghasilkan `experiment_results.csv` dengan tepat 14 kolom:

```text
scenario_id, seed_id, delivery_mode, store_preference,
grocery_order_timing, customer_lead_time, driver_idle_time,
driver_merchant_wait_duration, driver_profit, restaurant_revenue,
store_revenue, platform_revenue, driver_completion_rate,
total_emission_g_co2
```

Lima kolom pertama nominal dan sembilan kolom terakhir *scale*. Waktu dilaporkan
dalam menit, nilai finansial dalam rupiah, completion rate pada skala 0--100,
dan emisi dalam gram CO2. `seed_id` adalah identifier run global mulai dari 1
sekaligus nilai random seed aktual yang digunakan engine. Pemetaan skenario dan
`seed_id` juga disimpan pada `metadata.json`.

Output lama dengan desain food-only versus probabilistic integration adalah
arsip desain terdahulu. Output tersebut tidak boleh digabung atau diberi label
ulang sebagai hasil desain 2 x 2 x 2 saat ini.

## Analisis

Karena ketiga faktor bersifat between-subject dan setiap run mempunyai seed
unik, analisis menggunakan model faktorial independen:

```text
Y ~ delivery_mode * store_preference * grocery_order_timing
```

Model tersebut mengestimasi tiga efek utama, tiga interaksi dua arah, dan satu
interaksi tiga arah untuk masing-masing variabel dependen. Analisis statistik
dilakukan di luar controller simulasi; controller hanya menghasilkan data run.

Rata-rata waktu harus dibaca bersama `driver_completion_rate` karena waktu hanya
menggunakan kebutuhan Customer yang selesai lengkap. Revenue dan profit adalah
total per run, sedangkan tiga metrik waktu adalah rata-rata observasi yang
memenuhi definisinya.

## Batas model

Model menggunakan grid Manhattan tanpa hambatan, satu tick per menit, dan
merchant tanpa batas kapasitas. Handover berlangsung seketika setelah komponen
siap dan Driver berada pada state pickup. Biaya perjalanan merupakan proxy
Rp200 per perpindahan 0,5 km atau Rp400/km, bukan pengukuran konsumsi BBM.
Parameter nilai produk, persiapan, tarif, pajak, dan pembagian revenue tetap
merupakan asumsi/model input yang harus dipisahkan dari temuan empiris ketika
hasil dibahas.
