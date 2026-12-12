-- How much revenue did completed orders generate?
-- Multiply each line's sold quantity by its actual selling price.
-- Output: total_revenue
SELECT COALESCE(SUM(i.quantity * i.unit_price), 0) AS total_revenue
FROM current_orders o JOIN net_items i USING (order_id)
WHERE o.order_status = 'completed';
