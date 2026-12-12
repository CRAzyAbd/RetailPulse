# PostgreSQL model

```mermaid
erDiagram
    CUSTOMERS ||--o{ ORDERS : places
    ORDERS ||--|{ ORDER_ITEMS : contains
    PRODUCTS ||--o{ ORDER_ITEMS : identifies
    ORDERS ||--o{ ORDER_STATUS_EVENTS : changes
    ORDER_ITEMS ||--o{ REFUNDS : returns
    BATCH_RUNS ||--o{ ORDER_STATUS_EVENTS : loads
    BATCH_RUNS ||--o{ REFUNDS : loads
```

| Relation | Grain | Identifier |
|---|---|---|
| customers | One shopper | customer_id |
| products | One catalog product | product_id |
| orders | Original order header and initial status | order_id |
| order_items | One line at the sold unit price | order_item_id |
| order_status_events | One dated status change | event_id |
| refunds | One return against a sold line | refund_id |
| batch_runs | One committed delivery, including replays | run_id |
| schema_migrations | One applied SQL file and checksum | version |

Every ingested table also carries source_run, a reference to its original
batch_runs entry. Records created before the history migration have null
lineage. No artificial history is assigned to those records.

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
  Stable source IDs define identity. Changes to catalog attributes under an
  existing ID require review.

The [order check](../sql/check_orders.sql) enforces full baskets in addition to
foreign keys. The [history check](../sql/check_history.sql) guards cumulative
refunds and validates historical status. Both run inside the loader transaction.

## Schema changes

[001](../sql/migrations/001_retail.sql) establishes the original four relations
and indexes. [002](../sql/migrations/002_history.sql) adds lineage, status and
refund events, and reporting views. Existing RetailPulse v1 installations can
upgrade in place. Back up a persistent database before an upgrade. Append new
files with a zero-padded sequence. Never edit an applied migration. A missing,
reordered or changed version fails the run. Use `python -m retailpulse.migrations`
to apply outstanding changes separately.
