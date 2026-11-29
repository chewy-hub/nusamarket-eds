# Data Dictionary: Sumber Data NusaMarket

Periode data: 1 Januari 2025 s.d. 31 Oktober 2026 (tanggal acuan). Seed: 42.
Format tanggal campuran: `YYYY-MM-DD`, `DD/MM/YYYY`, `DD-MM-YYYY`, `YYYY/MM/DD` (hari selalu sebelum bulan pada format berawalan hari).

## Sumber 1: PostgreSQL, skema `source` (terstruktur)

| Tabel | Kolom | Keterangan |
|---|---|---|
| customers | customer_id | ID pelanggan |
| customers | customer_name, email | Data pribadi sintetis, dianonimkan di warehouse |
| customers | city, province | Wilayah tujuan; penulisan kota tidak selalu baku |
| orders | order_id, customer_id, seller_id | Satu order hanya dari satu seller |
| orders | order_status | selesai, dikirim, diproses, dibatalkan |
| orders | order_date | Tanggal pesan |
| orders | ship_deadline | Batas kirim seller (order_date + 2 hari) |
| orders | shipped_date | Tanggal dikirim; kosong jika belum atau batal |
| orders | estimated_arrival | Estimasi tiba |
| orders | actual_arrival | Tanggal tiba; kosong jika belum tiba, batal, atau data hilang |
| order_items | order_id, item_no | Kunci item |
| order_items | product_name, category, quantity, unit_price | Detail barang (rupiah) |

## Sumber 2: `data/raw/sellers.csv` (terstruktur)

seller_id, seller_name, city, province, main_category, tier (Regular/Power/Official), join_date.

## Sumber 3: `data/raw/reviews.json` (semi-terstruktur)

order_id, score (1-5), comment (teks bebas bahasa Indonesia), review_date, review_id.

## Definisi keterlambatan

- Terlambat kirim: shipped_date > ship_deadline
- Terlambat tiba: actual_arrival > estimated_arrival

## Anomali yang disuntikkan

Duplikasi order, ulasan, dan seller; format tanggal campuran; nama kota tidak baku; tier dan komentar kosong; skor di luar 1-5; order selesai tanpa tanggal tiba; tanggal tiba sebelum tanggal kirim. Jumlahnya tercatat di `data/raw/anomaly_log.json`.

## Catatan

Hubungan antara keterlambatan dan skor rendah sengaja ditanam di simulasi. Hasil analisis menunjukkan kemampuan sistem mendeteksi pola, bukan temuan tentang marketplace nyata.
