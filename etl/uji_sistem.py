"""Uji sistem: jalankan setelah generator dan ETL.

  python etl/uji_sistem.py
"""
import os

from sqlalchemy import create_engine, text
from sqlalchemy.engine import URL
from sqlalchemy.exc import OperationalError, ProgrammingError

from access import ROLES
from db import get_engine

results = []


def check(name, expected, actual):
    ok = expected == actual
    results.append(ok)
    print(f"[{'LULUS' if ok else 'GAGAL'}] {name}: {actual}")


def role_engine(role, password):
    return create_engine(URL.create(
        "postgresql+psycopg2", username=role, password=password,
        host=os.getenv("DB_HOST", "localhost"), port=int(os.getenv("DB_PORT", "5432")),
        database=os.environ["DB_NAME"]))


def allowed(engine, sql):
    """True kalau perintah diizinkan. Selalu dibatalkan (rollback)."""
    with engine.connect() as conn:
        try:
            conn.execute(text(sql))
            return True
        except ProgrammingError as error:
            if "permission denied" in str(error):
                return False
            raise
        finally:
            conn.rollback()


admin = get_engine()


def value(sql):
    with admin.connect() as conn:
        return conn.execute(text(sql)).scalar()


print("A. Hasil ETL")
for table, expected in [("fact_orders", 12000), ("fact_reviews", 8024), ("dim_seller", 150),
                        ("dim_customer", 3000), ("dim_region", 11)]:
    check(f"jumlah baris {table}", expected, value(f"SELECT COUNT(*) FROM warehouse.{table}"))
check("order_id ganda", 0, value("SELECT COUNT(*) - COUNT(DISTINCT order_id) FROM warehouse.fact_orders"))
check("skor di luar 1-5", 0, value("SELECT COUNT(*) FROM warehouse.fact_reviews WHERE score NOT BETWEEN 1 AND 5"))
check("tiba sebelum kirim", 0, value(
    "SELECT COUNT(*) FROM warehouse.fact_orders WHERE actual_arrival < shipped_date"))
check("kolom data pribadi di warehouse", 0, value(
    "SELECT COUNT(*) FROM information_schema.columns WHERE table_schema = 'warehouse' "
    "AND column_name IN ('customer_name', 'email', 'customer_id')"))

print("\nB. Angka KPI")
check("% terlambat kirim", 14.0, float(value(
    "SELECT ROUND(100 * AVG(is_late_ship::int), 1) FROM warehouse.fact_orders")))
check("% terlambat tiba", 16.8, float(value(
    "SELECT ROUND(100 * AVG(is_late_arrival::int), 1) FROM warehouse.fact_orders")))
for late, expected in [("FALSE", 4.03), ("TRUE", 2.32)]:
    check(f"rata-rata rating, terlambat tiba = {late}", expected, float(value(
        "SELECT ROUND(AVG(r.score), 2) FROM warehouse.fact_reviews r "
        f"JOIN warehouse.fact_orders o USING (order_id) WHERE o.is_late_arrival IS {late}")))

print("\nC. Hak akses baca (daftar = peran yang boleh)")
EXPECTED = {
    "fact_orders": ["manajer_ops", "analis"],
    "v_orders": ["manajer_ops", "tim_cx", "analis"],
    "dim_seller": ["tim_seller", "analis"],
    "v_seller_orders": ["tim_seller", "analis"],
    "fact_reviews": ["tim_cx", "analis"],
    "fact_complaints": ["tim_cx", "analis"],
    "v_complaints": ["tim_cx", "analis"],
    "dim_customer": ["analis"],
    "etl_log": list(ROLES),
    "dq_results": ["analis", "admin_data"],
}
engines = {role: role_engine(role, os.environ[var]) for role, var in ROLES.items()}
for table, roles in EXPECTED.items():
    actual = [r for r in ROLES if allowed(engines[r], f"SELECT 1 FROM warehouse.{table} LIMIT 1")]
    check(table, [r for r in ROLES if r in roles], actual)

print("\nD. Keamanan")
writers = [r for r in ROLES if allowed(engines[r], "DELETE FROM warehouse.fact_complaints")]
check("peran yang bisa menghapus data", [], writers)
sources = [r for r in ROLES if allowed(engines[r], "SELECT 1 FROM source.customers LIMIT 1")]
check("peran yang bisa membaca data sumber", [], sources)
accepted = []
for role in ROLES:
    try:
        with role_engine(role, "password-salah-123").connect():
            accepted.append(role)
    except OperationalError:
        pass
check("peran yang menerima password salah", [], accepted)

print(f"\nTotal: {sum(results)} dari {len(results)} uji lulus")