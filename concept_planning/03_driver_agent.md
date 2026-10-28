# Driver Agent

[Indeks](00_pseudocode_index.md) · [Notasi global](01_global_notation.md) · [Merchant](05_merchant_agent.md)

## 1. Tujuan dan notasi lokal

Driver mengklaim satu available order, bergerak mengikuti tipe order, menunggu handover, dan mengantar ke Customer. Driver permanen; setelah delivery ia IDLE di posisi terakhir. Tidak ada penugasan oleh Dispatcher atau Merchant.

| Notasi | Pseudocode | Definisi |
|---|---|---|
| s_d | `sD[d]` | State Driver |
| o_d | `od[d]` | ID order yang sedang dilayani; ∅ saat IDLE |
| w_d^F | `wF[d]` | Counter pickup-wait food untuk order aktif, tick |
| w_d^G | `wG[d]` | Counter pickup-wait grocery untuk order aktif, tick |
| D_d,o | `dist[o]` | Jarak Chebyshev Driver d ke first pickup order o |
| o* | `chosen` | ID order terpilih oleh Check Order |

Koordinat x_d,y_d, assignment d_o, tipe k_o, status lokal q_mo, dan pencatatan gerak mengikuti notasi global. `o`, `m`, dan `AvailableOrders` dalam algoritma adalah alias ID/himpunan sementara, bukan salinan record order.

## 2. State dan transisi

| State | Makna | Transisi yang mungkin |
|---|---|---|
| IDLE | Tidak melayani order | GROCERY_TRAVEL untuk I; FOOD_TRAVEL untuk F; tetap IDLE jika tidak ada order |
| GROCERY_TRAVEL | Menuju g_o | GROCERY_PICKUP ketika posisi sama |
| GROCERY_PICKUP | Menunggu q_g_o,o = HANDED_OVER | FOOD_TRAVEL |
| FOOD_TRAVEL | Menuju r_o | FOOD_PICKUP ketika posisi sama |
| FOOD_PICKUP | Menunggu q_r_o,o = HANDED_OVER | DELIVER |
| DELIVER | Menuju c_o | IDLE sesudah menulis DELIVERED |

Satu aktivasi mengeksekusi tepat satu cabang berdasarkan state awal aktivasi Driver. Assignment tidak langsung diikuti gerak. Pickup tidak langsung diikuti gerak. Ini tetap berlaku ketika tujuan berada di cell yang sama.

## 3. Algoritma 2 — Driver Agent Procedure

**Input:** Driver d dan tick t; record global terbaru. **Output:** perubahan state/posisi Driver, delivery status order, dan pencatatan langkah. Inisialisasi dilakukan sekali oleh Main Simulation Procedure.

```text
ALGORITHM 2: Driver Agent Procedure
PROCEDURE DriverAgentProcedure(d, t)

    IF sD[d] = IDLE THEN
        REQUIRE od[d] = NONE
        IF CheckOrder(d, t) = TRUE THEN
            o ← od[d]
            wF[d] ← 0; wG[d] ← 0
            IF k[o] = I THEN
                sD[d] ← GROCERY_TRAVEL
            ELSE
                sD[d] ← FOOD_TRAVEL
            END IF
        END IF

    ELSE IF sD[d] = GROCERY_TRAVEL THEN
        o ← od[d]
        REQUIRE k[o] = I AND d[o] = d AND u[o] = ASSIGNED
        MoveOneStep(d, g[o])
        IF x[d] = x[g[o]] AND y[d] = y[g[o]] THEN
            sD[d] ← GROCERY_PICKUP
        END IF

    ELSE IF sD[d] = GROCERY_PICKUP THEN
        o ← od[d]
        IF q[g[o],o] = HANDED_OVER THEN
            WG[o] ← wG[d]
            wG[d] ← 0
            sD[d] ← FOOD_TRAVEL
        ELSE
            wG[d] ← wG[d] + 1
        END IF

    ELSE IF sD[d] = FOOD_TRAVEL THEN
        o ← od[d]
        REQUIRE d[o] = d AND u[o] = ASSIGNED
        IF k[o] = I THEN
            REQUIRE q[g[o],o] = HANDED_OVER
        END IF
        MoveOneStep(d, r[o])
        IF x[d] = x[r[o]] AND y[d] = y[r[o]] THEN
            sD[d] ← FOOD_PICKUP
        END IF

    ELSE IF sD[d] = FOOD_PICKUP THEN
        o ← od[d]
        IF q[r[o],o] = HANDED_OVER THEN
            WF[o] ← wF[d]
            wF[d] ← 0
            sD[d] ← DELIVER
        ELSE
            wF[d] ← wF[d] + 1
        END IF

    ELSE IF sD[d] = DELIVER THEN
        o ← od[d]
        REQUIRE q[m,o] = HANDED_OVER for every m in OrderMerchants(o)
        MoveOneStep(d, c[o])
        IF x[d] = x[c[o]] AND y[d] = y[c[o]] THEN
            u[o] ← DELIVERED
            td[o] ← t
            od[d] ← NONE
            sD[d] ← IDLE
            // Keep d[o] as the historical delivering Driver ID.
        END IF
    END IF

END PROCEDURE
```

