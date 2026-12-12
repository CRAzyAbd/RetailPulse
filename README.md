# RetailPulse

[![CI](https://github.com/CRAzyAbd/RetailPulse/actions/workflows/ci.yml/badge.svg)](https://github.com/CRAzyAbd/RetailPulse/actions/workflows/ci.yml)
[![Daily retail batch](https://github.com/CRAzyAbd/RetailPulse/actions/workflows/sales.yml/badge.svg)](https://github.com/CRAzyAbd/RetailPulse/actions/workflows/sales.yml)

RetailPulse ingests retail sales from CSV and REST, validates complete baskets
and reconciles PostgreSQL reports against source transactions. A sales star
tracks refunds, cancellations and historical product categories. A separate
import processes 541,909 real UK invoice lines from UCI Online Retail.

**Python · Pandas · SQLAlchemy · psycopg · PostgreSQL 16 · Docker Compose · GitHub Actions**

[Architecture](docs/architecture.md) · [Data contract](docs/data-dictionary.md) ·
[REST API](docs/rest-api.md) · [Database model](docs/database-schema.md) ·
[Operations](docs/operations.md) · [Release audit](docs/audit.md)

## Run the demo

Requires Git, Python 3.11–3.13 and a running local Docker engine with Compose
v2 supporting `--wait`. On macOS, start Docker Desktop first.

```bash
git clone https://github.com/CRAzyAbd/RetailPulse.git
cd RetailPulse
./scripts/demo.sh
.venv/bin/python scripts/verify_demo.py
```

The script creates a virtual environment, generates a local database password,
starts PostgreSQL and loads a deterministic synthetic dataset. It exports ten
SQL reports to `data/processed/analytics-*/`. Rerun the script to check
idempotency. Use `docker compose down` to stop the database and keep its volume.
If needed, select a Python interpreter with `PYTHON=python3.12 ./scripts/demo.sh`
on first setup.

## Pipeline

```mermaid
flowchart TB
  A[CSV snapshots] --> D[Quality checks]
  B[REST pages] --> D
  C[Incremental feeds] --> E[PostgreSQL COPY]
  D --> E
  D --> Q[Quarantine]
  E --> F[(Orders and event history)]
  F --> G[Sales star · USD]
  G --> H[Monthly and category marts]
  I[UCI Online Retail] --> J[(UK invoice lines · GBP)]
  J --> K[UK monthly activity]
  classDef input fill:#edf4ff,stroke:#5883ba,color:#123560
  classDef store fill:#123560,stroke:#123560,color:#ffffff
  classDef report fill:#dcf6ee,stroke:#269776,color:#134536
  class A,B,C,I input
  class F,J store
  class H,K report
  style Q fill:#fff3dc,stroke:#c48625,color:#6b4408
```

| Mode | Input | Failure policy |
|---|---|---|
| Snapshot | Four related files or equivalent JSON | Report rejected rows, preserve complete orders |
| Delta | New entities, complete baskets, status events or refunds | Roll back the full delivery on any invalid record |

Each successful transaction records file hashes and insert counts in
`batch_runs`. Existing keys must match stored values. Replayed records retain
their original lineage. Status changes, returns and Type 2 product versions use separate event IDs.
The [SQL checks](sql) also protect against incomplete baskets and excess refunds.

## Real retail dataset

[UCI Online Retail](docs/online-retail.md) is optional. After setup, load the
checksum-verified workbook and query the GBP mart.

```bash
.venv/bin/python -m retailpulse.uci
docker compose exec -T db psql -U retailpulse -d retailpulse \
  -c 'SELECT * FROM mart.uk_monthly_activity ORDER BY month_start'
```

The UK mart retains credits and unidentified customers. The fixed sample below
is independent and uses USD. Both imports can coexist in the same database.

## Verified sample results

The 2024–25 demo contains fictional US-dollar sales. Of 41,019 input records,
41,008 were accepted and 11 rejected, including two duplicates. Replaying the
same delivery inserted zero business records.

| Metric | Result |
|---|---:|
| Completed orders | 9,500 |
| Cancelled orders excluded | 500 |
| Net revenue | $3,451,974.87 |
| Average completed basket | $363.37 |
| Highest revenue category | Office · $757,003.17 |
| Highest revenue product | Lamp 51 · $39,070.92 |
| Highest unit volume | Mug 7 · 465 units |

The [ten queries](sql/analytics) report revenue, product and customer rankings,
order frequency, category mix and monthly trends. They use transaction prices
and restate the original sale month for returned units. For example, this
query returns **3451974.87** on the base demo.

```sql
SELECT COALESCE(SUM(i.quantity * i.unit_price), 0) AS total_revenue
FROM current_orders o JOIN net_items i USING (order_id)
WHERE o.order_status = 'completed';
```

[Daily GitHub runs](https://github.com/CRAzyAbd/RetailPulse/actions/workflows/sales.yml)
publish the synthetic SQL exports and run reports for 14 days. The hosted job
uses a fresh database on every execution. [Reference results](tests/fixtures)
are versioned for regression checks.

## Commands

Run from the repository root after setup. Replace the example input path
or endpoint with a delivery that follows the [contract](docs/data-dictionary.md).

```bash
source .venv/bin/activate
python -m retailpulse --source data/sample --validate-only
python -m retailpulse --source /path/to/delivery --delta
python -m retailpulse --api-url "$FEED_URL" --validate-only
python -m retailpulse.analytics
python -m retailpulse.quality
```

## Verification and scale

```bash
source .venv/bin/activate
python -m pytest -q tests/unit
python -m pytest -q tests/integration
python -m pytest -q -s tests/integration/scale.py
```

Integration tests use disposable containers and independent credentials.
They cover migration upgrades, rollback, late events, over-refunds, duplicate
deliveries and reconciliation of PostgreSQL results against Python Decimal totals.

The opt-in [scale test](tests/integration/scale.py) streams 100,000 orders
and 1,000,000 lines for one shopper and one product. In one Linux run with
Python 3.12 and PostgreSQL 16, the initial load inserted 1,100,002 records
in 76.01 seconds. Replay took 24.15 seconds and inserted zero. Peak Python
process memory was 98.8 MiB, excluding PostgreSQL and Docker. Timings exclude
data generation and container startup and will vary by machine.

## Scope

The snapshot path holds the batch in memory. Use strict deltas for large
deliveries. The sales model uses USD and unit-based refunds. The UCI source stays in GBP. It does
not calculate taxes, shipping or margins. This repository includes a hosted
synthetic batch and a persistent local deployment. Backup, retention and
access controls for real customer data remain deployment responsibilities.
