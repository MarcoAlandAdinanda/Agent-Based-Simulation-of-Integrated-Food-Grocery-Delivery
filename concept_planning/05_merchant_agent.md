# Merchant Agent

[Indeks](00_pseudocode_index.md) · [Notasi global](01_global_notation.md) · [Driver](03_driver_agent.md)

## 1. Tujuan, state, dan data

Merchant adalah agen permanen pada cell tetap, bertipe restaurant R atau grocery store S. Merchant selalu menerima order yang diarahkan kepadanya, dapat mempersiapkan banyak order secara paralel, menyerahkan komponen kepada Driver yang tepat, dan menutup komponen order yang dibatalkan Customer.

| Notasi | Pseudocode | Definisi |
|---|---|---|
| s_m | `sM[m]` | IDLE atau ACTIVE |
| 𝒪_m | `MerchantOrders(m)` | Himpunan order dengan record lokal pada Merchant m |
| ε_mo | `eligible` | Boolean sementara: Driver berada pada tahap pickup yang tepat untuk (m,o) |

Notasi q_mo, p_mo, e_mo, a_mo, ρ_mo, δ_mo, η_mo, serta type[m] didefinisikan sekali di [notasi global](01_global_notation.md). `eligible` dihitung ulang untuk satu pasangan saat pemeriksaan; tidak menjadi state tersimpan.

$$
s_m=\begin{cases}
ACTIVE,&\exists o\in\mathcal O_m:a_{mo}=1,\\
IDLE,&\text{selainnya}.
\end{cases}
$$

READY atau PREPARING bukan state agen Merchant. Contohnya, pada tick yang sama q_m,o1 = READY dan q_m,o2 = PREPARING, sementara s_m = ACTIVE. Handover/cancellation satu order tidak menghapus Merchant dan tidak menghapus order lain.

### Lifecycle lokal

| Dari | Ke | Penulis/pemicu |
|---|---|---|
| Belum ada record | PREPARING | Receipt dengan p_mo > 0 |
| Belum ada record | READY | Receipt dengan p_mo = 0 |
| PREPARING | READY | Process Orders: e_mo mencapai p_mo |
| READY | HANDED_OVER | Handle Handover: semua guard terpenuhi |
| PREPARING atau READY | CANCELLED | Handle Timeout membaca u_o = CANCELLED |

HANDED_OVER/CANCELLED lokal terminal; a_mo berubah dari 1 menjadi 0. Record tetap tersimpan untuk dibaca Driver dan untuk histori. Tidak ada batas antrean/staf/kapasitas yang ditentukan; semua record PREPARING maju satu unit per tick setelah receipt.

## 2. Algoritma 6 — Merchant Agent Procedure

**Input:** Merchant m, tick t, input preparation yang sudah dibekukan dalam Scenario, dan order terkait. **Output:** perubahan record lokal dan state Merchant. Posisi tetap; inisialisasi agen dilakukan sekali oleh Main Simulation Procedure.

```text
ALGORITHM 6: Merchant Agent Procedure
PROCEDURE MerchantAgentProcedure(m, t, Scenario)

    // CheckOrders() method logic is inlined here; run on every activation including ACTIVE.
    FOR EACH o IN LiveOrders with m in OrderMerchants(o),
             in ascending order ID DO
        IF NOT has_record(m, o) THEN
            create local record (m, o)
            recv[m,o] ← b[o]
            REQUIRE recv[m,o] = t
            p[m,o] ← preparation draw for (m,o) stored in Scenario
            e[m,o] ← 0
            a[m,o] ← 1
            delta[m,o] ← FALSE
            th[m,o] ← NONE
            IF p[m,o] = 0 THEN
                q[m,o] ← READY
            ELSE
                q[m,o] ← PREPARING
            END IF
        END IF
    END FOR

    IF any o in MerchantOrders(m) has a[m,o] = 1 THEN
        sM[m] ← ACTIVE
        ProcessOrders(m, t)
        CheckDrivers(m)
        HandleHandover(m, t)
        HandleTimeout(m, t)
    END IF

    IF any o in MerchantOrders(m) has a[m,o] = 1 THEN
        sM[m] ← ACTIVE
    ELSE
        sM[m] ← IDLE
    END IF

END PROCEDURE
```

Receipt tidak menggambar preparation baru setiap tick, dan tidak me-reset progress order lama. `REQUIRE recv = t` menyatakan kontrak bahwa generation langsung terlihat oleh fase Merchant pada tick birth, bukan mekanisme untuk mengubah birth tick jika delivery pesan terlambat. Kedua merchant integrated menerima pada tick birth yang sama. Mereka tidak saling menunggu untuk mulai preparation.

