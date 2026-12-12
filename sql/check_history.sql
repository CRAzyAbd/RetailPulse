-- Verify the entire timeline for affected orders, including late arrivals.
WITH affected AS (
    SELECT order_id FROM stage_order_status_events
    UNION
    SELECT i.order_id FROM stage_refunds r JOIN order_items i USING (order_item_id)
), returns AS (
    SELECT i.order_id, r.order_item_id, r.refund_date, i.quantity AS sold,
           SUM(r.quantity) OVER (PARTITION BY r.order_item_id) AS refunded
    FROM affected JOIN order_items i USING (order_id) JOIN refunds r USING (order_item_id)
)
SELECT order_id, 'status before order' AS reason
FROM stage_order_status_events JOIN orders USING (order_id)
WHERE event_date < order_date
UNION ALL
SELECT order_id, 'refund exceeds sold units' FROM returns WHERE refunded > sold
UNION ALL
SELECT order_id, 'refund outside completed status' FROM returns r
WHERE (
    SELECT h.order_status FROM order_history h
    WHERE h.order_id = r.order_id AND h.event_date <= r.refund_date
    ORDER BY h.event_date DESC, h.event_id DESC LIMIT 1
) IS DISTINCT FROM 'completed'
LIMIT 1;
