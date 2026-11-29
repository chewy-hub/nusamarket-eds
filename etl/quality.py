"""DATA QUALITY: ukur aturan yang sama sebelum dan sesudah ETL."""
import pandas as pd

from transform import REGIONS, parse_date


def row(dimension, rule, stage, failed, total):
    pct = 100 * (1 - failed / total) if total else 100.0
    return {"dimension": dimension, "rule": rule, "stage": stage,
            "failed_rows": int(failed), "total_rows": int(total), "pass_pct": round(pct, 2)}


def measure(stage, orders, reviews, sellers, cities):
    done = orders[orders.order_status == "selesai"]
    arrival, shipped = orders.actual_arrival, orders.shipped_date
    if stage == "sebelum":
        arrival, shipped = parse_date(arrival), parse_date(shipped)
        bad_date = (~orders.order_date.str.fullmatch(r"\d{4}-\d{2}-\d{2}")).sum()
    else:
        bad_date = orders.order_date_key.isna().sum()
    blank = lambda s: s.isna() | s.astype(str).str.strip().isin(["", "Tidak diketahui"])

    return [
        row("Completeness", "Order selesai punya tanggal tiba", stage, done.actual_arrival.isna().sum(), len(done)),
        row("Completeness", "Ulasan punya komentar", stage, blank(reviews.comment).sum(), len(reviews)),
        row("Completeness", "Seller punya tier", stage, blank(sellers.tier).sum(), len(sellers)),
        row("Uniqueness", "Order tidak ganda", stage, orders.order_id.duplicated().sum(), len(orders)),
        row("Uniqueness", "Ulasan tidak ganda", stage, reviews.review_id.duplicated().sum(), len(reviews)),
        row("Uniqueness", "Seller tidak ganda", stage, sellers.seller_id.duplicated().sum(), len(sellers)),
        row("Validity", "Skor ulasan 1-5", stage, (~reviews.score.between(1, 5)).sum(), len(reviews)),
        row("Validity", "Tanggal order berformat baku", stage, bad_date, len(orders)),
        row("Consistency", "Tanggal tiba tidak mendahului tanggal kirim", stage, (arrival < shipped).sum(), len(orders)),
        row("Consistency", "Penulisan kota baku", stage, (~cities.isin(list(REGIONS))).sum(), len(cities)),
    ]


def quality_report(raw, clean):
    before = measure("sebelum", raw["orders"], raw["reviews"], raw["sellers"],
                     pd.concat([raw["customers"].city, raw["sellers"].city]))
    region_city = clean["dim_region"].set_index("region_key").city
    after = measure("sesudah", clean["fact_orders"], clean["fact_reviews"], clean["dim_seller"],
                    pd.concat([clean["dim_customer"], clean["dim_seller"]]).region_key.map(region_city))
    return pd.DataFrame(before + after)
