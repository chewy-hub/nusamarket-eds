"""Pembangkit data sintetis NusaMarket (3 sumber data).

Sumber 1: PostgreSQL skema `source` (customers, orders, order_items)
Sumber 2: data/raw/sellers.csv
Sumber 3: data/raw/reviews.json

Hasil selalu sama karena seed dan tanggal acuan dikunci.
Data sengaja dikotori untuk diuji di tahap ETL.
"""
import csv
import json
import os
import random
from datetime import date, timedelta
from pathlib import Path

from faker import Faker
from sqlalchemy import create_engine, text
from sqlalchemy.engine import URL

SEED = 42
START_DATE = date(2025, 1, 1)
SNAPSHOT_DATE = date(2026, 10, 31)  # "hari ini" versi data historis
N_SELLERS = 150
N_CUSTOMERS = 3000
N_ORDERS = 12000

RAW_DIR = Path(__file__).resolve().parents[1] / "data" / "raw"

rng = random.Random(SEED)
fake = Faker("id_ID")
fake.seed_instance(SEED)

# kota baku: (provinsi, tambahan hari risiko telat, variasi penulisan tidak baku)
CITIES = {
    "Jakarta Selatan": ("DKI Jakarta", 0.00, ["Jaksel", "JAKARTA SELATAN", "Jakarta  Selatan"]),
    "Bandung": ("Jawa Barat", 0.00, ["BANDUNG", "Kota Bandung", "bandung "]),
    "Semarang": ("Jawa Tengah", 0.01, ["SEMARANG", "Kota Semarang", "Smg"]),
    "Yogyakarta": ("DI Yogyakarta", 0.01, ["Jogja", "YOGYAKARTA", "Jogjakarta"]),
    "Surabaya": ("Jawa Timur", 0.01, ["SBY", "surabaya", "Kota Surabaya"]),
    "Denpasar": ("Bali", 0.05, ["DENPASAR", "Kota Denpasar"]),
    "Medan": ("Sumatera Utara", 0.10, ["MEDAN", "Kota Medan", "medan"]),
    "Palembang": ("Sumatera Selatan", 0.08, ["PALEMBANG", "Plg"]),
    "Balikpapan": ("Kalimantan Timur", 0.12, ["BALIKPAPAN", "Balik Papan"]),
    "Makassar": ("Sulawesi Selatan", 0.14, ["MAKASSAR", "Makasar", "Mks"]),
    "Jayapura": ("Papua", 0.28, ["JAYAPURA", "Jaya Pura"]),
}
CITY_NAMES = list(CITIES)
CITY_WEIGHTS = [20, 14, 9, 7, 15, 6, 10, 6, 4, 7, 2]

PRODUCTS = {
    "Fashion": [("Kaos Polos", 55000), ("Kemeja Flanel", 140000), ("Celana Jeans", 210000), ("Hijab Segiempat", 35000)],
    "Elektronik": [("Earphone Bluetooth", 125000), ("Power Bank", 180000), ("Mouse Wireless", 85000), ("Kabel Charger", 30000)],
    "Rumah Tangga": [("Rak Dinding", 75000), ("Panci Set", 250000), ("Sprei Katun", 160000), ("Lampu Meja", 90000)],
    "Kecantikan": [("Serum Wajah", 95000), ("Sunscreen", 70000), ("Lip Tint", 45000), ("Facial Wash", 50000)],
    "Makanan": [("Keripik Tempe", 25000), ("Kopi Bubuk", 60000), ("Sambal Botol", 35000), ("Kue Kering", 80000)],
}

