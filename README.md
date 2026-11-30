# NusaMarket: Seller & Logistics Monitoring Marketplace

Proyek akhir mata kuliah Enterprise Data System (EDS) oleh Cherry Setiawan.

Sistem ini menggabungkan data transaksi, profil seller, dan ulasan pembeli untuk memantau keterlambatan pengiriman, kinerja seller, dan keluhan pembeli. NusaMarket adalah marketplace fiktif dan seluruh datanya sintetis.

## Arsitektur

```
Sumber data                    ETL (Python)              Warehouse             Dashboard
PostgreSQL (transaksi)  ─┐
CSV (profil seller)     ─┼─> extract > transform > load ─> PostgreSQL ─> Streamlit + Plotly
JSON (ulasan)           ─┘          + data quality         (star schema)    (login per peran)
```

| Komponen | Teknologi |
|---|---|
| Database sumber dan warehouse | PostgreSQL 16 (skema `source` dan `warehouse`) |
| ETL dan data quality | Python 3.11, pandas, SQLAlchemy |
| Dashboard | Streamlit, Plotly |
| Lingkungan | Docker Compose |

## Struktur folder

| Folder / file | Isi |
|---|---|
| `data_generator/` | Pembuat data sintetis (seed tetap, 42) |
| `etl/` | Extract, transform, load, data quality, hak akses, simulator |
| `sql/` | Skema awal, tabel warehouse, view dan hak akses |
| `dashboard/` | Aplikasi dashboard |
| `dataset/` | Salinan dataset yang dipakai |
| `docs/` | Dokumentasi data |
| `docker-compose.yml`, `Dockerfile` | Konfigurasi container |

## Instalasi

### 1. Siapkan lingkungan

Pilih salah satu.

- **GitHub Codespaces** (lingkungan yang dipakai untuk pengembangan dan pengujian): buka repositori ini di GitHub, klik **Code > Codespaces > Create codespace on main**. Docker sudah tersedia.
- **Komputer lokal**: pasang Git dan Docker Desktop, lalu clone repositori ini. Cara ini belum diuji oleh penulis.

### 2. Buat file `.env`

```bash
cp .env.example .env
```

Buka `.env`, lalu ganti semua nilai `isi_password_di_sini` dengan password pilihan sendiri.

| Variabel | Kegunaan |
|---|---|
| `DB_NAME`, `DB_USER` | Nama database dan akun utama |
| `DB_PASSWORD` | Password akun utama |
| `PW_MANAJER` | Login peran Manajer operasional |
| `PW_SELLER` | Login peran Tim seller management |
| `PW_CX` | Login peran Tim customer experience |
| `PW_ANALIS` | Login peran Analis |
| `PW_ADMIN` | Login peran Admin data |

File `.env` berisi password dan tidak ikut diunggah ke GitHub.

### 3. Jalankan container

```bash
docker compose up -d --build
docker compose ps
```

Tunggu sampai `nusamarket_db` berstatus `healthy` dan `nusamarket_dashboard` berstatus `Up`.

### 4. Buat data sumber

```bash
docker compose exec dashboard python data_generator/generate.py
```

### 5. Jalankan ETL

```bash
docker compose exec dashboard python etl/run_etl.py
```

### 6. Buka dashboard

- Codespaces: tab **Ports**, buka port **8501**.
- Lokal: http://localhost:8501

Pilih peran, lalu masukkan password peran tersebut dari `.env`.

## Hasil yang diharapkan

Dengan seed 42, hasil setiap kali dijalankan dari awal sama.

| Data sumber | Jumlah baris |
|---|---|
| Seller | 154 |
| Pembeli | 3.000 |
| Order | 12.240 |
| Item order | 16.666 |
| Ulasan | 8.267 |

Jumlah di atas sudah termasuk duplikat yang sengaja disisipkan. Setelah ETL, warehouse berisi **12.000 order** dan **8.024 ulasan**. Di dashboard (semua periode): terlambat kirim **14,0%**, terlambat tiba **16,8%**, rata-rata rating **4,03** (tepat waktu) dibanding **2,32** (terlambat tiba).

## Simulasi near real-time

Jalankan di dua terminal terpisah.

```bash
# Terminal 1: ETL diulang tiap 60 detik
docker compose exec dashboard python etl/run_etl.py --loop 60
```

```bash
# Terminal 2: 15 order baru tiap 30 detik
docker compose exec dashboard python etl/simulate.py --every 30
```

Total order di panel Keterlambatan akan bertambah. Hentikan dengan `Ctrl+C`. Untuk kembali ke data awal, jalankan lagi langkah 4 dan 5.

## Hak akses

| Peran | Panel dashboard |
|---|---|
| Manajer operasional | Keterlambatan, Dampak ke rating |
| Tim seller management | Seller sering terlambat, Seller berisiko |
| Tim customer experience | Keluhan pembeli, Dampak ke rating |
| Analis | Semua panel |
| Admin data | Data quality |

Pembatasan diterapkan di PostgreSQL melalui role dan view (`sql/access.sql`).

## Menghentikan

```bash
docker compose down        # berhenti, data database tetap tersimpan
docker compose down -v     # berhenti dan hapus data database
```

## Masalah umum

| Masalah | Penyelesaian |
|---|---|
| Port 5432 sudah dipakai | Matikan PostgreSQL lain di komputer, atau ubah `"5432:5432"` menjadi `"5433:5432"` di `docker-compose.yml` |
| Login dashboard gagal | Pastikan langkah 5 sudah dijalankan dan password sesuai `.env` |
| `DB_PASSWORD` diganti tetapi tidak berlaku | Jalankan `docker compose down -v`, lalu ulangi dari langkah 3 |
| Codespaces dibuka kembali | Jalankan `docker compose up -d` |

## Batasan

- Data sintetis. Hubungan antara keterlambatan dan rating rendah sengaja ditanam di generator, sehingga hasilnya menunjukkan kemampuan sistem mendeteksi pola, bukan temuan tentang marketplace nyata.
- Pembaruan bersifat near real-time (berkala), bukan streaming.
- Order dari simulator selalu dikirim tepat waktu.
