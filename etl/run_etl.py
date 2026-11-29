"""Jalankan seluruh pipeline.

  python etl/run_etl.py             sekali jalan
  python etl/run_etl.py --loop 60   diulang tiap 60 detik (near real-time)
"""
import argparse
import time
from datetime import datetime, timezone
from pathlib import Path

from sqlalchemy import text

from db import get_engine
from access import apply_access
from extract import extract
from quality import quality_report
from transform import transform

SCHEMA_SQL = Path(__file__).resolve().parents[1] / "sql" / "warehouse.sql"


def load(engine, clean, report, raw, started):
    # satu transaksi: kalau gagal, data lama tetap utuh
    with engine.begin() as conn:
        conn.exec_driver_sql("TRUNCATE " + ", ".join(f"warehouse.{t}" for t in clean))
        for table, df in clean.items():
            df.to_sql(table, conn, schema="warehouse", if_exists="append", index=False,
                      method="multi", chunksize=1000)
        run_id = conn.execute(text("""
            INSERT INTO warehouse.etl_log (started_at, finished_at, orders_in, orders_out,
                reviews_in, reviews_out, sellers_in, sellers_out)
            VALUES (:started, :finished, :oi, :oo, :ri, :ro, :si, :so) RETURNING run_id"""), {
            "started": started, "finished": datetime.now(timezone.utc),
            "oi": len(raw["orders"]), "oo": len(clean["fact_orders"]),
            "ri": len(raw["reviews"]), "ro": len(clean["fact_reviews"]),
            "si": len(raw["sellers"]), "so": len(clean["dim_seller"]),
        }).scalar_one()
        report.assign(run_id=run_id).to_sql("dq_results", conn, schema="warehouse",
                                            if_exists="append", index=False)
    return run_id


def run_once(engine):
    started = datetime.now(timezone.utc)
    raw = extract(engine)
    clean = transform(raw)
    report = quality_report(raw, clean)
    run_id = load(engine, clean, report, raw, started)
    seconds = (datetime.now(timezone.utc) - started).total_seconds()
    print(f"ETL run #{run_id} selesai dalam {seconds:.1f} detik: "
          f"{len(clean['fact_orders'])} order, {len(clean['fact_reviews'])} ulasan")
    return report


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--loop", type=int, help="ulangi tiap N detik")
    args = parser.parse_args()

    engine = get_engine()
    with engine.begin() as conn:
        conn.exec_driver_sql(SCHEMA_SQL.read_text(encoding="utf-8"))
    apply_access(engine)
    
    report = run_once(engine)
    print("\nLaporan data quality (% lolos):")
    print(report.pivot(index=["dimension", "rule"], columns="stage", values="pass_pct")
          [["sebelum", "sesudah"]].to_string())
    while args.loop:
        time.sleep(args.loop)
        run_once(engine)


if __name__ == "__main__":
    main()
