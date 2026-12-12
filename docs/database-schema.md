
# RetailPulse — Database Schema

## 1. Overview

This document describes the relational database design for RetailPulse.

The initial database uses four primary entities:

1. Customers
2. Orders
3. Products
4. Order Items

**Status:** Schema tested on PostgreSQL 16. See [schema.sql](../sql/schema.sql).

## 2. Entity Relationship Diagram

```mermaid
erDiagram
    CUSTOMERS ||--o{ ORDERS : places
    ORDERS ||--|{ ORDER_ITEMS : contains
    PRODUCTS ||--o{ ORDER_ITEMS : appears_in

    CUSTOMERS {
        bigint customer_id PK
        text customer_name
        text email
        date created_at
    }

    ORDERS {
        bigint order_id PK
        bigint customer_id FK
        date order_date
        text order_status
    }

    PRODUCTS {
        bigint product_id PK
        text product_name
        text category
        numeric unit_price
    }

    ORDER_ITEMS {
        bigint order_item_id PK
        bigint order_id FK
        bigint product_id FK
        integer quantity
        numeric unit_price
    }
```

## 3. Table Responsibilities

### Customers
Stores customer information and customer identifiers.

### Orders
Stores order information and links each order to a customer.

### Products
Stores product details, categories and reference prices.

### Order Items
Stores the products, quantities and transaction-time prices associated with each order.

## 4. Data Integrity Rules

The proposed schema enforces:

- Unique primary keys.
- Valid foreign key relationships.
- Positive order quantities.
- Non-negative monetary values.
- Required identifiers and order dates.
- Appropriate nullability constraints.

Email can be shared. Primary keys enforce unique source identities. The pipeline checks for at least one line per order. A foreign key alone only checks the other direction.

## 5. Analytical Queries

The database supports questions such as:

1. What is total revenue by month?
2. Which products generate the highest revenue?
3. What is the average order value?
4. Which product categories perform best?
5. Which customers have the highest total spending?
6. How are orders distributed across different statuses?

## 6. Implementation Notes

The [CSV mapping and acceptance rules](data-dictionary.md) document every field.
Monetary amounts use NUMERIC(12,2). Product price is a catalog reference, while
line price captures the sale after discounts. Keep historical totals independent
of catalog prices. Foreign keys prevent orphan rows. Separate indexes support
joins by customer, order and product and filtering by order date.

## Loading policy

Use a dedicated empty database on first run. The loader creates absent objects,
without migrating existing definitions. It takes a PostgreSQL transaction-level
advisory lock to serialize cooperating runs. It compares up to 1,000 incoming
keys at a time using SQLAlchemy Core. New rows are appended, exact matches are
skipped and conflicting values or a changed set of lines for a stored order
abort the entire transaction. Omitted orders remain in the database. This assumes
immutable snapshots with stable identifiers. Corrections need separate review.
