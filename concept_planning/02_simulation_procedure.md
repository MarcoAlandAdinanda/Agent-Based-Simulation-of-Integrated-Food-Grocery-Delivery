# Main Simulation Procedure

[Indeks](00_pseudocode_index.md) · [Notasi global](01_global_notation.md)

## 1. Tujuan dan kontrak

Mengorkestrasi satu hari simulasi integrated food–grocery delivery. Prosedur ini adalah satu-satunya pemilik loop waktu. Customer, Merchant, dan Driver masing-masing menerima satu aktivasi pada setiap tick, dengan penulisan state langsung terlihat oleh fase berikutnya.

**Input wajib:** p_I, profil hourly demand 𝓗 dari CSV, kebijakan pemilihan restaurant/store, serta parameter default pada notasi global. Untuk KPI moneter lengkap, tambahkan kebijakan `TariffDistance`. Pencatatan pembatalan sudah ditetapkan: setiap restaurant/store mencatat unit serta nilai produk yang dibatalkan saat PREPARING sebagai KPI agen, tanpa mekanisme pembayaran.

**Output:** record seluruh order, histori agen, KPI per tick dan agregat satu hari, event pembatalan serta KPI unit/nilai produk PREPARING per merchant, serta konfigurasi/seed/input skenario yang dipakai. Jika `TariffDistance` belum tersedia, field yang bergantung pada kebijakan tarif tersebut diberi `UNRESOLVED`. KPI pembatalan PREPARING bernilai nol jika tidak ada event yang memenuhi syarat.

## 2. Kontrak operasi persiapan

Operasi di bagian ini adalah detail persiapan Algoritma 1, bukan pseudocode agent/method tambahan.

### Demand dari CSV

Terima satu bobot v_h ≥ 0 untuk setiap jam h = 0,…,23, dengan Σ_h v_h > 0. Jika CSV memiliki beberapa baris per jam, agregasikan dengan aturan yang dinyatakan pada konfigurasi input. Tolak jam hilang, duplikat yang belum diagregasi, bobot negatif, atau total nol. Nama kolom belum diberikan dalam sumber sehingga harus dipetakan saat input tersedia.

Hitung π_h = v_h/Σ_h v_h. Untuk memperoleh integer demand dengan total tepat D_F:

1. Hitung A_h = D_F π_h, lalu D_h = floor(A_h).
2. Hitung sisa B = D_F − Σ_h D_h.
3. Tambahkan satu pada D_h untuk B jam dengan fractional remainder A_h − floor(A_h) terbesar; tie memakai h terkecil.
4. Untuk setiap jam, hitung Q_h = floor(D_h/60) dan R_h = D_h mod 60.
5. Isi semua 60 menit dengan Q_h customer. Jika R_h > 0, tambahkan satu pada minute slot floor(60j/R_h) untuk j = 0,…,R_h−1.

A_h adalah kuota real, B jumlah sisa harian, Q_h baseline per menit, dan R_h sisa dalam jam. Semua adalah scalar per indeks. Skema largest remainder dan slot merata ini adalah konvensi konsolidasi; sumber hanya menentukan pembagian per jam lalu divmod dan distribusi sisa. Skema ini memastikan Σ_t n_t = 300, tanpa membatasi n_t menjadi satu.

### Skenario stokastik yang dapat direproduksi

`BuildScenario` menetapkan seluruh input eksogen sebelum aktivasi: posisi awal Driver/Merchant, jadwal birth Customer, posisi Customer, hasil Bernoulli integrasi, pilihan merchant, harga, dan preparation time tiap komponen order. `Scenario` adalah tabel input berindeks ID, bukan satu atribut scalar agen. Field tabel menggunakan nama yang sama seperti record terkait.

Gunakan generator acak ber-seed z = 42 dengan stream/key terpisah untuk posisi, integrasi, merchant selection, harga food, harga grocery, preparation food, dan preparation grocery. Simpan hasil skenario. Perbandingan kebijakan menggunakan tabel skenario yang sama; jangan menggambar ulang harga/preparation berdasarkan urutan agen yang kebetulan aktif. Seed saja tidak menjamin kesamaan jika implementasi generator atau urutan draw berubah.

Posisi x dan y diambil uniform diskret 0–49 secara terpisah. Merchant selection menerima Customer/order dan populasi merchant, menghasilkan r_o dengan type R serta g_o dengan type S hanya untuk I. Tidak ada default random/nearest selection Customer yang diklaim telah disepakati. Harga dan preparation mengikuti [notasi global](01_global_notation.md).

### Receipt dan state awal

Generation membuat satu order AVAILABLE per Customer. Kedua komponen integrated dikirim pada tick yang sama ke merchant terkait; grocery tidak menunggu food dan food tidak menunggu assignment. Merchant membuat record lokal pada fase Merchant pertama di tick tersebut, hanya jika pasangan (m,o) belum ada. Dengan demikian preparation dapat berjalan sebelum Driver assigned.

