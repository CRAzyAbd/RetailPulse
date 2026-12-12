-- Which categories earned the most?
-- Assign each completed line to its product category before adding sales.
-- Output: category, revenue
SELECT p.category, SUM(i.quantity * i.unit_price) AS revenue
FROM current_orders o JOIN net_items i USING (order_id)
JOIN products p USING (product_id)
WHERE o.order_status = 'completed'
GROUP BY p.category ORDER BY revenue DESC, p.category;
