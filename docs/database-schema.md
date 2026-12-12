# PostgreSQL model

```mermaid
erDiagram
    CUSTOMERS ||--o{ ORDERS : places
    ORDERS ||--|{ ORDER_ITEMS : contains
    PRODUCTS ||--o{ ORDER_ITEMS : identifies
    PRODUCTS ||--o{ PRODUCT_CHANGES : versions
    ORDERS ||--o{ ORDER_STATUS_EVENTS : changes
    ORDER_ITEMS ||--o{ REFUNDS : returns
    CUSTOMERS {
        bigint customer_id PK
        date created_at
    }
    ORDERS {
        bigint order_id PK
        bigint customer_id FK
        date order_date
        text order_status
    }
    ORDER_ITEMS {
        bigint order_item_id PK
        bigint order_id FK
        bigint product_id FK
        int quantity
        numeric unit_price
    }
    PRODUCTS {
        bigint product_id PK
        text category
        numeric unit_price
    }
    PRODUCT_CHANGES {
        bigint change_id PK
        bigint product_id FK
        date effective_date
    }
    ORDER_STATUS_EVENTS {
        bigint event_id PK
        bigint order_id FK
        date event_date
        text order_status
    }
    REFUNDS {
        bigint refund_id PK
        bigint order_item_id FK
        date refund_date
        int quantity
    }
```

| Relation | Grain | Identifier |
|---|---|---|
| customers | One shopper | customer_id |
| products | One catalog product | product_id |
| orders | Original order header and initial status | order_id |
| order_items | One line at the sold unit price | order_item_id |
| product_changes | One dated catalog version per product per day | change_id |
| order_status_events | One dated status change | event_id |
| refunds | One return against a sold line | refund_id |
| batch_runs | One committed delivery, including replays | run_id |
| schema_migrations | One applied SQL file and checksum | version |

Each operational business table also carries source_run, a reference to its original
batch_runs entry. Records created before the history migration have null
lineage. No artificial history is assigned to those records.

## Sales star

```mermaid
erDiagram
    DIM_CUSTOMER ||--o{ FACT_SALES : shopper
    DIM_PRODUCT ||--o{ FACT_SALES : version
    DIM_DATE ||--o{ FACT_SALES : sold
    FACT_SALES {
        bigint line_key PK
        bigint order_id
        bigint customer_key FK
        bigint product_key FK
        date date_key FK
        bigint net_units
        numeric sale_price
        numeric net_revenue
    }
    DIM_PRODUCT {
        bigint product_key PK
        bigint product_id
        text category
        date valid_from
        date valid_to
    }
    DIM_CUSTOMER {
        bigint customer_key PK
        date signup_date
    }
    DIM_DATE {
        date date_key PK
        date month_start
        int quarter_number
        int year_number
    }
```

The warehouse is a logical star implemented as views. Keys above describe the
joins. Physical constraints live on the source tables. One fact corresponds to
one completed line. Customer dimensions omit contact details. The date
dimension contains observed order dates.

**Product SCD Type 2.** Original catalog IDs are positive dimension keys.
Each later version uses its negated change ID, giving disjoint stable keys
even when versions arrive out of order. The valid interval includes its
start and excludes its end. LEAD derives the next boundary. The original
version applies before the earliest event. A backfill reclassifies only the
affected sale dates. Sale price always comes from the original line.

**Marts.** The monthly mart counts distinct buyers and orders. The category mart
groups by sale-date category. The original top-product reports retain base
product identifiers and labels. The independent UK mart uses signed GBP invoice
values and never joins the USD facts.

## Analytical semantics

- **order_history** combines the initial state (event ID zero) with all changes.
  Sort by event_date and event_id for a deterministic timeline.
- **current_orders** resolves the latest change. Only completed orders contribute
  to sales, purchase frequency and basket counts.
- **net_items** subtracts refunded units at the original NUMERIC(12,2) line price.
  Refunds restate the purchase month. A fully returned completed basket contributes
  zero revenue and still counts as a purchase. A cancelled basket contributes
  neither revenue nor a purchase.
- Each customer can share an email. Each product can appear on several order lines.
  Stable source IDs define identity. Submit catalog changes as product_changes
  events. Direct updates under an existing ID are rejected.

The [order check](../sql/check_orders.sql) enforces full baskets in addition to
foreign keys. The [history check](../sql/check_history.sql) guards cumulative
refunds and validates historical status. Both run inside the loader transaction.

## Schema changes

[001](../sql/migrations/001_retail.sql) establishes the original four relations
and indexes. [002](../sql/migrations/002_history.sql) adds lineage, status and
refund events, and reporting views. [003](../sql/migrations/003_warehouse.sql) adds the star,
[004](../sql/migrations/004_online_retail.sql) isolates UK invoices, and
[005](../sql/migrations/005_invoice_time.sql) indexes their timestamps. Existing RetailPulse v1 installations can
upgrade in place. Back up a persistent database before an upgrade. Append new
files with a zero-padded sequence. Never edit an applied migration. A missing,
reordered or changed version fails the run. Use `python -m retailpulse.migrations`
to apply outstanding changes separately.
