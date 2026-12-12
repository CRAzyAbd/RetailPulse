-- A delivery that contains orders must include every line for those orders.
SELECT order_id FROM stage_orders
WHERE NOT EXISTS (SELECT FROM stage_order_items i WHERE i.order_id = stage_orders.order_id)
UNION ALL
SELECT order_id FROM stage_order_items
WHERE NOT EXISTS (SELECT FROM stage_orders o WHERE o.order_id = stage_order_items.order_id)
UNION ALL
SELECT i.order_id FROM order_items i JOIN stage_orders s USING (order_id)
WHERE NOT EXISTS (
    SELECT FROM stage_order_items n
    WHERE n.order_id = i.order_id AND n.order_item_id = i.order_item_id
)
UNION ALL
SELECT i.order_id FROM stage_order_items i JOIN orders o USING (order_id)
WHERE NOT EXISTS (
    SELECT FROM order_items n
    WHERE n.order_id = i.order_id AND n.order_item_id = i.order_item_id
)
LIMIT 1;
