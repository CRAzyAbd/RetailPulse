-- What is the average value of a completed basket?
-- Compute one total per order before averaging, so each order has equal weight.
-- Output: average_order_value
SELECT ROUND(AVG(order_total), 2) AS average_order_value
FROM (
    SELECT o.order_id, SUM(i.quantity * i.unit_price) AS order_total
    FROM current_orders o JOIN net_items i USING (order_id)
    WHERE o.order_status = 'completed'
    GROUP BY o.order_id
) AS baskets;
