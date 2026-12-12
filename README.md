# RetailPulse

**End-to-end retail data engineering pipeline** · Python · Pandas · SQLAlchemy · PostgreSQL

A retailer receives four CSVs with duplicate identifiers, inconsistent formatting
and broken references. How can an analyst trust a sales total after the same file
is delivered twice? RetailPulse preserves each batch, explains rejected records,
loads complete orders in a transaction and reconciles SQL results with the CSVs.

[Architecture](docs/architecture.md) · [Schema](docs/database-schema.md) ·
[Source contract](docs/data-dictionary.md) · [Learning guide](docs/learning-guide.md) ·
[Example exports](docs/examples)

## Results from the synthetic demo

| Metric | PostgreSQL result |
|---|---:|
| Completed orders | 9,500 |
| Cancelled orders excluded from sales | 500 |
| Revenue | $3,451,974.87 |
| Average completed order | $363.37 |
| Highest revenue category | Office · $757,003.17 |
| Highest revenue product | Lamp 51 · $39,070.92 |
| Most units sold | Mug 7 · 465 units |

Volume and revenue leaders differ. Using only unit rankings would miss the
top revenue product. These results describe fictional 2024–25 purchases.
They do not measure a real retailer or establish profitability.

## Quick start on macOS or Linux

Requires Git, Python 3.11–3.13 (tested with 3.12), and a running local Docker
Engine with Compose v2 supporting `--wait`. On a Mac, open Docker Desktop first.
Check `python3 --version` and `docker compose version`. Internet access is needed
for the initial Python packages and Docker image.

```bash
git clone --branch feature/retailpulse-pipeline https://github.com/CRAzyAbd/RetailPulse.git
cd RetailPulse
./scripts/demo.sh
```

If your Mac uses a different default Python, use
`PYTHON=python3.12 ./scripts/demo.sh` on first setup. From an extracted source
ZIP, enter the extracted folder and run `bash scripts/demo.sh`.

The script creates a local environment, installs pinned direct dependencies,
generates a private random password in .env and creates sample CSVs if absent.
It waits for PostgreSQL, runs the pipeline and exports all ten queries.
A second invocation reuses the existing database and inputs. It does not sync
files with GitHub. In an existing clean Git checkout, use `git fetch origin`,
`git switch feature/retailpulse-pipeline` and `git pull --ff-only` to follow updates.

## Architecture

```mermaid
flowchart LR
    A[Four source CSVs] --> B[Raw snapshot]
    B --> C[CSV structure checks]
    C --> D[Normalize and validate]
    D --> E[Clean records]
    D --> F[Rejected rows and reasons]
    E --> G[(PostgreSQL)]
    G --> H[SQL analytics]
    H --> I[CSV exports]
    D --> J[JSON report]
    G --> J
```

Customers place orders. Each order contains one or more lines that reference
products. Each line keeps its transaction price so discounts are preserved.
The loader compares source keys and values before inserting. An identical row
is skipped. A changed stored record or line set aborts the transaction.
Missing records are never deleted. See [the table definitions](sql/schema.sql).

