# Notasi Global dan Kontrak Model

[Indeks](00_pseudocode_index.md) · [Prosedur simulasi](02_simulation_procedure.md)

## 1. Konvensi penulisan

Satu atribut menyimpan satu nilai: koordinat dipisahkan menjadi x dan y; referensi order/agen menyimpan satu ID. Himpunan dan tabel berindeks adalah struktur pengelolaan data, bukan atribut yang mencampur lokasi, state, atau progress dalam satu nilai.

Pseudocode memakai transliterasi ASCII: `u[o]` = u_o, `q[m,o]` = q_mo, `wF[d]` = w_d^F. `NONE` = ∅; `TRUE/FALSE` adalah boolean. `←` berarti assignment, `=` berarti perbandingan, `AND/OR` adalah operasi logika. `Normal(mu, sigma^2)` menyatakan variance sebagai argumen kedua; jika library menerima standard deviation, berikan sigma. `ceil` adalah pembulatan ke atas.

Tidak ada `d_c` atau `d_m` yang menduplikasi assignment: semua agen membaca `d[o]`. Tipe order memakai F/I, sedangkan tipe Merchant memakai R/S. Simbol grocery G pada harga/driver bukan tipe Merchant.

## 2. Waktu, ruang, dan populasi

| Notasi | Pseudocode | Definisi/nilai |
|---|---|---|
| t | `t` | Tick saat ini, integer 0 sampai T−1 |
| T | `T` | Horizon 1440 tick |
| Δt | `dt` | 1 menit/tick |
| z | `z` | Seed skenario default 42 |
| τ | `tau` | Batas unassigned waiting 60 tick |
| X, Y | `X`, `Y` | Lebar/tinggi grid; masing-masing 50 |
| 𝒢 | `Grid` | MultiGrid non-toroidal dengan 2500 cell |
| x_i, y_i | `x[i]`, `y[i]` | Koordinat scalar agen i, integer 0–49 |
| N_D, N_M | `ND`, `NM` | Jumlah Driver 5 dan Merchant 50 |
| N_R, N_S | `NR`, `NS` | Jumlah restaurant 35 dan store 15 |
| 𝒟, 𝓜 | `Drivers`, `Merchants` | Himpunan ID agen permanen |
| 𝒞_A | `ActiveCustomers` | Himpunan Customer yang belum EXIT |
| D_F | `DF` | Jumlah customer food per hari, 300 |
| p_I | `pI` | Probabilitas integrasi, input [0,1] |
| 𝓗 | `H` | Profil demand CSV 24 jam |
| h, j | `h`, `j` | Indeks jam 0–23 dan menit dalam jam 0–59 |
| v_h, π_h | `v[h]`, `pi[h]` | Bobot demand dan proporsi v_h / Σ_h v_h |
| D_h | `Dh[h]` | Demand integer jam h; Σ_h D_h = D_F |
| n_t | `n[t]` | Customer baru pada tick t; Σ_t n_t = D_F |

Jam tampilan = floor(t/60); menit tampilan = t mod 60. ID Driver, Merchant, dan Customer diberi namespace berbeda agar tabel `x[i]` dan `y[i]` tidak bertabrakan. Posisi Customer tetap selama order dilayani; tujuan delivery tidak bergerak.

## 3. Order sebagai objek data bersama

