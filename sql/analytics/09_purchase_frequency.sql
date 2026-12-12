-- How many completed purchases did each customer make over the full period?
-- Filter in the join so customers without purchases still appear with zero.
-- Output: customer_id, customer_name, purchases
SELECT c.customer_id, c.customer_name, COUNT(o.order_id) AS purchases
FROM customers c LEFT JOIN current_orders o
    ON o.customer_id = c.customer_id AND o.order_status = 'completed'
GROUP BY c.customer_id ORDER BY purchases DESC, c.customer_id;
