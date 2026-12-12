-- UK source prices have more than two decimal places. Keep exact source precision.
CREATE SCHEMA uci;
CREATE TABLE uci.invoice_lines (
    sheet_row integer PRIMARY KEY CHECK (sheet_row > 1),
    invoice_no text NOT NULL,
    stock_code text NOT NULL,
    description text,
    quantity integer NOT NULL,
    invoice_time timestamp NOT NULL,
    unit_price_gbp numeric NOT NULL,
    customer_id bigint,
    country text NOT NULL
);
CREATE TABLE uci.imports (
    sha256 text PRIMARY KEY,
    imported_at timestamptz NOT NULL DEFAULT clock_timestamp(),
    line_count integer NOT NULL
);
CREATE VIEW mart.uk_monthly_activity AS
SELECT date_trunc('month', invoice_time)::date AS month_start,
       COUNT(*) AS line_count,
       COUNT(*) FILTER (WHERE customer_id IS NULL) AS anonymous_lines,
       COUNT(*) FILTER (WHERE invoice_no LIKE 'C%') AS cancellation_lines,
       SUM(quantity * unit_price_gbp) AS signed_value_gbp
FROM uci.invoice_lines GROUP BY 1;