| Notasi | Pseudocode | Definisi |
|---|---|---|
| o, c, d, m | `o`, `c`, `d`, `m` | ID unik order, customer, driver, merchant |
| 𝒪 | `Orders` | Seluruh record order, termasuk histori terminal |
| 𝒪_L | `LiveOrders` | Order dengan u_o ∈ {AVAILABLE, ASSIGNED, DELIVERED} |
| 𝒪_A | `AvailableOrders` | Order dengan u_o = AVAILABLE dan d_o = ∅; dihitung ulang saat matching |
| k_o | `k[o]` | F = FOOD_ONLY atau I = INTEGRATED |
| u_o | `u[o]` | Status keseluruhan order |
| c_o | `c[o]` | Pemilik order |
| d_o | `d[o]` | Driver yang mengklaim; ∅ sebelum assignment; dipertahankan untuk histori |
| r_o | `r[o]` | Restaurant yang melayani food |
| g_o | `g[o]` | Grocery store; ∅ untuk F |
| b_o | `b[o]` | Creation tick order |
| α_o | `ta[o]` | Assignment tick; ∅ sebelum assignment |
| β_o | `td[o]` | Delivery tick; ∅ sebelum delivery |
| γ_o | `tc[o]` | Completion acknowledgement tick; ∅ sebelum completed |
| χ_o | `tx[o]` | Cancellation tick; ∅ sebelum cancelled |
| m_o* | `first[o]` | r_o untuk F; g_o untuk I; derived value |
| 𝓜_o | `OrderMerchants(o)` | {r_o} untuk F; {g_o,r_o} untuk I |
| ℓ_o | `settled[o]` | Boolean revenue completed order sudah dicatat |
| W_o^F, W_o^G | `WF[o]`, `WG[o]` | Total tick pickup-wait per order; awal 0 |

ID order adalah integer monotonik sesuai urutan creation event; menjadi kunci FIFO terakhir jika b_o sama. `o_c` dan `o_d` adalah referensi scalar milik agen, didefinisikan di file agen. ID c_o tetap dapat dibaca dari arsip sesudah Customer EXIT.

### Lifecycle dan pemilik transisi

| Status awal | Status berikutnya | Penulis | Syarat |
|---|---|---|---|
| Belum ada | AVAILABLE | Tahap generation atas permintaan Customer baru | Record order lengkap |
| AVAILABLE | ASSIGNED | Driver / Check Order | Klaim tunggal berhasil |
| AVAILABLE | CANCELLED | Customer | t−b_o ≥ τ dan d_o = ∅ |
| ASSIGNED | DELIVERED | Driver | Food sudah HANDED_OVER; Driver sampai Customer |
| DELIVERED | COMPLETED | Customer | Track Order mengembalikan TRUE |

COMPLETED dan CANCELLED terminal. READY/HANDED_OVER adalah status **merchant–order**, bukan nilai u_o. Driver boleh kembali IDLE setelah DELIVERED, sementara Customer baru mengakui pada fase Customer berikutnya.

## 4. Data lintas agen pada Merchant

| Notasi | Pseudocode | Definisi |
|---|---|---|
| k_m | `type[m]` | R = restaurant atau S = grocery store, tepat salah satu |
| q_mo | `q[m,o]` | PREPARING, READY, HANDED_OVER, CANCELLED |
| p_mo | `p[m,o]` | Required preparation time dalam tick, integer ≥ 0 |
| e_mo | `e[m,o]` | Elapsed preparation time, 0 ≤ e_mo ≤ p_mo |
| a_mo | `a[m,o]` | 1 jika tugas lokal masih aktif; 0 setelah handover/cancellation |
| ρ_mo | `recv[m,o]` | Tick receipt, sama dengan b_o pada model ini |
| δ_mo | `delta[m,o]` | Cache boolean assignment saat Check Drivers; d_o ≠ ∅ |
| η_mo | `th[m,o]` | Handover tick; ∅ sebelum handover |
| — | `preparing_cancelled_units[m]` | KPI kumulatif Merchant: jumlah event PREPARATION_STOPPED; satu komponen food/grocery = satu unit |
| — | `preparing_cancelled_product_value[m]` | KPI kumulatif Merchant: jumlah item_value komponen dengan event PREPARATION_STOPPED, rupiah sebelum pajak/ongkir/komisi; bukan transaksi pembayaran |

Semua status/progress milik pasangan (m,o), bukan satu `current order` milik Merchant. Merchant memiliki record hanya untuk m ∈ 𝓜_o. `has_record(m,o)` berarti pasangan tersebut sudah diinisialisasi; `MerchantOrders(m)` adalah seluruh record lokalnya, termasuk histori. Status agen Merchant s_m ∈ {IDLE, ACTIVE} dibahas di [file Merchant](05_merchant_agent.md).

