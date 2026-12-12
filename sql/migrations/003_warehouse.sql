CREATE SCHEMA warehouse;
CREATE SCHEMA mart;

-- One event per product per effective day. Base catalog rows remain immutable.
CREATE TABLE product_changes (
    change_id bigint PRIMARY KEY CHECK (change_id > 0),
    product_id bigint NOT NULL REFERENCES products,
    effective_date date NOT NULL CHECK (isfinite(effective_date)),
    product_name text NOT NULL CHECK (btrim(product_name) <> ''),
    category text NOT NULL CHECK (btrim(category) <> ''),
    unit_price numeric(12,2) NOT NULL CHECK (unit_price >= 0 AND unit_price <> 'NaN'),
    source_run text NOT NULL REFERENCES batch_runs,
    UNIQUE (product_id, effective_date)
);

-- Positive base keys and negative change keys are disjoint and stable on backfill.
CREATE VIEW warehouse.dim_product AS
WITH versions AS (
    SELECT product_id AS product_key, product_id, product_name, category, unit_price,
           '-infinity'::date AS valid_from
    FROM products
    UNION ALL
    SELECT -change_id, product_id, product_name, category, unit_price, effective_date
    FROM product_changes
)
SELECT *, LEAD(valid_from, 1, 'infinity'::date)
          OVER (PARTITION BY product_id ORDER BY valid_from) AS valid_to
FROM versions;

CREATE VIEW warehouse.dim_customer AS
SELECT customer_id AS customer_key, created_at AS signup_date FROM customers;

CREATE VIEW warehouse.dim_date AS
SELECT day AS date_key, date_trunc('month', day)::date AS month_start,
       extract(quarter FROM day)::int AS quarter_number, extract(year FROM day)::int AS year_number
FROM (SELECT DISTINCT order_date AS day FROM orders) d;

CREATE VIEW warehouse.fact_sales AS
SELECT i.order_item_id AS line_key, i.order_id, o.customer_id AS customer_key,
       o.order_date AS date_key, p.product_key, i.quantity AS net_units,
       i.unit_price AS sale_price, i.quantity * i.unit_price AS net_revenue
FROM current_orders o
JOIN net_items i USING (order_id)
JOIN warehouse.dim_product p ON p.product_id = i.product_id
    AND o.order_date >= p.valid_from AND o.order_date < p.valid_to
WHERE o.order_status = 'completed';

CREATE VIEW mart.monthly_sales AS
SELECT d.month_start, COUNT(DISTINCT f.order_id) AS orders,
       COUNT(DISTINCT f.customer_key) AS buyers, SUM(f.net_units) AS net_units,
       SUM(f.net_revenue) AS net_revenue,
       ROUND(SUM(f.net_revenue) / COUNT(DISTINCT f.order_id), 2) AS average_order_value
FROM warehouse.fact_sales f JOIN warehouse.dim_date d USING (date_key)
GROUP BY d.month_start;

CREATE VIEW mart.category_sales AS
SELECT p.category, SUM(f.net_units) AS net_units, SUM(f.net_revenue) AS net_revenue
FROM warehouse.fact_sales f JOIN warehouse.dim_product p USING (product_key)
GROUP BY p.category;