COMMENTS = {
    "telat_tiba": ["Pengiriman lama sekali, barang datang terlambat", "Paket telat sampai, lewat dari estimasi", "Kecewa, nunggu lama banget baru sampai", "Kurirnya lambat, kiriman tertunda berhari-hari"],
    "telat_kirim": ["Seller lambat kirim, pesanan lama diproses", "Penjual lama banget baru dikirim", "Sudah bayar tapi tidak segera dikirim, lambat", "Pengiriman lama, seller telat proses pesanan"],
    "rusak": ["Barang rusak saat diterima", "Kemasan penyok dan isinya pecah", "Produk cacat, tidak bisa dipakai"],
    "tidak_sesuai": ["Barang tidak sesuai deskripsi", "Warna beda dengan foto", "Ukuran tidak sesuai pesanan"],
    "respon": ["Penjual tidak merespon chat", "Respon seller sangat lambat dan tidak membantu"],
    "netral": ["Lumayan, sesuai harga", "Barang cukup oke", "Biasa saja"],
    "positif": ["Barang bagus dan cepat sampai", "Sesuai deskripsi, mantap", "Pengemasan rapi, puas sekali", "Kualitas oke, recommended"],
}


def messy_date(value):
    """Tulis tanggal dengan format campuran (hari selalu sebelum bulan)."""
    if value is None:
        return None
    fmt = rng.choices(["%Y-%m-%d", "%d/%m/%Y", "%d-%m-%Y", "%Y/%m/%d"], [75, 12, 8, 5])[0]
    return value.strftime(fmt)


def messy_city(city, rate=0.12):
    return rng.choice(CITIES[city][2]) if rng.random() < rate else city


def make_sellers():
    sellers = []
    for i in range(1, N_SELLERS + 1):
        city = rng.choices(CITY_NAMES, CITY_WEIGHTS)[0]
        # profil perilaku, hanya dipakai simulasi (tidak ikut ditulis)
        profile = rng.choices(["baik", "sedang", "buruk"], [65, 23, 12])[0]
        popularity = min(rng.paretovariate(1.6), 5.0)
        if i <= 6:  # penjualan tinggi tetapi bermasalah
            profile, popularity = "buruk", 7.0
        sellers.append({
            "seller_id": f"SLR{i:04d}",
            "seller_name": f"{fake.last_name()} {rng.choice(['Store', 'Shop', 'Jaya', 'Mart', 'Official'])} {i}",
            "city": city,
            "province": CITIES[city][0],
            "main_category": rng.choice(list(PRODUCTS)),
            "tier": rng.choices(["Regular", "Power", "Official"], [70, 22, 8])[0],
            "join_date": START_DATE - timedelta(days=rng.randint(30, 1500)),
            "_profile": profile,
            "_popularity": popularity,
        })
    return sellers


def make_customers():
    customers = []
    for i in range(1, N_CUSTOMERS + 1):
        city = rng.choices(CITY_NAMES, CITY_WEIGHTS)[0]
        customers.append({
            "customer_id": f"CUS{i:05d}",
            "customer_name": fake.name(),
            "email": f"pelanggan{i}@example.com",
            "city": city,
            "province": CITIES[city][0],
        })
    return customers


def make_review(order_id, late_ship, late_arrival, profile, review_date):
    if late_arrival:
        score = rng.choices([1, 2, 3, 4, 5], [32, 30, 20, 11, 7])[0]
    elif profile == "buruk":
        score = rng.choices([1, 2, 3, 4, 5], [14, 18, 24, 24, 20])[0]
    else:
        score = rng.choices([1, 2, 3, 4, 5], [3, 5, 10, 32, 50])[0]

    if score <= 2:
        if late_arrival and rng.random() < 0.75:
            topic = "telat_kirim" if late_ship else "telat_tiba"
        else:
            topic = rng.choice(["rusak", "tidak_sesuai", "respon"])
    elif score == 3:
        topic = "netral"
    else:
        topic = "positif"

    return {
        "order_id": order_id,
        "score": score,
        "comment": rng.choice(COMMENTS[topic]),
        "review_date": review_date,
    }


