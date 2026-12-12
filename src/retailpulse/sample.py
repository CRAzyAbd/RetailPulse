"""Generate a repeatable, entirely fictional two-year retail dataset."""
import csv
import logging
from datetime import date, timedelta
from decimal import Decimal
from pathlib import Path
from random import Random

COLUMNS = {
    "customers": ("customer_id", "customer_name", "email", "created_at"),
    "products": ("product_id", "product_name", "category", "unit_price"),
    "orders": ("order_id", "customer_id", "order_date", "order_status"),
    "order_items": ("order_item_id", "order_id", "product_id", "quantity", "unit_price"),
}

CATALOG = [
    ("Home", "Lamp"), ("Kitchen", "Mug"), ("Travel", "Backpack"),
    ("Office", "Notebook"), ("Sports", "Water Bottle"),
]


def generate(folder: Path) -> None:
    rng = Random(42)
    customers = [
        (i, f" Shopper   {i} ", f"USER{i}@example.com", "2023-12-01")
        for i in range(1, 1001)
    ]
    products = []
    for i in range(1, 201):
        category, name = CATALOG[(i - 1) % len(CATALOG)]
        price = Decimal(rng.randint(299, 9999)) / 100
        products.append((i, f"{name} {i}", category, f"{price:.2f}"))

    orders, items = [], []
    for i in range(1, 10001):
        day = date(2024, 1, 1) + timedelta(days=rng.randrange(731))
        status = "cancelled" if i % 20 == 0 else " Completed "
        orders.append((i, rng.randint(1, 1000), day, status))
        for product in rng.sample(products, rng.randint(1, 5)):
            price = Decimal(product[3])
            if i % 7 == 0:
                price = (price * Decimal("0.90")).quantize(Decimal("0.01"))
            items.append((len(items) + 1, i, product[0], rng.randint(1, 4), price))

    # Isolate failures from baseline sales so expected totals are testable.
    customers.extend([customers[0], (1001, "", "missing@example.com", "2024-01-01")])
    products.append((201, "Broken", "Home", "-5.00"))
    orders.extend([
        (10001, 1, "2025-02-30", "completed"),
        (10002, 9999, "2025-02-01", "completed"),
        (10003, 1, "2025-02-02", "completed"),
    ])
    items.extend([
        items[0], (50001, 99999, 1, 1, "5.00"),
        (50002, 10003, 1, -1, "5.00"), (50003, 10003, 201, 1, "1.00"),
        (50004, 10003, 2, 1, "3.00"),
    ])

    folder.mkdir(parents=True, exist_ok=True)
    for table, rows in zip(COLUMNS, (customers, products, orders, items), strict=True):
        path = folder / f"{table}.csv"
        with path.open("x", encoding="utf-8", newline="") as stream:
            writer = csv.writer(stream, lineterminator="\n")
            writer.writerow(COLUMNS[table])
            writer.writerows(rows)
        logging.info("Generated %s rows in %s", len(rows), path)


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO)
    generate(Path("data/sample"))
