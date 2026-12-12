-- One ledger record per successful transaction. Existing v1 records predate lineage.
CREATE TABLE batch_runs (
    run_id text PRIMARY KEY,
    recorded_at timestamptz NOT NULL DEFAULT clock_timestamp(),
    mode text NOT NULL CHECK (mode IN ('snapshot', 'delta')),
    file_hashes jsonb NOT NULL,
    inserted jsonb NOT NULL DEFAULT '{}'::jsonb
);

ALTER TABLE customers ADD COLUMN source_run text REFERENCES batch_runs;
ALTER TABLE products ADD COLUMN source_run text REFERENCES batch_runs;
ALTER TABLE orders ADD COLUMN source_run text REFERENCES batch_runs;
ALTER TABLE order_items ADD COLUMN source_run text REFERENCES batch_runs;

CREATE TABLE order_status_events (
    event_id bigint PRIMARY KEY CHECK (event_id > 0),
    order_id bigint NOT NULL REFERENCES orders,
    event_date date NOT NULL,
    order_status text NOT NULL CHECK (order_status IN ('completed', 'cancelled')),
    source_run text NOT NULL REFERENCES batch_runs
);
CREATE INDEX status_order_idx ON order_status_events(order_id, event_date DESC, event_id DESC);

CREATE TABLE refunds (
    refund_id bigint PRIMARY KEY CHECK (refund_id > 0),
    order_item_id bigint NOT NULL REFERENCES order_items,
    refund_date date NOT NULL,
    quantity integer NOT NULL CHECK (quantity > 0),
    source_run text NOT NULL REFERENCES batch_runs
);
CREATE INDEX refund_line_idx ON refunds(order_item_id);

-- Event IDs break ties between changes on the same business day.
CREATE VIEW order_history AS
SELECT order_id, order_date AS event_date, 0::bigint AS event_id, order_status, source_run
FROM orders
UNION ALL
SELECT order_id, event_date, event_id, order_status, source_run
FROM order_status_events;

CREATE VIEW current_orders AS
SELECT o.order_id, o.customer_id, o.order_date,
       COALESCE(e.order_status, o.order_status) AS order_status
FROM orders o
LEFT JOIN (
    SELECT DISTINCT ON (order_id) order_id, order_status
    FROM order_status_events
    ORDER BY order_id, event_date DESC, event_id DESC
) e USING (order_id);

-- Refunds restate the original sale month at the transaction price.
CREATE VIEW net_items AS
SELECT i.order_item_id, i.order_id, i.product_id, i.unit_price,
       i.quantity - COALESCE(r.units, 0) AS quantity
FROM order_items i
LEFT JOIN (
    SELECT order_item_id, SUM(quantity) AS units FROM refunds GROUP BY order_item_id
) r USING (order_item_id);
