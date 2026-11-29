-- Hak akses: role mengikuti tabel governance di proposal
CREATE OR REPLACE VIEW warehouse.v_orders AS
SELECT o.order_id, d.full_date, d.year_month, r.province, r.city, s.seller_id,
       o.order_status, o.is_late_ship, o.is_late_arrival, rv.score
FROM warehouse.fact_orders o
JOIN warehouse.dim_date d ON d.date_key = o.order_date_key
JOIN warehouse.dim_region r USING (region_key)
JOIN warehouse.dim_seller s USING (seller_key)
LEFT JOIN warehouse.fact_reviews rv USING (order_id);

CREATE OR REPLACE VIEW warehouse.v_seller_orders AS
SELECT d.full_date, r.province, s.seller_id, s.seller_name, s.tier,
       o.order_status, o.is_late_ship, o.is_late_arrival, o.total_amount, rv.score
FROM warehouse.fact_orders o
JOIN warehouse.dim_date d ON d.date_key = o.order_date_key
JOIN warehouse.dim_region r ON r.region_key = o.region_key
JOIN warehouse.dim_seller s USING (seller_key)
LEFT JOIN warehouse.fact_reviews rv USING (order_id);

CREATE OR REPLACE VIEW warehouse.v_complaints AS
SELECT d.full_date, r.province, s.seller_id, c.review_id, c.category, c.keyword
FROM warehouse.fact_complaints c
JOIN warehouse.fact_reviews rv USING (review_id)
JOIN warehouse.fact_orders o USING (order_id)
JOIN warehouse.dim_date d ON d.date_key = o.order_date_key
JOIN warehouse.dim_region r USING (region_key)
JOIN warehouse.dim_seller s ON s.seller_key = o.seller_key;

REVOKE ALL ON ALL TABLES IN SCHEMA warehouse FROM manajer_ops, tim_seller, tim_cx, analis, admin_data;
GRANT USAGE ON SCHEMA warehouse TO manajer_ops, tim_seller, tim_cx, analis, admin_data;

-- transaksi dan pengiriman: manajer operasional, analis
GRANT SELECT ON warehouse.fact_orders, warehouse.v_orders TO manajer_ops, analis;
-- profil seller: tim seller management, analis
GRANT SELECT ON warehouse.dim_seller, warehouse.v_seller_orders TO tim_seller, analis;
-- ulasan: tim customer experience, analis
GRANT SELECT ON warehouse.fact_reviews, warehouse.fact_complaints, warehouse.v_complaints TO tim_cx, analis;
-- tim CX perlu membandingkan rating dengan keterlambatan, cukup lewat view
GRANT SELECT ON warehouse.v_orders TO tim_cx;
-- dimensi umum
GRANT SELECT ON warehouse.dim_date, warehouse.dim_region, warehouse.dim_customer TO analis;
-- log dan data quality
GRANT SELECT ON warehouse.etl_log TO manajer_ops, tim_seller, tim_cx, analis, admin_data;
GRANT SELECT ON warehouse.dq_results TO analis, admin_data;
