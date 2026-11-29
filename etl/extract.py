"""EXTRACT: ambil data mentah dari tiga sumber, apa adanya."""
import json
from pathlib import Path

import pandas as pd

RAW_DIR = Path(__file__).resolve().parents[1] / "data" / "raw"


def extract(engine):
    raw = {name: pd.read_sql(f"SELECT * FROM source.{name}", engine)
           for name in ["customers", "orders", "order_items"]}
    raw["sellers"] = pd.read_csv(RAW_DIR / "sellers.csv", dtype=str)

    reviews = []
    for name in ["reviews.json", "reviews_live.json"]:  # live = dari simulator
        path = RAW_DIR / name
        if path.exists():
            reviews += json.loads(path.read_text(encoding="utf-8"))
    raw["reviews"] = pd.DataFrame(reviews)
    return raw
