"""TRANSFORM: bersihkan, seragamkan, hitung keterlambatan, ambil kata kunci keluhan."""
import hashlib
import os
import re

import pandas as pd

DATE_FORMATS = [
    (r"\d{4}-\d{2}-\d{2}", "%Y-%m-%d"),
    (r"\d{2}/\d{2}/\d{4}", "%d/%m/%Y"),
    (r"\d{2}-\d{2}-\d{4}", "%d-%m-%Y"),
    (r"\d{4}/\d{2}/\d{2}", "%Y/%m/%d"),
]
ORDER_DATES = ["order_date", "ship_deadline", "shipped_date", "estimated_arrival", "actual_arrival"]

# data acuan wilayah: kota baku -> (provinsi, penulisan lain)
REGIONS = {
    "Jakarta Selatan": ("DKI Jakarta", ["jaksel"]),
    "Bandung": ("Jawa Barat", []),
    "Semarang": ("Jawa Tengah", ["smg"]),
    "Yogyakarta": ("DI Yogyakarta", ["jogja", "jogjakarta"]),
    "Surabaya": ("Jawa Timur", ["sby"]),
    "Denpasar": ("Bali", []),
    "Medan": ("Sumatera Utara", []),
    "Palembang": ("Sumatera Selatan", ["plg"]),
    "Balikpapan": ("Kalimantan Timur", ["balik papan"]),
    "Makassar": ("Sulawesi Selatan", ["makasar", "mks"]),
    "Jayapura": ("Papua", ["jaya pura"]),
}
CITY_LOOKUP = {alias: city for city, (_, aliases) in REGIONS.items() for alias in [city.lower(), *aliases]}

# kamus keluhan: kategori -> kata/frasa yang dicari
COMPLAINTS = {
    "Keterlambatan": ["lama", "telat", "terlambat", "lambat", "tertunda", "nunggu"],
    "Barang rusak": ["rusak", "pecah", "penyok", "cacat"],
    "Tidak sesuai": ["tidak sesuai", "beda"],
    "Respon penjual": ["merespon", "respon"],
}


def parse_date(series):
    result = pd.Series(pd.NaT, index=series.index, dtype="datetime64[ns]")
    text = series.fillna("").astype(str).str.strip()
    for pattern, fmt in DATE_FORMATS:
        mask = text.str.fullmatch(pattern)
        result[mask] = pd.to_datetime(text[mask], format=fmt, errors="coerce")
    return result


def clean_city(name):
    key = re.sub(r"\s+", " ", str(name)).strip().lower().removeprefix("kota ")
    if key not in CITY_LOOKUP:
        raise ValueError(f"Nama kota tidak dikenal: {name!r}. Tambahkan ke REGIONS.")
    return CITY_LOOKUP[key]


def anonymize(customer_id):
    salt = os.getenv("ANON_SALT", "nusamarket")
    return hashlib.sha256(f"{salt}:{customer_id}".encode()).hexdigest()[:16]


def date_key(series):
    return series.dt.strftime("%Y%m%d").astype(int)


