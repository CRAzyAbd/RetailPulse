-- How many orders were completed in each active month?
-- Count headers directly to avoid counting an order once per line.
-- Output: month, order_count
SELECT date_trunc('month', order_date)::date AS month, COUNT(*) AS order_count
FROM current_orders WHERE order_status = 'completed'
GROUP BY 1 ORDER BY 1;