`Check Orders` tetap merepresentasikan method `CheckOrders()` pada class Merchant sesuai konvensi flowchart (jajar genjang = action/method). Karena logikanya sederhana, isi method di-inline pada Algoritma 6 dan tidak diberi nomor algoritma tersendiri. Dengan demikian total pseudocode formal tetap sepuluh pada seluruh paket.

## 3. Algoritma 7 — Process Orders

**Input:** record lokal Merchant m, tick t. **Output:** progress preparation dan perubahan READY. Order CANCELLED tidak mendapat tambahan progress meskipun cleanup timeout dipanggil setelah method ini.

```text
ALGORITHM 7: Process Orders
PROCEDURE ProcessOrders(m, t)
    FOR EACH o IN MerchantOrders(m), in ascending order ID DO
        IF a[m,o] = 1 AND u[o] != CANCELLED THEN
            IF q[m,o] = PREPARING AND t > recv[m,o] THEN
                e[m,o] ← min(p[m,o], e[m,o] + 1)
                IF e[m,o] >= p[m,o] THEN
                    q[m,o] ← READY
                END IF
            END IF
        END IF
    END FOR
END PROCEDURE
```

Dipanggil tepat sekali per tick. Untuk order yang tidak dibatalkan, READY paling awal pada ρ_mo + p_mo; p = 0 sudah ditangani saat receipt. Setelah READY, progress berhenti. Completion preparation tidak mengubah u_o menjadi status baru.

## 4. Algoritma 8 — Check Drivers

**Input:** assignment d_o yang ditulis Driver. **Output:** δ_mo untuk record aktif. Method hanya membaca assignment, tidak mencari atau memilih Driver.

```text
ALGORITHM 8: Check Drivers
PROCEDURE CheckDrivers(m)
    FOR EACH o IN MerchantOrders(m), in ascending order ID DO
        IF a[m,o] = 1 THEN
            IF u[o] != CANCELLED AND d[o] != NONE THEN
                delta[m,o] ← TRUE
            ELSE
                delta[m,o] ← FALSE
            END IF
        END IF
    END FOR
END PROCEDURE
```

Assignment baru pada fase Driver tick t diamati Merchant pada t+1. δ_mo bukan indikator arrival; arrival dan kesesuaian tahap diperiksa pada Handle Handover. Nilai cache record inactive tidak dipakai lagi.

## 5. Algoritma 9 — Handle Handover

**Input:** kesiapan lokal, assignment, posisi/state Driver, dan urutan pickup order. **Output:** q_mo = HANDED_OVER, a_mo = 0, dan timestamp η_mo; u_o tetap ASSIGNED.

Guard lengkap:

- Record aktif dan READY; order ASSIGNED; δ_mo = TRUE.
- Driver yang dirujuk d_o masih memegang order tersebut: o_d = o.
- Driver berada pada cell Merchant: x_d = x_m dan y_d = y_m.
- Grocery hanya menerima GROCERY_PICKUP untuk komponen grocery integrated.
- Restaurant hanya menerima FOOD_PICKUP; untuk I, grocery harus sudah HANDED_OVER.

```text
ALGORITHM 9: Handle Handover
PROCEDURE HandleHandover(m, t)
    FOR EACH o IN MerchantOrders(m), in ascending order ID DO
        IF a[m,o] = 1 AND q[m,o] = READY
           AND u[o] = ASSIGNED AND delta[m,o] = TRUE THEN

            d ← d[o]
            REQUIRE d != NONE
            eligible ← FALSE

            IF m = g[o] AND k[o] = I THEN
                eligible ← (sD[d] = GROCERY_PICKUP)
            ELSE IF m = r[o] THEN
                IF k[o] = F THEN
                    eligible ← (sD[d] = FOOD_PICKUP)
                ELSE
                    eligible ← (sD[d] = FOOD_PICKUP
                                AND q[g[o],o] = HANDED_OVER)
                END IF
            END IF

            IF od[d] = o AND eligible = TRUE
               AND x[d] = x[m] AND y[d] = y[m] THEN
                q[m,o] ← HANDED_OVER
                a[m,o] ← 0
                th[m,o] ← t
                record component handover event for (m, o, d, t)
            END IF
        END IF
    END FOR
END PROCEDURE
```