To verify the demo locally, run `.venv/bin/python scripts/verify_demo.py`.
This checks the latest saved counts, raw copies and exports without changing the database.
See [the reproducibility checklist](docs/learning-guide.md#12-reproduce-and-verify).

## Run individual steps

Run all commands from the repository root. For a manual installation on a
fresh checkout, use the following commands instead of the demo script.

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -e .
cp -n .env.example .env
# Set POSTGRES_PASSWORD in .env to a unique random value before continuing.
python -m retailpulse.sample
python -m retailpulse --validate-only
docker compose up -d --wait
python -m retailpulse
python -m retailpulse.analytics
```

After the quick start, activate the environment with `source .venv/bin/activate`.
To inspect your own complete batch before loading, run
`python -m retailpulse --source /path/to/csvs --validate-only`. Omit the last
flag to load into a dedicated database after review. Keep sample and real
batches in separate databases. The generator refuses to overwrite files.

| Setting | Default or purpose |
|---|---|
| POSTGRES_HOST | 127.0.0.1, loopback only for the demo |
| POSTGRES_PORT | 55432 on host, mapped to 5432 in Docker |
| POSTGRES_USER, POSTGRES_DB | retailpulse |
| POSTGRES_PASSWORD | Required, stored locally, never committed |

Shell variables override .env. Use a fresh shell without conflicting PostgreSQL
variables. Run `docker compose ps` to check health, `docker compose logs db` to
diagnose startup, and `docker compose down` to stop. Restart with
`docker compose up -d --wait`. The named volume keeps your data. Changing .env
does not rotate an existing database password. If the port is busy, change
POSTGRES_PORT before startup. Keep the same Compose project name between runs.

## Quality report

| Table | Read | Valid | Rejected | Duplicate keys beyond first |
|---|---:|---:|---:|---:|
| Customers | 1,002 | 1,000 | 2 | 1 |
| Products | 201 | 200 | 1 | 0 |
| Orders | 10,003 | 10,000 | 3 | 0 |
| Order items | 29,813 | 29,808 | 5 | 1 |
| **Total** | **41,019** | **41,008** | **11** | **2** |

Duplicate counts overlap rejections. Compare the [first load](docs/examples/first-load.json)
with the [retry](docs/examples/retry.json). The first inserted 41,008 records,
the retry inserted zero. Inspect the logged run folder for report.json and
the four `*_rejected.csv` files with source record numbers and reasons. A
failed run returns a nonzero exit code. Raw and processed folders may contain
contact data. Keep them private, and treat untrusted CSV cells as text when
opening in spreadsheet software.

## SQL analytics

Each [query](sql/analytics) documents its question, calculation and columns.
For example, compute completed revenue with the actual item prices.

```sql
SELECT COALESCE(SUM(i.quantity * i.unit_price), 0) AS total_revenue
FROM orders o JOIN order_items i USING (order_id)
WHERE o.order_status = 'completed';
```

```bash
docker compose exec -T db psql -U retailpulse -d retailpulse < sql/analytics/01_total_revenue.sql
```

```text
 total_revenue
---------------
    3451974.87
(1 row)
```

The complete set covers total and monthly revenue, top products by revenue
and units, top spenders, average order value, monthly orders, category revenue,
purchase frequency and month-over-month growth. For the trend query, months
between the first and last sale without activity count as zero. Growth after
zero is undefined. [View the sample outputs](docs/examples).

## Tests

```bash
source .venv/bin/activate
python -m pytest -q tests/unit
python -m pytest -q tests/integration
python -m pytest -q
```

The last command runs both groups. Integration tests use disposable local Docker
containers with random passwords and ports, isolated from your .env database.
Tests check rejected rows, transaction rollback, reruns, edge cases and all ten
query outputs against both saved examples and independent aggregate checks.

## Repository structure

```text
src/retailpulse/    configuration, sample generator, CSV ingestion, conversion,
                   validation, transactional loading, pipeline and SQL exporter
sql/               schema.sql and analytics/*.sql
tests/             unit/ and integration/
scripts/           local demo setup and verification
docs/              architecture, schema, data dictionary, examples and labs
data/              generated locally and ignored by Git
  sample/          four deterministic CSV files
  raw/<run-id>/    original bytes for that run
  processed/       per-run CSVs, JSON reports and analytics exports
```

## Limitations and improvements

This educational pipeline processes a self-contained batch in memory. It assumes
stable IDs, one currency, immutable orders, no taxes, refunds or shipping, and
no concurrent edits to input files. The local Compose role initializes the
database and is intended only for development. Storage grows with each snapshot.

Next priorities are explicit correction history for refunds and status changes,
retention rules for raw data, and staging tables for larger inputs. A REST adapter
can follow once a source has a documented contract and usage rights.
See the [engineering notes](docs/engineering-notes.md) for tradeoffs.

## License

The original project lists MIT as the intended license. A license file has
not yet been added.
