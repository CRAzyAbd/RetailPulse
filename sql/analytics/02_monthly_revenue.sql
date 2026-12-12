-- How much did we sell in each active month?
-- Group completed lines by the first calendar day of their month.
-- Output: month, revenue
SELECT date_trunc('month', o.order_date)::date AS month,
       SUM(i.quantity * i.unit_price) AS revenue
FROM current_orders o JOIN net_items i USING (order_id)
WHERE o.order_status = 'completed'
GROUP BY 1 ORDER BY 1;
