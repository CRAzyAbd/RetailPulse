
# RetailPulse — Database Schema

## 1. Overview

This document describes the proposed relational database design for RetailPulse.

The initial database is planned around four primary entities:

1. Customers
2. Orders
3. Products
4. Order Items

**Status:** Proposed schema. Not yet implemented or tested.

## 2. Entity Relationship Diagram

```mermaid
erDiagram
    CUSTOMERS ||--o{ ORDERS : places
    ORDERS ||--|{ ORDER_ITEMS : contains
    PRODUCTS ||--o{ ORDER_ITEMS : appears_in

    CUSTOMERS {
        bigint customer_id PK
        varchar customer_name
        varchar email
        timestamp created_at
    }

    ORDERS {
        bigint order_id PK
        bigint customer_id FK
        timestamp order_date
        varchar order_status
    }

    PRODUCTS {
        bigint product_id PK
        varchar product_name
        varchar category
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

The proposed schema will enforce:

- Unique primary keys.
- Valid foreign key relationships.
- Positive order quantities.
- Non-negative monetary values.
- Required identifiers and order dates.
- Appropriate nullability constraints.

Email uniqueness will depend on the characteristics of the selected dataset.

## 5. Planned Analytical Queries

The database should support questions such as:

1. What is total revenue by month?
2. Which products generate the highest revenue?
3. What is the average order value?
4. Which product categories perform best?
5. Which customers have the highest total spending?
6. How are orders distributed across different statuses?

## 6. Implementation Notes

The final database design will be aligned with the selected dataset.

Source-to-target mappings, constraints, assumptions and data-quality rules will be documented during implementation.