Preparation ditarik sekali per pasangan dan independen:

$$
p_{mo}=\begin{cases}
\lceil\max(0,\operatorname{Normal}(15,3^2))\rceil,&k_m=R,\\
\lceil\max(0,\operatorname{Normal}(20,10^2))\rceil,&k_m=S.
\end{cases}
$$

Store lebih variatif menurut parameter terbaru (σ = 10 dibanding 3); contoh awal yang menyatakan restaurant lebih variatif tidak dipakai lagi.

## 5. Jarak, gerak, dan pencatatan langkah

Untuk agen/lokasi i dan j:

$$
D(i,j)=\max(|x_i-x_j|,|y_i-y_j|).
$$

`D(i,j)` adalah Chebyshev distance dalam langkah/tick perjalanan murni. Waktu layanan juga mencakup menunggu dan transisi state, sehingga tidak sama dengan D saja.

`MoveOneStep(d, target)` adalah operasi gerak tanpa loop waktu: pilih cell valid dari delapan tetangga dan cell saat ini yang meminimalkan jarak Euclidean ke target. Tulis koordinat x dan y secara terpisah. Tidak wrapping, tidak menghindari agen lain, dan tidak ada kemacetan yang dimodelkan. Jika sudah di tujuan, posisi tidak berubah. Jika ada tie, gunakan urutan koordinat (x lalu y) menaik sebagai konvensi deterministik.

| Notasi | Pseudocode | Definisi |
|---|---|---|
| N_d^move | `moves[d]` | Total langkah aktual driver sepanjang run |
| N_o^move | `movesO[o]` | Total langkah aktual selama driver melayani o, termasuk menuju pickup pertama |
| C_d^travel | `cost[d]` | Operating cost = 200 N_d^move, rupiah |
| E_d | `emission[d]` | Emisi = 30 N_d^move gram CO₂, berdasarkan faktor emisi 60 g CO₂/km dan 0,5 km per perpindahan |
| L_o | `L[o]` | Jarak yang ditagihkan kepada Customer, dalam km; kebijakan input |

Setiap langkah aktual = 0,5 km, termasuk diagonal, menurut simplifikasi model. Diam tidak menghasilkan biaya/emisi perjalanan. Emisi saat idle/menunggu merchant tidak dihitung. `MoveOneStep` memperbarui `moves[d]`, `movesO[o_d]`, `cost[d]`, `emission[d]` tepat sekali jika posisi berubah. Tidak ada pencatatan langkah kedua di prosedur utama.

## 6. Harga, pembayaran, dan revenue

| Notasi | Pseudocode | Definisi |
|---|---|---|
| C_o^F, C_o^G | `CF[o]`, `CG[o]` | Harga food dan grocery; CG = 0 untuk F |
| C_o | `C[o]` | Total item cost = CF + CG |
| C_mo | `CM[m,o]` | CF jika m = r_o, CG jika m = g_o |
| Tax_o | `Tax[o]` | PB1 model = 0,10 C_o |
| F_o^del | `Fee[o]` | Delivery fee Customer |
| P_o | `Pay[o]` | Total pembayaran Customer |
| R_d,o | `RD[o]` | Revenue Driver untuk order o |
| R_m,o | `RM[m,o]` | Revenue merchant m untuk komponen order o |
| R_p,o | `RP[o]` | Revenue platform order o; KPI nilai produk yang dibatalkan tidak memengaruhinya |
| Π_d | `Profit[d]` | Revenue completed order milik Driver dikurangi operating cost seluruh run |

Harga ditarik independen sekali per order:

$$
C_o^F=\lceil\max(0,\operatorname{Normal}(30000,10000^2))\rceil,
\quad
C_o^G=\lceil\max(0,\operatorname{Normal}(50000,20000^2))\rceil\text{ untuk I}.
$$

