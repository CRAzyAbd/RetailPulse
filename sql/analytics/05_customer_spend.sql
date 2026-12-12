-- Which ten customers spent the most?
-- Join shoppers to completed purchases and sum across all lines per shopper.
-- Output: customer_id, customer_name, spending
SELECT c.customer_id, c.customer_name, SUM(i.quantity * i.unit_price) AS spending
FROM customers c JOIN current_orders o USING (customer_id)
JOIN net_items i USING (order_id)
WHERE o.order_status = 'completed'
GROUP BY c.customer_id ORDER BY spending DESC, c.customer_id LIMIT 10;