def make_orders(sellers, customers):
    orders, items, reviews = [], [], []
    weights = [s["_popularity"] for s in sellers]
    span = (SNAPSHOT_DATE - START_DATE).days
    order_dates = sorted(START_DATE + timedelta(days=rng.randint(0, span)) for _ in range(N_ORDERS))

    for i, order_date in enumerate(order_dates, start=1):
        order_id = f"ORD{i:07d}"
        seller = rng.choices(sellers, weights)[0]
        customer = rng.choice(customers)
        profile = seller["_profile"]

        ship_deadline = order_date + timedelta(days=2)
        p_late_ship = {"baik": 0.04, "sedang": 0.15, "buruk": 0.42}[profile]
        if order_date.month == 12:  # musim ramai
            p_late_ship *= 1.5
        if rng.random() < p_late_ship:
            shipped = ship_deadline + timedelta(days=rng.randint(1, 5))
        else:
            shipped = order_date + timedelta(days=rng.randint(0, 2))

        transit = 3 if customer["city"] == seller["city"] else 5
        estimated = ship_deadline + timedelta(days=transit)
        p_courier = 0.05 + CITIES[customer["city"]][1]
        if rng.random() < p_courier:
                        arrival = max(estimated, shipped) + timedelta(days=rng.randint(1, 6))
        else:
            arrival = shipped + timedelta(days=rng.randint(1, transit))

        status = "selesai"
        if rng.random() < 0.03:
            status, shipped, arrival = "dibatalkan", None, None
        elif shipped > SNAPSHOT_DATE:
            status, shipped, arrival = "diproses", None, None
        elif arrival > SNAPSHOT_DATE:
            status, arrival = "dikirim", None

        orders.append({
            "order_id": order_id,
            "customer_id": customer["customer_id"],
            "seller_id": seller["seller_id"],
            "order_status": status,
            "order_date": order_date,
            "ship_deadline": ship_deadline,
            "shipped_date": shipped,
            "estimated_arrival": estimated,
            "actual_arrival": arrival,
        })

        products = PRODUCTS[seller["main_category"]]
        for item_no, (name, price) in enumerate(rng.sample(products, rng.choices([1, 2, 3], [70, 22, 8])[0]), start=1):
            items.append({
                "order_id": order_id,
                "item_no": item_no,
                "product_name": name,
                "category": seller["main_category"],
                "quantity": rng.choices([1, 2, 3], [80, 15, 5])[0],
                "unit_price": price,
            })

        if status == "selesai" and rng.random() < 0.70:
            review_date = min(arrival + timedelta(days=rng.randint(0, 4)), SNAPSHOT_DATE)
            reviews.append(make_review(order_id, shipped > ship_deadline, arrival > estimated, profile, review_date))

    for n, review in enumerate(reviews, start=1):
        review["review_id"] = f"REV{n:07d}"
    return orders, items, reviews


def make_dirty(sellers, customers, orders, reviews):
    """Suntikkan anomali. Mengembalikan catatan jumlahnya."""
    log = {}

    # tanggal tiba kosong padahal selesai, dan tanggal tiba mendahului tanggal kirim
    done = [o for o in orders if o["order_status"] == "selesai"]
    picked = rng.sample(done, int(len(done) * 0.045))
    n_null = int(len(done) * 0.03)
    for o in picked[:n_null]:
        o["actual_arrival"] = None
    for o in picked[n_null:]:
        o["actual_arrival"] = o["shipped_date"] - timedelta(days=rng.randint(1, 3))
    log["order_selesai_tanpa_tanggal_tiba"] = n_null
    log["order_tiba_sebelum_dikirim"] = len(picked) - n_null

    for o in orders:
        for col in ["order_date", "ship_deadline", "shipped_date", "estimated_arrival", "actual_arrival"]:
            o[col] = messy_date(o[col])
    for c in customers:
        c["city"] = messy_city(c["city"])
    for s in sellers:
        s["city"] = messy_city(s["city"])
        s["join_date"] = messy_date(s["join_date"])

    missing_tier = rng.sample(sellers, 7)
    for s in missing_tier:
        s["tier"] = ""
    log["seller_tanpa_tier"] = len(missing_tier)

    no_comment = rng.sample(reviews, int(len(reviews) * 0.08))
    for r in no_comment:
        r["comment"] = None
    bad_score = rng.sample(reviews, int(len(reviews) * 0.01))
    for r in bad_score:
        r["score"] = rng.choice([0, 6, 10, -1])
    for r in reviews:
        r["review_date"] = messy_date(r["review_date"])
    log["review_tanpa_komentar"] = len(no_comment)
    log["review_skor_tidak_valid"] = len(bad_score)

    for name, rows, rate in [("order", orders, 0.02), ("review", reviews, 0.02), ("seller", sellers, 0.03)]:
        dups = [dict(r) for r in rng.sample(rows, int(len(rows) * rate))]
        rows.extend(dups)
        log[f"{name}_ganda"] = len(dups)
    return log


