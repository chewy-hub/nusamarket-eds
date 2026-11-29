"""Koneksi PostgreSQL dari variabel lingkungan."""
import os

from sqlalchemy import create_engine
from sqlalchemy.engine import URL


def get_engine():
    return create_engine(URL.create(
        "postgresql+psycopg2",
        username=os.environ["DB_USER"],
        password=os.environ["DB_PASSWORD"],
        host=os.getenv("DB_HOST", "localhost"),
        port=int(os.getenv("DB_PORT", "5432")),
        database=os.environ["DB_NAME"],
    ))
