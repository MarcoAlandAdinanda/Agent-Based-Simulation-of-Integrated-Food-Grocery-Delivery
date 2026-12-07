# Temuan umum yang menonjol pada policy DOE

Sumber: `../run_summaries.csv`. Analisis ini merangkum 54 policy cells × 50 seed blocks (2.700 policy runs); baseline food-only tidak dicampur ke peringkat DOE. Unit replikasi adalah seed. Ini adalah ringkasan deskriptif atas satu konteks tetap, bukan efek kausal di operasi nyata.

## 1. Skala perubahan antar-kebijakan

Rentang mean antar-policy sangat besar relatif terhadap rata-rata KPI. Produktivitas Driver bervariasi 0.545–0.866 service unit/Driver-jam (rentang sekitar 45% dari mean umum); food completion 42.9%–58.2% (rentang 31%); waktu food completion 67.5–91.3 ticks (rentang 30%); revenue platform/order Rp5,171–Rp8,643 (50%); profit Driver/order Rp11,549–Rp21,076 (66%); intensitas emisi 1,253–1,815 (38%). Untuk total emisi, rentangnya lebih kecil relatifnya, tetapi tetap 273,830–324,485 (sekitar 16.6%). Detail semua KPI di `metric_spread.csv`.

Pada umumnya, sebaran 50 seed di dalam satu policy lebih kecil daripada rentang antar-policy: rata-rata CV lintas sel sekitar 4.0% untuk produktivitas, 3.3% untuk food completion, 3.5% untuk waktu food, 4.2% untuk revenue platform, dan 5.2% untuk profit Driver. Dengan demikian, faktor kebijakan yang dicoba memisahkan performa cukup kuat dalam konteks DOE ini.

## 2. Pemenang berbeda menurut sasaran, dan cukup stabil per seed

| Sasaran | Sel terbaik berdasarkan mean | Frekuensi terbaik di 50 seed |
|---|---|---:|
| Produktivitas | P53: 0.866 unit/Driver-jam | 35/50 (70%) |
| Food completion | P53: 58.17% | 28/50 (56%) |
| Waktu penyelesaian food | P41: 67.50 ticks | 22/50 (44%) |
| Revenue platform/order | P52: Rp8,642.76 | 35/50 (70%) |
| Profit Driver/order | P53: Rp21,075.83 | 37/50 (74%) |
| Total emisi terendah | P05: 273,829.8 | 41/50 (82%) |

Artinya, P53 bukan sekadar pemenang karena satu seed tertentu: ia sering unggul untuk output dan profit Driver. P05 konsisten menekan total emisi, tetapi produktivitas, revenue, dan completion-nya lebih rendah. Tidak ada kebijakan yang mendominasi semua sasaran. Untuk emisi intensity, mean terendah P53, tetapi ia hanya menjadi terbaik pada 13/50 seed; beberapa policy lain dekat dan saling bertukar posisi. Tabel rank lengkap tersedia di `policy_seed_stability.csv`.

## 3. Beberapa hubungan antar-KPI

Korelasi di bawah dihitung lintas 54 mean policy, sehingga hanya pola deskriptif:

- Produktivitas berkorelasi positif dengan food completion (Spearman ρ=0.60) dan negatif dengan pembatalan (ρ=−0.62) serta waktu selesai food (ρ=−0.38). Dalam rancangan ini, produktivitas yang lebih tinggi cenderung hadir bersama layanan food yang lebih baik.
- Produktivitas dan intensitas emisi per service unit sangat berkorelasi negatif (ρ=−0.93), tetapi produktivitas dan total emisi berkorelasi positif lebih moderat (ρ=0.35). Policy yang mengeluarkan lebih banyak service unit dapat menurunkan emisi per unit sambil tetap memakai lebih banyak emisi total.
- Intensitas emisi dan total emisi hampir tidak berkorelasi antar-policy (ρ=−0.02). Karena itu dua KPI emisi ini tidak bisa dipertukarkan.
- Revenue platform dan profit Driver hanya punya korelasi sedang (ρ=0.42). Prioritas `highest_value` meningkatkan revenue platform secara marginal, tetapi menurunkan profit Driver relatif grand mean; siapa yang menerima nilai finansial bergantung pada policy.
- Food completion dan cancellation berkorelasi hampir −1 (ρ=−0.996), tetapi ini sebagian besar konsekuensi definisi outcome, bukan penemuan independen: completion + cancellation + unfinished = 1 pada seluruh 2.700 run (galat numerik maksimum 2.2e−16).

