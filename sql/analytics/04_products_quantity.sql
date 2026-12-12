-- Which ten products sold the most units?
-- Sum quantities rather than counting lines, since one line can contain many units.
-- Output: product_id, product_name, units
SELECT p.product_id, p.product_name, SUM(i.quantity) AS units
FROM current_orders o JOIN net_items i USING (order_id)
JOIN products p USING (product_id)
WHERE o.order_status = 'completed'
GROUP BY p.product_id ORDER BY units DESC, p.product_id LIMIT 10;
