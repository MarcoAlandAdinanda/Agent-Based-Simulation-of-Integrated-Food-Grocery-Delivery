# Customer Agent

[Indeks](00_pseudocode_index.md) · [Notasi global](01_global_notation.md) · [Prosedur simulasi](02_simulation_procedure.md)

## 1. Tujuan dan notasi lokal

Satu Customer memiliki satu order F atau I. Customer menunggu assignment, membatalkan order yang belum assigned saat deadline, membaca delivery status, lalu mengakui completion dan EXIT. Customer bersifat sementara; record order tetap disimpan setelah agen keluar.

| Notasi | Pseudocode | Definisi |
|---|---|---|
| s_c | `sC[c]` | WAITING, IN_SERVICE, atau EXIT |
| o_c | `oc[c]` | ID order milik Customer |
| w_c | `w[c]` | Waktu tunggu assignment, tick; t−b_o saat unassigned, dibekukan menjadi α_o−b_o saat assignment diamati |

Koordinat x_c dan y_c tetap selama pelayanan. Assignment dibaca dari d_o, bukan disalin ke atribut Driver ID Customer. Batas τ = 60, birth b_o, timestamp α_o/β_o/γ_o/χ_o, dan status u_o mengikuti notasi global.

## 2. State dan timeout

| State | Makna | Keluar ketika |
|---|---|---|
| WAITING | Menunggu informasi assignment | Assigned → IN_SERVICE; unassigned dan umur ≥ 60 → cancellation dan EXIT |
| IN_SERVICE | Order sudah memiliki Driver | Track Order = TRUE → COMPLETED dan EXIT |
| EXIT | Customer selesai/timeout | Dikeluarkan dari Grid pada fase Resolve |

Syarat cancellation:

$$
t-b_{o_c}\geq\tau\quad\land\quad d_{o_c}=\varnothing
\quad\land\quad u_{o_c}=AVAILABLE.
$$

Customer diproses sebelum Driver. Karena itu pada tick deadline, Customer membatalkan terlebih dahulu, dan order tersebut tidak tersedia untuk matching pada tick yang sama. Jika sudah assigned sebelumnya, timeout tidak berlaku walaupun umur order telah melewati 60 menit. Tidak ada cancellation akibat preparation lambat atau delivery lambat.

Counter w_c bukan total service time setelah assignment. Definisi ini memperjelas notasi lama yang disebut total waiting sejak order dibuat tetapi hanya diperbarui ketika WAITING. Total waktu sampai delivery adalah β_o−b_o.

## 3. Algoritma 4 — Customer Agent Procedure

**Input:** Customer c, tick t, record o_c. **Output:** state Customer dan kemungkinan CANCELLED/COMPLETED pada order. Inisialisasi `sC = WAITING`, `w = 0`, serta order AVAILABLE dilakukan oleh fase generation, sekali saja.

```text
ALGORITHM 4: Customer Agent Procedure
PROCEDURE CustomerAgentProcedure(c, t)
    o ← oc[c]

    IF sC[c] = EXIT THEN
        RETURN
    END IF

    IF sC[c] = WAITING THEN
        IF d[o] != NONE THEN
            REQUIRE ta[o] != NONE
            w[c] ← ta[o] - b[o]
            sC[c] ← IN_SERVICE
        ELSE
            REQUIRE u[o] = AVAILABLE
            w[c] ← t - b[o]
            IF w[c] >= tau THEN
                u[o] ← CANCELLED
                tx[o] ← t
                sC[c] ← EXIT
                RETURN
            END IF
        END IF
    END IF

    // A status read may follow observation of assignment in this activation.
    // This does not call the Customer procedure a second time.
    IF sC[c] = IN_SERVICE THEN
        IF TrackOrder(c) = TRUE THEN
            u[o] ← COMPLETED
            tc[o] ← t
            sC[c] ← EXIT
        END IF
    END IF
END PROCEDURE
```

Customer boleh mengakui DELIVERED yang sudah terlihat saat baru berpindah dari WAITING ke IN_SERVICE; tidak perlu menunda acknowledgment satu tick ekstra hanya karena state Customer belum sempat diperbarui. Normalnya, Driver belum bisa menyelesaikan seluruh rute dalam tick assignment karena Driver hanya menjalankan satu cabang per tick.

Tidak ada `w ← w + 1` pada tick birth. Rumus t−b_o membuat umur nol pada birth dan tepat 60 pada deadline. Waktu assignment memakai timestamp Driver α_o agar tidak bertambah satu menit hanya karena Customer mengamati assignment pada fase berikutnya.

## 4. Algoritma 5 — Track Order

**Input:** Customer c dan order o_c. **Output:** boolean delivered. **Efek samping:** tidak ada; method tidak mengubah status atau posisi.

```text
ALGORITHM 5: Track Order
FUNCTION TrackOrder(c) RETURNS BOOLEAN
    o ← oc[c]
    REQUIRE o exists in Orders
    IF u[o] = DELIVERED THEN
        RETURN TRUE
    ELSE
        RETURN FALSE
    END IF
END FUNCTION
```

Track Order tidak memeriksa kesiapan merchant, posisi Driver, atau probabilitas delivery. Customer Agent Procedure yang menulis COMPLETED. Track Order tidak dipanggil lagi untuk Customer EXIT, sehingga return FALSE pada status COMPLETED tidak membuka ulang order.

## 5. Timeline pemeriksaan

Contoh b_o = 100 dan order tidak mendapat Driver:

| Tick | Fase Customer | Fase Merchant | Fase Driver |
|---|---|---|---|
| 100 | w_c = 0; tetap WAITING | Receipt; mulai preparation, atau READY jika p = 0 | Boleh matching |
| 159 | w_c = 59; tetap WAITING | Preparation/handover sesuai kondisi | Kesempatan matching terakhir sebelum timeout |
| 160 | w_c = 60; CANCELLED; EXIT | Stop/dispose/return sesuai status komponen; KPI unit/nilai produk hanya untuk PREPARING | Order tidak masuk available pool |

Jika Driver mengklaim pada tick 159, Customer tick 160 melihat d_o ≠ ∅, menyimpan w_c = 59, dan masuk IN_SERVICE tanpa cancellation. Jika delivery terjadi pada tick 170, Customer paling awal menulis COMPLETED pada tick 171 karena urutan aktivasi.

Cancellation dibaca Merchant pada tick yang sama sebelum Resolve menghapus Customer aktif. Ini memastikan tugas lokal kedua merchant integrated dapat ditutup sebelum order dikeluarkan dari LiveOrders.
