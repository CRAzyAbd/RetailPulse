-- Which sale-date categories earned the most?
-- Match each completed line to its historical product version before aggregation.
-- Output: category, revenue
SELECT category, net_revenue AS revenue FROM mart.category_sales
ORDER BY revenue DESC, category;