Korelasi dan definisinya disimpan di `policy_mean_correlations.csv` dan `food_outcome_partition_check.csv`. Tidak dilakukan penyesuaian atas faktor kebijakan pada korelasi ini; jangan dibaca sebagai hubungan sebab-akibat.

## 4. Insight tentang siapa yang diuntungkan

Efek kebijakan tidak hanya mengubah performa sistem, tetapi juga pembagian manfaat. `nearest_customer` memberi efek marginal positif pada revenue platform dan profit Driver, sedangkan `nearest_restaurant` meningkatkan revenue platform tetapi menurunkan profit Driver relatif grand mean. `highest_value` menghasilkan tambahan marginal revenue platform (+Rp320/order), namun efek profit Driver negatif (−Rp252/order); `nearest` memberi tambahan profit Driver (+Rp1,436/order) dan revenue platform (+Rp228/order). Angka ini adalah efek marginal rata-rata atas level faktor, bukan kontras kausal universal—interaksi Store × pickup/priority tetap perlu diperhatikan.

## 5. Empat profil yang memberi gambaran trade-off

| Policy | Store / batas / pickup / prioritas | Service unit/jam | Food selesai | Food ticks | Revenue platform/order | Profit Driver/order | Total emisi |
|---|---|---:|---:|---:|---:|---:|---:|
| P53 | nearest_customer / 30 / food_first / nearest | 0.866 | 58.17% | 68.14 | Rp8,423 | Rp21,076 | 311,888 |
| P41 | nearest_customer / 10 / food_first / nearest | 0.786 | 55.91% | 67.50 | Rp7,592 | Rp18,971 | 298,586 |
| P52 | nearest_customer / 30 / food_first / highest_value | 0.821 | 48.49% | 79.89 | Rp8,643 | Rp19,823 | 319,355 |
| P05 | uniform / 10 / food_first / nearest | 0.591 | 48.79% | 68.89 | Rp5,584 | Rp13,396 | 273,830 |

Ini memperlihatkan prioritas yang berbeda secara konkret: P41 lebih cepat menyelesaikan food daripada P53 dengan produktivitas dan profit lebih rendah; P52 memaksimalkan revenue platform tetapi melayani food lebih lambat; P05 menekan emisi total tetapi bukan output ekonomi. Seluruh 54 profil tersedia di `policy_cell_means.csv`; subset ini di `notable_policy_profiles.csv`.

## 6. Batas pembacaan

- Seluruh hasil dikondisikan pada p_integration=0.44, 300 pelanggan/hari, dan preparation multipliers 1.0; peringkat dapat berubah pada konteks lain.
- 50 seed memberi gambaran variasi model, tetapi pemilihan policy setelah mengamati 54 × banyak KPI tetap berisiko winner’s curse. Frekuensi kemenangan membantu menunjukkan kestabilan, tetapi tidak menggantikan kontras berpasangan dan koreksi uji.
- Peringkat emisi total dan intensity menjawab tujuan berbeda; intensitas yang lebih rendah tidak menyiratkan total yang lebih rendah.
- Matriks kebijakan punya banyak interaksi; efek marginal tidak menjamin arah/besar yang sama dalam setiap kombinasi.
- P-value/interval pada berbagai metrik bersifat eksploratif; banyaknya pengujian perlu diperhitungkan sebelum klaim konfirmatori.

## Tabel tambahan

- `metric_spread.csv`: rentang mean antar-policy dan variasi dalam-policy.
- `policy_seed_stability.csv`: peringkat, frekuensi menang dan top quartile per seed.
- `policy_mean_correlations.csv`: korelasi Spearman/Pearson lintas mean policy.
- `selected_factor_effects.csv`: efek marginal untuk KPI inti.
- `notable_policy_profiles.csv`: mean dan SD untuk profil P53/P52/P41/P05/P01.
- `food_outcome_partition_check.csv`: pemeriksaan identitas partisi outcome food.
