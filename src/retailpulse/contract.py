"""Table names and required CSV headers, in dependency order."""

COLUMNS = {
    "customers": ("customer_id", "customer_name", "email", "created_at"),
    "products": ("product_id", "product_name", "category", "unit_price"),
    "orders": ("order_id", "customer_id", "order_date", "order_status"),
    "order_items": ("order_item_id", "order_id", "product_id", "quantity", "unit_price"),
}

# Incremental feeds may also include these append-only history tables.
DELTA_COLUMNS = {
    **COLUMNS,
    "product_changes": (
        "change_id",
        "product_id",
        "effective_date",
        "product_name",
        "category",
        "unit_price",
    ),
    "order_status_events": ("event_id", "order_id", "event_date", "order_status"),
    "refunds": ("refund_id", "order_item_id", "refund_date", "quantity"),
}
