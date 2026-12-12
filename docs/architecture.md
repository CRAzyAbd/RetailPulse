# Batch architecture

```mermaid
flowchart TD
    CSV[CSV delivery] --> Raw[Immutable input copy]
    API[Paginated REST feed] --> JSON[Original JSON pages]
    JSON --> Raw
    Raw --> |Full snapshot| Frame[Pandas validation]
    Frame --> Reject[Rejected CSVs with record numbers]
    Frame --> Clean[Typed records and clean CSVs]
    Clean --> Copy[PostgreSQL COPY]
    Raw --> |Strict incremental feed| Stream[Streaming conversion]
    Stream --> Copy
    Copy --> Temp[Temporary staging tables]
    Temp --> Verify[Key and relationship checks]
    Verify --> Commit[(Business tables and batch ledger)]
    Commit --> Views[Current orders and net units]
    Views --> Export[Read-only SQL exports]
```

## Two delivery modes

A snapshot provides a complete set of related records for that delivery.
Pandas retains the input values for rejected rows while Python converts identifiers,
dates and exact monetary values. A bad line can understate a basket, so the
whole order is quarantined when its ID is known. A delivery with no complete
orders fails. This mode holds the batch in memory.

A delta supplies only new or replayed entities. Streaming conversion feeds
PostgreSQL without building a batch-sized DataFrame. Records can reference
existing parents. Every row must pass. This keeps partial adjustments out of
the ledger and lets PostgreSQL check duplicates across the full delivery.

## Transaction boundary

1. Save raw files, calculate SHA-256 hashes and allocate a unique run directory.
2. Start a transaction, take an advisory lock shared by RetailPulse writers and
   verify the migration history. Missing migrations run in order.
3. Stream values with psycopg COPY into typed temporary tables. Check duplicate
   keys, index the staging keys and collect planner statistics.
4. Compare complete order line sets before insertion. Process parents first.
   Identical records are skipped. Conflicting values, invalid references and
   invalid histories abort the transaction.
5. Commit the batch ledger and business records together. PostgreSQL drops the
   staging tables at transaction end. A retry creates a new ledger entry and
   preserves the original source_run on existing rows.

The advisory lock coordinates application writers only. Restrict other writers
in a shared deployment. The source must remain stable during collection.
Local files cannot participate in the database transaction. If a report write
fails after commit, consult the ledger before retrying.

## Reporting

A run creates `data/raw/<run-id>/` and `data/processed/<run-id>/report.json`.
An early failure may leave only a report or a partial raw folder. The report
distinguishes validated, failed and committed runs. For committed runs,
read = valid + rejected and valid = loaded + unchanged. Duplicate counts
overlap rejections. A failed delta has no committed row counts.

Analytics use a separate read-only, repeatable-read transaction. All exports
see one database snapshot, including previously committed batches. Never
publish an incomplete export directory. See [operations](operations.md).