## 3. Algoritma 1 — Main Simulation Procedure

```text
ALGORITHM 1: Main Simulation Procedure
INPUT: pI, H, MerchantSelection, optional TariffDistance;
       defaults T=1440, z=42, X=50, Y=50, DF=300,
                ND=5, NR=35, NS=15, NM=50, tau=60
OUTPUT: order archive, agent records, per-tick and daily KPIs,
        cancellation events and merchant PREPARING cancellation KPIs, scenario and configuration

REQUIRE 0 <= pI <= 1
REQUIRE NR + NS = NM and a valid 24-hour demand profile H
REQUIRE MerchantSelection returns merchants of the required types

construct minute demand n[t] using the allocation contract
Scenario ← BuildScenario(z, n, pI, MerchantSelection, model parameters)
initialize Grid as X by Y MultiGrid, torus = FALSE

initialize Drivers from Scenario in ascending driver ID
    sD[d] ← IDLE; od[d] ← NONE
    wF[d] ← 0; wG[d] ← 0
    moves[d] ← 0

initialize Merchants from Scenario in ascending merchant ID
    type[m] ← R for NR restaurants, S for NS stores
    sM[m] ← IDLE
    MerchantOrders(m) ← empty
    keep x[m] and y[m] fixed for the entire run

Orders ← empty; LiveOrders ← empty; ActiveCustomers ← empty
initialize event and KPI records

FOR t ← 0 TO T - 1 DO

    // 1. GENERATE NEW CUSTOMERS / ORDERS
    FOR EACH creation event at tick t, in ascending order ID DO
        read customer c and order o from Scenario
        add c to ActiveCustomers and place x[c], y[c] on Grid
        sC[c] ← WAITING; oc[c] ← o; w[c] ← 0

        add record o to Orders and LiveOrders
        c[o] ← c; b[o] ← t
        k[o], r[o], g[o], CF[o], CG[o] ← their Scenario fields
        // Each field above is assigned separately, not as one composite attribute.
        // For F: g[o] = NONE and CG[o] = 0.
        u[o] ← AVAILABLE; d[o] ← NONE
        ta[o] ← NONE; td[o] ← NONE
        tc[o] ← NONE; tx[o] ← NONE
        WF[o] ← 0; WG[o] ← 0; movesO[o] ← 0
        settled[o] ← FALSE
        make o visible to each m in OrderMerchants(o)
    END FOR

    // 2. CUSTOMER UPDATE
    FOR EACH c IN ActiveCustomers, in ascending customer ID DO
        CustomerAgentProcedure(c, t)
    END FOR

    // 3. MERCHANT UPDATE
    FOR EACH m IN Merchants, in ascending merchant ID DO
        MerchantAgentProcedure(m, t, Scenario)
    END FOR

    // 4. DRIVER UPDATE
    FOR EACH d IN Drivers, in ascending driver ID DO
        DriverAgentProcedure(d, t)
    END FOR

    // 5. RESOLVE COMPLETED / CANCELLED ORDERS
    FOR EACH o IN a snapshot of LiveOrders DO
        IF u[o] = COMPLETED OR u[o] = CANCELLED THEN
            REQUIRE a[m,o] = 0 for every m in OrderMerchants(o)
            remove o from LiveOrders, retaining its record in Orders
        END IF
    END FOR
    FOR EACH c IN a snapshot of ActiveCustomers DO
        IF sC[c] = EXIT THEN
            remove c from ActiveCustomers and Grid
            retain its ID and order-related history
        END IF
    END FOR
    // Drivers and Merchants remain in Grid and in the simulation.

    // 6. CALCULATE AND RECORD KPI
    FOR EACH o IN Orders with u[o] = COMPLETED AND settled[o] = FALSE DO
        C[o] ← CF[o] + CG[o]
        Tax[o] ← 0.10 * C[o]

        IF TariffDistance is specified THEN
            L[o] ← TariffDistance(o)
            REQUIRE L[o] >= 0 and L[o] is in km
            Fee[o] ← max(9000, 2250 * L[o])
            Pay[o] ← C[o] + Fee[o] + Tax[o]
            RD[o] ← Fee[o]
        ELSE
            L[o], Fee[o], Pay[o], RD[o] ← UNRESOLVED individually
        END IF

        FOR EACH m IN OrderMerchants(o) DO
            CM[m,o] ← CF[o] if m = r[o], otherwise CG[o]
            RM[m,o] ← (CM[m,o] + 0.10 * CM[m,o])
                        - (0.1801 * 1.11 * CM[m,o]) * (1 - 0.02)
        END FOR

        IF TariffDistance is specified THEN
            RP[o] ← Pay[o] - RD[o] - sum of RM[m,o] over OrderMerchants(o)
        ELSE
            RP[o] ← UNRESOLVED
        END IF

        record the completed-order KPI row once
        settled[o] ← TRUE
    END FOR

    record state counts, all movement totals, and cancellation events
    record each merchant's preparing_cancelled_units and preparing_cancelled_product_value
        derived from its PREPARATION_STOPPED events
    record separate restaurant/store sums of both cancellation KPIs
    // Compute movement cost and each pollutant's emissions from recorded movement counts.

    // 7. ADVANCE: the FOR loop advances t exactly once; no extra t ← t + 1.
END FOR

archive all Orders, including remaining LiveOrders, at horizon T
aggregate daily KPIs and distinguish DELIVERED from COMPLETED
return outputs and configuration, with unresolved fields explicitly labelled
```