Pemeriksaan tambahan tahap pickup menutup celah pseudocode sumber yang hanya mengecek posisi sama. Pada MultiGrid, restaurant dan grocery dapat berbagi cell atau Driver dapat melewati restaurant menuju grocery. Kedekatan/kolokasi saja tidak boleh mengalahkan urutan grocery → restaurant.

Merchant tidak mengubah state Driver; Driver membaca HANDED_OVER pada fasenya sendiri. Pada integrated order, handover grocery hanya menutup record grocery; record restaurant tetap independen. State order global tidak berubah menjadi DELIVERED sebelum Driver sampai Customer.

## 6. Algoritma 10 — Handle Timeout

**Input:** u_o = CANCELLED yang ditulis Customer. **Output:** penghentian proses lokal, event pembatalan sesuai status komponen, KPI unit/nilai produk untuk pembatalan PREPARING, dan deaktivasi record lokal. Merchant tidak menetapkan deadline atau membatalkan order sendiri.

```text
ALGORITHM 10: Handle Timeout
PROCEDURE HandleTimeout(m, t)
    FOR EACH o IN MerchantOrders(m), in ascending order ID DO
        IF a[m,o] = 1 AND u[o] = CANCELLED THEN
            IF q[m,o] = PREPARING THEN
                record PREPARATION_STOPPED event for (m, o, t), retaining item_value

            ELSE IF q[m,o] = READY THEN
                IF type[m] = R THEN
                    record prepared-food-disposed event for (m, o, t)
                ELSE IF type[m] = S THEN
                    record grocery-cancellation-return event for (m, o, t)
                    // Grocery is not assumed to be physically discarded.
                END IF
            END IF

            q[m,o] ← CANCELLED
            a[m,o] ← 0
            delta[m,o] ← FALSE
        END IF
    END FOR
END PROCEDURE
```

KPI kumulatif setiap Merchant dibaca dari event yang tersimpan, bukan ditambah ulang setiap kali laporan dibuat:

```text
cancelled_preparing ← local components with event PREPARATION_STOPPED
preparing_cancelled_units[m] ← COUNT(cancelled_preparing)
preparing_cancelled_product_value[m] ← SUM(item_value of cancelled_preparing), default 0
```

Satu komponen food/grocery adalah satu unit; nilai produk adalah nilai penuh sebelum pajak, ongkir, dan komisi. Nilai Rp0 tetap dihitung satu unit. Identitas merchant, event, dan item_value disimpan untuk penelusuran. Tidak ada transaksi kompensasi/refund, pembayar, atau pengaruh terhadap revenue/profit.

Cancellation integrated menutup dua record lokal, satu pada restaurant dan satu pada store. Hanya komponen yang masih **PREPARING** masuk KPI merchant terkait. Restaurant READY menghasilkan event food disposal; store READY menghasilkan event grocery cancellation/return-to-inventory. Guard a_mo dan status lokal terminal memastikan event tidak diulang. Order yang sudah HANDED_OVER tidak dapat timeout dalam model ini karena sudah assigned; apabila kombinasi tersebut muncul, itu pelanggaran invariant, bukan jalur normal untuk refund/return.

Customer membatalkan sebelum fase Merchant. Jika pada tick persiapan selesai komponen masih PREPARING ketika cancellation dibaca, event PREPARATION_STOPPED dicatat dan masuk KPI.

Process Orders dan Handle Handover sudah mengecualikan cancellation sebelum Handle Timeout berjalan. Karena itu urutan empat method yang disepakati dapat dipertahankan tanpa memberi preparation tambahan atau menyerahkan order yang sudah dibatalkan.

## 7. Pemeriksaan komunikasi dan keberadaan agen

| Data/event | Penulis | Pembaca/reaksi |
|---|---|---|
| Order baru dan merchant IDs | Generation untuk Customer | Receipt Merchant dan Check Order Driver |
| d_o, ASSIGNED | Driver | Check Drivers Merchant dan Customer |
| q_mo = READY | Process Orders | Handle Handover |
| q_mo = HANDED_OVER | Handle Handover | Driver pickup; restaurant integrated memeriksa grocery |
| u_o = CANCELLED | Customer | Semua merchant terkait menjalankan Handle Timeout |
| a_mo = 0 | Handover/Timeout | Merchant menghitung ulang ACTIVE/IDLE; Resolve mengecek cleanup |

IDLE hanya berarti tidak ada tugas lokal aktif. Merchant tetap berada di grid pada x_m(0), y_m(0), dan dapat menerima order berikutnya sampai horizon simulasi berakhir.
