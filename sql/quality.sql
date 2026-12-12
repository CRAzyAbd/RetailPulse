-- Zero rows means all invariants hold. Compare source arithmetic to the star.
WITH source_totals AS (
    SELECT count(*) AS lines, sum(i.quantity * i.unit_price) AS revenue
    FROM current_orders o JOIN order_items i USING (order_id)
    WHERE o.order_status = 'completed'
), returned AS (
    SELECT coalesce(sum(r.quantity * i.unit_price), 0) AS amount
    FROM refunds r JOIN order_items i USING (order_item_id)
    JOIN current_orders o USING (order_id) WHERE o.order_status = 'completed'
), facts AS (
    SELECT count(*) AS lines, count(DISTINCT line_key) AS unique_lines,
           sum(net_revenue) AS revenue, min(net_units) AS minimum
    FROM warehouse.fact_sales
)
SELECT 'missing_or_duplicate_facts' AS violation FROM facts f, source_totals s
WHERE f.lines <> s.lines OR f.lines <> f.unique_lines
UNION ALL
SELECT 'revenue_mismatch' FROM facts f, source_totals s, returned r
WHERE coalesce(f.revenue, 0) <> coalesce(s.revenue, 0) - r.amount
UNION ALL
SELECT 'negative_net_quantity' FROM facts WHERE minimum < 0
UNION ALL
SELECT 'empty_order' WHERE EXISTS (
    SELECT FROM orders o WHERE NOT EXISTS (SELECT FROM order_items i WHERE i.order_id=o.order_id)
)
UNION ALL
SELECT 'invalid_product_window' WHERE EXISTS (
    SELECT FROM warehouse.dim_product WHERE valid_to <= valid_from
);
