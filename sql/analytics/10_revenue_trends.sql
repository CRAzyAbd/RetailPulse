-- How did revenue change from the previous calendar month?
-- Fill missing months with zero, then lag. Growth is undefined after zero sales.
-- Output: month, revenue, prior_revenue, change_usd, growth_pct
WITH monthly AS (
    SELECT date_trunc('month', o.order_date)::date AS month,
           SUM(i.quantity * i.unit_price) AS revenue
    FROM current_orders o JOIN net_items i USING (order_id)
    WHERE o.order_status = 'completed'
    GROUP BY 1
), calendar AS (
    SELECT generate_series(MIN(month), MAX(month), interval '1 month')::date AS month
    FROM monthly
), trend AS (
    SELECT month, COALESCE(revenue, 0) AS revenue,
           LAG(COALESCE(revenue, 0)) OVER (ORDER BY month) AS prior_revenue
    FROM calendar LEFT JOIN monthly USING (month)
)
SELECT month, revenue, prior_revenue, revenue - prior_revenue AS change_usd,
       ROUND(100 * (revenue - prior_revenue) / NULLIF(prior_revenue, 0), 2) AS growth_pct
FROM trend ORDER BY month;
