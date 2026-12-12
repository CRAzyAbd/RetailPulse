"""Validate a self-contained batch. Keep source record numbers for auditing."""

from collections import defaultdict
from dataclasses import dataclass, field

import pandas as pd

from .contract import COLUMNS
from .transformation import convert


@dataclass
class CheckedTable:
    rows: dict[int, dict] = field(default_factory=dict)
    errors: dict[int, str] = field(default_factory=dict)
    duplicates: int = 0

    def reject(self, number: int, reason: str) -> None:
        self.rows.pop(number, None)
        self.errors[number] = reason

    def rejected(self, source: pd.DataFrame) -> pd.DataFrame:
        numbers = sorted(self.errors)
        result = source.iloc[[number - 2 for number in numbers]].copy()
        result.insert(0, "record", numbers)
        result["reason"] = [self.errors[n] for n in numbers]
        return result


def check_table(source: pd.DataFrame, key: str) -> CheckedTable:
    table = CheckedTable()
    groups = defaultdict(list)
    for number, original in enumerate(source.to_dict("records"), start=2):
        row, problems = {}, []
        for name, value in original.items():
            try:
                row[name] = convert(name, value)
            except ValueError as exc:
                problems.append(f"{name}: {exc}")
        if key in row:
            groups[row[key]].append(number)
        if problems:
            table.reject(number, " | ".join(problems))
        else:
            table.rows[number] = row

    for numbers in groups.values():
        if len(numbers) == 1:
            continue
        table.duplicates += len(numbers) - 1
        first = table.rows.get(numbers[0])
        if first and all(table.rows.get(n) == first for n in numbers[1:]):
            for n in numbers[1:]:
                table.reject(n, f"duplicate {key}")
        else:
            for n in numbers:
                detail = table.errors.get(n)
                table.reject(n, f"conflicting {key}" + (f" | {detail}" if detail else ""))
    return table


def validate(batch: dict[str, pd.DataFrame]) -> dict[str, CheckedTable]:
    tables = {t: check_table(batch[t], cols[0]) for t, cols in COLUMNS.items()}
    customers = {r["customer_id"] for r in tables["customers"].rows.values()}
    products = {r["product_id"] for r in tables["products"].rows.values()}
    orders, items = tables["orders"], tables["order_items"]
    for n, row in list(orders.rows.items()):
        if row["customer_id"] not in customers:
            orders.reject(n, "unknown customer_id")

    # A single bad line can understate revenue. Quarantine its entire order.
    for n, row in list(items.rows.items()):
        if row["product_id"] not in products:
            items.reject(n, "unknown product_id")
    incomplete = set()
    for n, reason in items.errors.items():
        if reason == "duplicate order_item_id":
            continue
        try:
            incomplete.add(convert("order_id", batch["order_items"]["order_id"].iloc[n - 2]))
        except ValueError:
            continue  # An invalid parent key cannot be attributed to an order.
    with_lines = {row["order_id"] for row in items.rows.values()}
    for n, row in list(orders.rows.items()):
        if row["order_id"] in incomplete:
            orders.reject(n, "order contains invalid lines")
        elif row["order_id"] not in with_lines:
            orders.reject(n, "order has no lines")

    accepted = {row["order_id"] for row in orders.rows.values()}
    for n, row in list(items.rows.items()):
        if row["order_id"] not in accepted:
            items.reject(n, "unknown or rejected order_id")
    return tables
