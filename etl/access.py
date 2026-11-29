"""Buat akun database per peran, lalu terapkan hak aksesnya."""
import os
from pathlib import Path

from psycopg2 import sql

ACCESS_SQL = Path(__file__).resolve().parents[1] / "sql" / "access.sql"

# akun database -> variabel password di .env
ROLES = {
    "manajer_ops": "PW_MANAJER",
    "tim_seller": "PW_SELLER",
    "tim_cx": "PW_CX",
    "analis": "PW_ANALIS",
    "admin_data": "PW_ADMIN",
}


def apply_access(engine):
    missing = [var for var in ROLES.values() if not os.getenv(var)]
    if missing:
        raise SystemExit(f"Isi dulu di file .env: {', '.join(missing)}")
    conn = engine.raw_connection()
    try:
        with conn.cursor() as cur:
            for role, var in ROLES.items():
                cur.execute("SELECT 1 FROM pg_roles WHERE rolname = %s", (role,))
                action = "ALTER" if cur.fetchone() else "CREATE"
                cur.execute(sql.SQL(action + " ROLE {} LOGIN PASSWORD {}").format(
                    sql.Identifier(role), sql.Literal(os.environ[var])))
            cur.execute(ACCESS_SQL.read_text(encoding="utf-8"))
        conn.commit()
    finally:
        conn.close()