DDL = """
CREATE SCHEMA IF NOT EXISTS source;
DROP TABLE IF EXISTS source.order_items, source.orders, source.customers;
CREATE TABLE source.customers (
    customer_id TEXT, customer_name TEXT, email TEXT, city TEXT, province TEXT
);
-- tanggal disimpan sebagai TEXT dan tanpa primary key: meniru sistem lama yang kotor
CREATE TABLE source.orders (
    order_id TEXT, customer_id TEXT, seller_id TEXT, order_status TEXT,
    order_date TEXT, ship_deadline TEXT, shipped_date TEXT,
    estimated_arrival TEXT, actual_arrival TEXT
);
CREATE TABLE source.order_items (
    order_id TEXT, item_no INT, product_name TEXT, category TEXT,
    quantity INT, unit_price INT
);
"""


def load_postgres(tables):
    url = URL.create(
        "postgresql+psycopg2",
        username=os.environ["DB_USER"],
        password=os.environ["DB_PASSWORD"],
        host=os.getenv("DB_HOST", "localhost"),
        port=int(os.getenv("DB_PORT", "5432")),
        database=os.environ["DB_NAME"],
    )
    with create_engine(url).begin() as conn:
        conn.exec_driver_sql(DDL)
        for table, rows in tables.items():
            cols = list(rows[0])
            sql = f"INSERT INTO source.{table} ({', '.join(cols)}) VALUES ({', '.join(':' + c for c in cols)})"
            conn.execute(text(sql), rows)


def write_csv(path, rows):
    cols = [c for c in rows[0] if not c.startswith("_")]
    with open(path, "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=cols, extrasaction="ignore", lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)


def main():
    sellers = make_sellers()
    customers = make_customers()
    orders, items, reviews = make_orders(sellers, customers)
    log = make_dirty(sellers, customers, orders, reviews)

    RAW_DIR.mkdir(parents=True, exist_ok=True)
    (RAW_DIR / "reviews_live.json").unlink(missing_ok=True)  # reset data simulator
    write_csv(RAW_DIR / "sellers.csv", sellers)
    with open(RAW_DIR / "reviews.json", "w", encoding="utf-8", newline="\n") as f:
        json.dump(reviews, f, ensure_ascii=False, indent=1)
    # salinan sumber database, untuk disertakan sebagai dataset pengumpulan
    write_csv(RAW_DIR / "export_customers.csv", customers)
    write_csv(RAW_DIR / "export_orders.csv", orders)
    write_csv(RAW_DIR / "export_order_items.csv", items)
    with open(RAW_DIR / "anomaly_log.json", "w", encoding="utf-8", newline="\n") as f:
        json.dump(log, f, indent=2)

    load_postgres({"customers": customers, "orders": orders, "order_items": items})

    print("Selesai membuat data:")
    for name, rows in [("sellers", sellers), ("customers", customers), ("orders", orders),
                       ("order_items", items), ("reviews", reviews)]:
        print(f"  {name:<12} {len(rows):>6} baris")
    print("Anomali yang disuntikkan:", json.dumps(log, indent=2))


if __name__ == "__main__":
    main()