`sD`, `sC`, dan `sM` adalah transliterasi s_d, s_c, dan s_m pada masing-masing file agen. Penugasan beberapa field pada satu baris hanya singkatan editorial untuk assignment scalar terpisah.

## 4. Semantik waktu yang harus dipertahankan

- Birth pada b_o: Customer melihat umur 0; Merchant menerima pada b_o; Driver dapat mengklaim pada b_o jika IDLE.
- Merchant memperoleh e_mo = 1 paling awal pada b_o + 1. Dengan p_mo = 0, q_mo langsung READY pada b_o.
- Merchant menyelesaikan preparation dan menjalankan handover pada aktivasi yang sama jika Driver sudah berada pada **state pickup yang tepat** saat fase Merchant dimulai.
- Driver yang baru tiba pada fase Driver tick t mengubah state ke PICKUP. Merchant baru melihat kedatangan/state itu pada tick t+1. Tidak ada fase handover tambahan setelah Driver.
- Driver dalam PICKUP yang membaca HANDED_OVER mengubah state travel berikutnya; baru bergerak pada aktivasi berikutnya. Ini mempertahankan satu cabang state per tick.
- DELIVERED pada fase Driver t biasanya diakui COMPLETED pada fase Customer t+1. Resolve tidak mengambil alih tanggung jawab Customer.

## 5. Definisi KPI dan horizon

| KPI | Definisi |
|---|---|
| Generated | Jumlah record Orders; 300 pada akhir satu hari |
| Food-only / integrated | Jumlah k_o = F / I; penjumlahan sama dengan generated |
| Status counts | Hitung setiap u_o terpisah; total semua lima status = generated |
| Delivered cumulative | Jumlah u_o ∈ {DELIVERED, COMPLETED} |
| Completed / cancelled | Jumlah status terminal masing-masing |
| Assignment wait | α_o − b_o untuk order assigned; tidak mengganti waktu observasi Customer |
| Delivery service time | β_o − b_o untuk order delivered/completed |
| Completion acknowledgement time | γ_o − b_o; terpisah dari delivery service time |
| Cancellation wait | χ_o − b_o; sama dengan 60 untuk timeout normal |
| Pickup waiting | W_o^F, W_o^G; hanya aktivasi PICKUP yang belum HANDED_OVER |
| Travel distance | 0,5 N_d^move per Driver; 0,5 N_o^move per order |
| Operating cost / emission | Biaya Rp200 per perpindahan aktual. Emisi per polutan adalah 0,5 N_d^move dikali faktor g/km masing-masing, termasuk perpindahan pada pekerjaan yang belum selesai. |
| Revenue | Jumlah record COMPLETED yang settled; RM dijumlahkan per merchant–order |
| Profit Driver | Revenue completed order milik Driver − seluruh operating cost; UNRESOLVED jika revenue belum dapat dihitung |
| Preparing cancelled units | Jumlah komponen dengan event PREPARATION_STOPPED per merchant; satu komponen = satu unit; READY tidak dihitung |
| Preparing cancelled product value | Jumlah nilai penuh item_value komponen yang dibatalkan saat PREPARING, rupiah sebelum pajak/ongkir/komisi; hanya KPI agen |

Pada snapshot akhir, pickup waiting order yang masih berlangsung dilaporkan sebagai nilai tersimpan ditambah counter aktif `wF[d]` atau `wG[d]`; jangan memasukkan counter aktif lagi setelah sudah ditransfer ke record order. Rata-rata hanya memakai observasi yang relevan dengan denominator yang disebutkan; jika tidak ada observasi, laporkan N/A.

Horizon berakhir setelah fase KPI tick 1439. Tidak ada drain tambahan, auto-completion, atau auto-cancellation. Record DELIVERED pada akhir horizon tidak dihitung sebagai COMPLETED/revenue settled. Penghitungan ulang moneter setelah konfigurasi tarif tersedia harus merupakan kalkulasi laporan terpisah atau run ulang, bukan settlement kedua dalam run yang sama.