def transform(raw):
    # wilayah
    dim_region = pd.DataFrame(
        [(i, city, prov) for i, (city, (prov, _)) in enumerate(REGIONS.items(), start=1)],
        columns=["region_key", "city", "province"])
    region_of = dict(zip(dim_region.city, dim_region.region_key))

    # seller: hapus ganda, isi tier kosong, samakan kota dan tanggal
    s = raw["sellers"].drop_duplicates("seller_id").sort_values("seller_id").reset_index(drop=True)
    s["seller_key"] = s.index + 1
    s["region_key"] = s.city.map(clean_city).map(region_of)
    s["tier"] = s.tier.fillna("Tidak diketahui").replace("", "Tidak diketahui")
    s["join_date"] = parse_date(s.join_date)
    dim_seller = s[["seller_key", "seller_id", "seller_name", "region_key", "main_category", "tier", "join_date"]]

    # pelanggan: anonim
    c = raw["customers"].drop_duplicates("customer_id").copy()
    c["customer_key"] = c.customer_id.map(anonymize)
    c["region_key"] = c.city.map(clean_city).map(region_of)
    dim_customer = c[["customer_key", "region_key"]]

    # order
    o = raw["orders"].drop_duplicates("order_id").copy()
    for col in ORDER_DATES:
        o[col] = parse_date(o[col])
    o["dq_flag"] = None
    # tanggal tiba mustahil: jangan ditebak, kosongkan lalu tandai
    impossible = o.actual_arrival < o.shipped_date
    o.loc[impossible, "actual_arrival"] = pd.NaT
    o.loc[impossible, "dq_flag"] = "tiba_sebelum_kirim"
    missing = (o.order_status == "selesai") & o.actual_arrival.isna() & ~impossible
    o.loc[missing, "dq_flag"] = "tanggal_tiba_hilang"

    for flag, days, actual, limit in [
        ("is_late_ship", "days_late_ship", "shipped_date", "ship_deadline"),
        ("is_late_arrival", "days_late_arrival", "actual_arrival", "estimated_arrival"),
    ]:
        diff = (o[actual] - o[limit]).dt.days
        o[days] = diff.clip(lower=0).astype("Int64")
        o[flag] = (diff > 0).astype("boolean").mask(diff.isna())

    items = raw["order_items"].assign(amount=lambda d: d.quantity * d.unit_price)
    totals = items.groupby("order_id").agg(item_count=("quantity", "sum"), total_amount=("amount", "sum"))
    o = o.join(totals, on="order_id")
    o[["item_count", "total_amount"]] = o[["item_count", "total_amount"]].fillna(0).astype(int)

    o["customer_key"] = o.customer_id.map(anonymize)
    o = o.merge(dim_customer, on="customer_key", how="inner")
    o = o.merge(dim_seller[["seller_id", "seller_key"]], on="seller_id", how="inner")
    o["order_date_key"] = date_key(o.order_date)
    fact_orders = o[["order_id", "seller_key", "customer_key", "region_key", "order_date_key", "order_status",
                     "ship_deadline", "shipped_date", "estimated_arrival", "actual_arrival", "is_late_ship",
                     "is_late_arrival", "days_late_ship", "days_late_arrival", "item_count", "total_amount",
                     "dq_flag"]]

    # ulasan: hapus ganda, buang skor di luar 1-5
    r = raw["reviews"].drop_duplicates("review_id")
    r = r[r.score.between(1, 5)].copy()
    r["comment"] = r.comment.str.strip()
    r["review_date"] = parse_date(r.review_date)
    r["review_date_key"] = date_key(r.review_date)
    r = r.merge(o[["order_id", "seller_key"]], on="order_id", how="inner")
    fact_reviews = r[["review_id", "order_id", "seller_key", "review_date_key", "score", "comment"]]

    # keluhan
    found = []
    for row in r[(r.score <= 2) & r.comment.notna()].itertuples():
        lower = row.comment.lower()
        for category, words in COMPLAINTS.items():
            for word in words:
                if re.search(rf"\b{word}\b", lower):
                    found.append((row.review_id, category, word))
    fact_complaints = pd.DataFrame(found, columns=["review_id", "category", "keyword"])

    # kalender
    days = pd.concat([o.order_date, r.review_date]).dropna().drop_duplicates().sort_values()
    dim_date = pd.DataFrame({
        "date_key": date_key(days), "full_date": days, "year": days.dt.year,
        "month": days.dt.month, "year_month": days.dt.strftime("%Y-%m")})

    # urutan penting: dimensi dulu, baru fakta
    return {
        "dim_date": dim_date, "dim_region": dim_region, "dim_seller": dim_seller,
        "dim_customer": dim_customer, "fact_orders": fact_orders,
        "fact_reviews": fact_reviews, "fact_complaints": fact_complaints,
    }
