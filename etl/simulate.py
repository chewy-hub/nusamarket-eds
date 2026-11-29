"""Simulator order baru, untuk mendemokan near real-time.

Setiap putaran menambah beberapa order selesai ke database sumber dan ulasannya
ke data/raw/reviews_live.json. Tiap putaran mewakili satu hari baru.

  python etl/simulate.py --every 30
"""
import argparse
import json
import random
import time
from datetime import date, timedelta

from sqlalchemy import text

from db import get_engine
from extract import RAW_DIR

LIVE = RAW_DIR / "reviews_live.json"
FIRST_DAY = date(2026, 11, 1)


def tick(engine, n):
    with engine.begin() as conn:
        sellers = [r[0] for r in conn.execute(text("SELECT DISTINCT seller_id FROM source.orders ORDER BY 1"))]
        customers = [r[0] for r in conn.execute(text("SELECT customer_id FROM source.customers ORDER BY 1"))]
        done = conn.execute(text("SELECT COUNT(*) FROM source.orders WHERE order_id LIKE 'LIV%'")).scalar_one()
        today = FIRST_DAY + timedelta(days=done // n)
        reviews = json.loads(LIVE.read_text(encoding="utf-8")) if LIVE.exists() else []

        for i in range(done + 1, done + n + 1):
            order_id = f"LIV{i:07d}"
            late = random.random() < 0.2
            ordered = today - timedelta(days=9 if late else 5)
            estimated = ordered + timedelta(days=6)
            arrival = today
            conn.execute(text("""INSERT INTO source.orders VALUES (:id, :cus, :sel, 'selesai',
                :od, :dl, :sh, :est, :arr)"""), {
                "id": order_id, "cus": random.choice(customers), "sel": random.choice(sellers),
                "od": str(ordered), "dl": str(ordered + timedelta(days=2)),
                "sh": str(ordered + timedelta(days=2)), "est": str(estimated), "arr": str(arrival)})
            conn.execute(text("INSERT INTO source.order_items VALUES (:id, 1, 'Produk Simulasi', 'Simulasi', 1, 75000)"),
                         {"id": order_id})
            score = random.choice([1, 2, 3]) if late else random.choice([4, 5, 5])
            comment = ("Paket telat sampai, lewat dari estimasi" if score <= 2
                       else "Lumayan, sesuai harga" if score == 3 else "Barang bagus dan cepat sampai")
            reviews.append({"order_id": order_id, "score": score, "comment": comment,
                            "review_date": str(today), "review_id": f"RLV{i:07d}"})
        # tulis lewat file sementara agar ETL tidak membaca file setengah jadi
        temp = LIVE.with_suffix(".tmp")
        temp.write_text(json.dumps(reviews, ensure_ascii=False), encoding="utf-8")
        temp.replace(LIVE)
    print(f"{n} order baru untuk tanggal {today}")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--every", type=int, default=30, help="jeda antar putaran (detik)")
    parser.add_argument("--orders", type=int, default=15)
    parser.add_argument("--once", action="store_true")
    args = parser.parse_args()
    engine = get_engine()
    while True:
        tick(engine, args.orders)
        if args.once:
            break
        time.sleep(args.every)


if __name__ == "__main__":
    main()