**Modeling convention:** draw harga negatif di-clipping menjadi nol sebelum `ceil`. Konvensi ini adalah safeguard implementasi, bukan parameter empiris atau keputusan yang berasal dari data; mekanismenya bukan truncated-normal dengan resampling. Bernoulli(p_I) = 1 menghasilkan I, selain itu F; tidak perlu menyimpan boolean integrasi kedua setelah k_o ditetapkan.

Rumus tarif generik Zona I, tanpa pembulatan kilometer tambahan:

$$
F_o^{del}=\max(9000,2250L_o),\quad
Tax_o=0.10C_o,\quad P_o=C_o+F_o^{del}+Tax_o.
$$

Nilai Rp9.000 dan Rp2.250/km merupakan titik tengah rentang Zona I KP 667/2022 dan dipakai sebagai proxy generik jasa sepeda motor berbasis aplikasi, bukan tarif resmi platform delivery. Untuk F, $L_o=0{,}5D(r_o,c_o)$. Untuk I, $L_o=0{,}5[D(g_o,r_o)+D(r_o,c_o)]$. Perjalanan Driver menuju pickup pertama tidak masuk jarak tarif.

$$
R_{d,o}=F_o^{del},
$$

Seluruh ongkir menjadi revenue bruto Driver sebagai asumsi netral karena data payout delivery spesifik platform tidak tersedia. Platform tidak mengambil margin langsung dari ongkir pada baseline; biaya gerak aktual tetap mengurangi profit Driver.

$$
R_{m,o}=(C_{mo}+0.10C_{mo})-(0.1801\times1.11\times C_{mo})(1-0.02),
$$

$$
R_{p,o}=P_o-R_{d,o}-\sum_{m\in\mathcal M_o}R_{m,o}.
$$

Formula Merchant dipertahankan sesuai model pengguna, bukan penafsiran ulang aturan perpajakan. Grocery dan restaurant menerima revenue komponen masing-masing; jangan menambahkan revenue total item dua kali.

$$
\Pi_d=\sum_{o:u_o=COMPLETED,\ d_o=d}R_{d,o}-200N_d^{move}.
$$

Revenue diakui sekali pada COMPLETED; operating cost/emission dicatat saat gerak, termasuk pekerjaan yang belum selesai. Karena itu profit horizon dapat berisi biaya pekerjaan yang revenue-nya belum diakui. Pembatalan saat PREPARING dicatat sebagai KPI unit dan nilai penuh produk pada restaurant/store terkait, dihitung dari event PREPARATION_STOPPED. Pembatalan READY tidak masuk KPI tersebut. Kebijakan ini sudah ditetapkan sebagai pencatatan KPI saja: tidak menetapkan pembayar atau transaksi kompensasi/refund dan tidak mengubah RM/RP/Profit.

## 7. Invariant lintas file

- AVAILABLE ⇒ d_o = ∅. CANCELLED ⇒ d_o = ∅ menurut aturan timeout ini.
- ASSIGNED ⇒ tepat satu Driver memiliki o_d = o dan d_o menunjuk Driver tersebut.
- o_d = ∅ ⇔ s_d = IDLE pada batas akhir setiap aktivasi Driver.
- d_o pada DELIVERED/COMPLETED adalah histori; Driver tersebut boleh melayani order baru.
- a_mo = 1 ⇔ q_mo ∈ {PREPARING, READY} setelah inisialisasi record lokal.
- s_m = ACTIVE ⇔ ada record lokal dengan a_mo = 1 pada akhir aktivasi Merchant.
- Food HANDED_OVER pada I ⇒ grocery sudah HANDED_OVER.
- DELIVERED/COMPLETED ⇒ semua merchant order telah HANDED_OVER.
- COMPLETED/CANCELLED keluar dari LiveOrders; record Orders dan data finansial tidak dihapus.
- Σ_t n_t = 300; jumlah F + I = 300; jumlah merchant–order = jumlah F + 2 × jumlah I.
