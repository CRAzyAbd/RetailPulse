"""Table names and required CSV headers, in dependency order."""
COLUMNS = {
    "customers": ("customer_id", "customer_name", "email", "created_at"),
    "products": ("product_id", "product_name", "category", "unit_price"),
    "orders": ("order_id", "customer_id", "order_date", "order_status"),
    "order_items": ("order_item_id", "order_id", "product_id", "quantity", "unit_price"),
}
