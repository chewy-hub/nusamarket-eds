-- Gudang data NusaMarket (star schema)
CREATE SCHEMA IF NOT EXISTS warehouse;

CREATE TABLE IF NOT EXISTS warehouse.dim_date (
    date_key INT PRIMARY KEY,
    full_date DATE NOT NULL,
    year INT NOT NULL,
    month INT NOT NULL,
    year_month TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS warehouse.dim_region (
    region_key INT PRIMARY KEY,
    city TEXT NOT NULL,
    province TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS warehouse.dim_seller (
    seller_key INT PRIMARY KEY,
    seller_id TEXT NOT NULL UNIQUE,
    seller_name TEXT NOT NULL,
    region_key INT NOT NULL REFERENCES warehouse.dim_region,
    main_category TEXT NOT NULL,
    tier TEXT NOT NULL,
    join_date DATE
);
-- pelanggan dianonimkan: tanpa nama, email, dan ID asli
CREATE TABLE IF NOT EXISTS warehouse.dim_customer (
    customer_key TEXT PRIMARY KEY,
    region_key INT NOT NULL REFERENCES warehouse.dim_region
);
CREATE TABLE IF NOT EXISTS warehouse.fact_orders (
    order_id TEXT PRIMARY KEY,
    seller_key INT NOT NULL REFERENCES warehouse.dim_seller,
    customer_key TEXT NOT NULL REFERENCES warehouse.dim_customer,
    region_key INT NOT NULL REFERENCES warehouse.dim_region,  -- wilayah tujuan
    order_date_key INT NOT NULL REFERENCES warehouse.dim_date,
    order_status TEXT NOT NULL,
    ship_deadline DATE NOT NULL,
    shipped_date DATE,
    estimated_arrival DATE NOT NULL,
    actual_arrival DATE,
    is_late_ship BOOLEAN,
    is_late_arrival BOOLEAN,
    days_late_ship INT,
    days_late_arrival INT,
    item_count INT NOT NULL,
    total_amount BIGINT NOT NULL,
    dq_flag TEXT
);
CREATE TABLE IF NOT EXISTS warehouse.fact_reviews (
    review_id TEXT PRIMARY KEY,
    order_id TEXT NOT NULL REFERENCES warehouse.fact_orders,
    seller_key INT NOT NULL REFERENCES warehouse.dim_seller,
    review_date_key INT NOT NULL REFERENCES warehouse.dim_date,
    score INT NOT NULL CHECK (score BETWEEN 1 AND 5),
    comment TEXT
);
-- kata kunci keluhan dari ulasan skor 1-2
CREATE TABLE IF NOT EXISTS warehouse.fact_complaints (
    review_id TEXT NOT NULL REFERENCES warehouse.fact_reviews,
    category TEXT NOT NULL,
    keyword TEXT NOT NULL
);
-- riwayat, tidak dikosongkan saat ETL diulang
CREATE TABLE IF NOT EXISTS warehouse.etl_log (
    run_id SERIAL PRIMARY KEY,
    started_at TIMESTAMPTZ NOT NULL,
    finished_at TIMESTAMPTZ NOT NULL,
    orders_in INT, orders_out INT,
    reviews_in INT, reviews_out INT,
    sellers_in INT, sellers_out INT
);
CREATE TABLE IF NOT EXISTS warehouse.dq_results (
    run_id INT NOT NULL REFERENCES warehouse.etl_log,
    dimension TEXT NOT NULL,
    rule TEXT NOT NULL,
    stage TEXT NOT NULL,   -- sebelum / sesudah
    failed_rows INT NOT NULL,
    total_rows INT NOT NULL,
    pass_pct NUMERIC(5,2) NOT NULL
);