`MoveOneStep` mengikuti kontrak [notasi global](01_global_notation.md). Semua cabang non-IDLE mensyaratkan o_d valid, d_o = d, dan u_o = ASSIGNED; invariant global menjaminnya. Tidak diperlukan jalur recovery cancellation setelah assignment karena model hanya mengizinkan timeout sebelum assignment.

`WG[o] ← wG[d]` dan `WF[o] ← wF[d]` aman karena setiap komponen dikunjungi sekali. Untuk food-only WG[o] tetap nol. Counter waiting adalah jumlah aktivasi PICKUP yang belum menerima handover, bukan seluruh waktu sejak tiba hingga berangkat; overhead transisi state tetap tercakup dalam service time.

## 4. Check Order: aturan keputusan

**Input:** Driver IDLE d, tick t, dan semua order global yang saat itu AVAILABLE dan belum assigned. **Output:** TRUE jika klaim berhasil; FALSE jika pool kosong. Method ini sekaligus menulis o_d, d_o, α_o, dan u_o.

First pickup merchant:

$$
m_o^*=\begin{cases}r_o,&k_o=F,\\g_o,&k_o=I.\end{cases}
$$

Jarak dan prioritas:

$$
D_{d,o}=\max(|x_d-x_{m_o^*}|,|y_d-y_{m_o^*}|),
$$

$$
o^*=\operatorname{argmin}_{o\in\mathcal O_A}(D_{d,o},b_o,o)
\quad\text{secara leksikografis}.
$$

Prioritas pertama adalah jarak, kedua birth tick FIFO, ketiga ID order sesuai urutan penciptaan. Komponen terakhir hanya melengkapi tie ketika beberapa order lahir dalam menit yang sama. Prepared/READY bukan syarat matching; Driver boleh mengambil order yang masih dipersiapkan. Merchant selection oleh Customer telah terjadi sebelum matching.

## 5. Algoritma 3 — Check Order

```text
ALGORITHM 3: Check Order
FUNCTION CheckOrder(d, t) RETURNS BOOLEAN
    REQUIRE sD[d] = IDLE AND od[d] = NONE

    AvailableOrders ← {o in LiveOrders:
                       u[o] = AVAILABLE AND d[o] = NONE}
    IF AvailableOrders is empty THEN
        RETURN FALSE
    END IF

    FOR EACH o IN AvailableOrders DO
        IF k[o] = F THEN
            m ← r[o]
        ELSE
            m ← g[o]
        END IF
        dist[o] ← max(abs(x[d] - x[m]), abs(y[d] - y[m]))
    END FOR

    chosen ← order minimizing (dist[o], b[o], o) lexicographically

    // One indivisible claim within the sequential Driver phase.
    REQUIRE u[chosen] = AVAILABLE AND d[chosen] = NONE
    od[d] ← chosen
    d[chosen] ← d
    ta[chosen] ← t
    u[chosen] ← ASSIGNED
    RETURN TRUE
END FUNCTION
```

Driver diaktifkan menurut ID menaik sebagai konvensi reproduksibilitas. Method menghitung ulang pool untuk setiap Driver, sehingga tidak ada dua Driver yang memakai snapshot AVAILABLE lama. Jika kelak implementasi diparalelkan, operasi klaim perlu tetap atomik; model terdokumentasi ini adalah sequential.

## 6. Hubungan lintas agen dan cek batas

Driver menulis assignment untuk dibaca Customer/Merchant; Merchant menulis q_mo = HANDED_OVER untuk dibaca Driver; Driver menulis DELIVERED untuk dibaca Customer. Driver tidak menulis READY, HANDED_OVER, COMPLETED, atau CANCELLED.

Pada integrated order, rute grocery → restaurant berlaku meskipun restaurant lebih dekat atau sudah READY. Jika dua merchant atau Customer berbagi cell, `MoveOneStep` dapat menghasilkan nol langkah aktual; state tetap maju melalui cabang yang dijadwalkan. Tidak ada biaya/emisi perjalanan untuk perubahan state tanpa gerak. Emisi saat idle/menunggu merchant tidak dihitung.
