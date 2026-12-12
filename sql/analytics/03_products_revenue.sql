-- Which ten products generated the most revenue?
-- Aggregate discounted sales per product and break ties by stable ID.
-- Output: product_id, product_name, revenue
SELECT p.product_id, p.product_name, SUM(i.quantity * i.unit_price) AS revenue
FROM current_orders o JOIN net_items i USING (order_id)
JOIN products p USING (product_id)
WHERE o.order_status = 'completed'
GROUP BY p.product_id ORDER BY revenue DESC, p.product_id LIMIT 10;
