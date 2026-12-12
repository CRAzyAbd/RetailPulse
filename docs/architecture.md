
# RetailPulse — System Architecture

## 1. Overview

RetailPulse is designed as a modular batch data pipeline that transforms raw retail data into structured and analysis-ready information.

The architecture separates ingestion, transformation, validation, database storage and analytical querying into independent stages.

**Status:** Implemented as a Python batch command with PostgreSQL 16.

## 2. High-Level Architecture

```mermaid
flowchart LR
    A[Four source CSVs] --> B[Ingestion Layer]
    B --> C[Raw Data Layer]
    C --> D[Field checks]
    D --> E[Normalization and relationship checks]
    E --> F[PostgreSQL]
    F --> G[SQL Analytics]
    E --> H[Clean and rejected CSVs]
    E --> I[JSON run report]
    G --> J[CSV exports]
```

## 3. Architecture Components

| Component | Responsibility |
|---|---|
| Data Sources | Provide retail records through four CSV files |
| Ingestion Layer | Check file presence and parse the snapshot |
| Raw Data Layer | Copy source bytes before parsing |
| Validation Layer | Check missing values, duplicates and invalid records |
| Transformation Layer | Clean, standardize and transform records |
| Database Layer | Store structured data in PostgreSQL |
| Analytics Layer | Execute SQL queries for business insights |

## 4. Processing Workflow

### Stage 1: Data Ingestion
- Locate a complete batch in one folder.
- Capture ingestion metadata.
- Preserve raw input data.

### Stage 2: Data Validation
- Check required columns.
- Reject missing required values during conversion.
- Detect duplicate records.
- Validate data types and identifiers.

### Stage 3: Data Transformation
- Standardize field formats.
- Parse calendar dates and convert prices to Decimal.
- Clean inconsistent values.
- Resolve references against accepted parents and quarantine incomplete orders.

### Stage 4: Database Loading
- Connect to PostgreSQL.
- Load records into relational tables.
- Maintain primary and foreign key relationships.
- Handle duplicate or previously loaded records.

### Stage 5: Analytical Processing
- Execute SQL queries.
- Generate sales and revenue summaries.
- Analyze product and customer performance.

## 5. Reliability Considerations

The implementation uses

- Python logging plus a JSON report per run.
- Exception handling.
- Database transactions.
- Environment-based configuration.
- Repeatable pipeline execution.
- Automated validation tests.

## 6. Future Extensions

Potential extensions include:

- Incremental data loading.
- An optional REST source adapter.
- Explicit migrations for future schema changes.
- Pipeline orchestration.
- Monitoring and performance optimization.

## 7. Failure boundaries

Each attempt creates a new output folder. The run report distinguishes validated,
committed and failed runs. Read it before consuming files. A malformed file stops
the batch, while bad records in parseable files are reported individually. No
complete orders means no load. Output files and the database cannot commit
atomically together. If a report write fails after commit, repeat the same batch
and verify the unchanged counts. See [loading policy](database-schema.md).

SQL exports use a separate read-only repeatable-read transaction. Every query
sees the same committed database state. Discard a partial export if its command
fails. Reports describe one input batch, while analytics cover the full database.
