# RetailPulse lab notebook

Work from the repository root with the virtual environment activated. Each numbered
section follows one implementation commit. Run the checks against your local demo only.

## 1. Configuration

Read `src/retailpulse/config.py` and `.env.example`. The environment keeps passwords
out of Git. SQLAlchemy builds a URL from separate fields so special characters in a
password cannot change the host. Install with `python -m pip install -e .` and verify
with `python -m pytest tests/unit/test_config.py`. The next step is to define the inputs.

## 2. Reproducible data

Run `python -m retailpulse.sample` once in a fresh checkout. Inspect
`head data/sample/order_items.csv` alongside [the contract](data-dictionary.md).
The local random generator makes bugs repeatable. Exclusive writes protect existing
files. `python -m pytest tests/unit/test_sample.py` compares two copies byte for
byte. The next step is to protect the inputs before parsing.

## 3. Ingestion

Compare `contract.py` with `ingestion.py`. The CSV reader checks row widths and
quoting before Pandas creates named columns. All fields start as text, including
literal "NA" and identifiers with leading zeros. Structural faults stop a batch.
The four source files are copied into a new raw directory before parsing.
Check `python -m pytest tests/unit/test_ingestion.py`. Value checks come next.

## 4. Cleaning and validation

Follow one row from `transformation.convert` to `validation.validate`. Decimal
preserves cents. Dictionaries link record numbers to converted rows or rejection
reasons, while sets make parent lookups fast. Verify with
`python -m pytest tests/unit/test_validation.py`. Order 10003 illustrates why
validating individual lines alone can produce misleading totals. Storage comes next.

## 5. Relational integrity

Read [the ER diagram](database-schema.md) alongside `sql/schema.sql`.
Primary keys identify records and foreign keys protect relationships even when
Python is bypassed. After the demo runs, inspect constraints with
`docker compose exec db psql -U retailpulse -d retailpulse -c '\d order_items'`.
Next, insert the parents before their children in a single transaction.

## 6. Transactions

`database.load` uses `engine.begin()` to commit on success or roll back on
error. This is what makes a retry safe even if processing stops after parent
inserts. Run `python -m pytest tests/integration/test_load.py` with Docker running.
The fixture starts a disposable local database and checks that the extra customer
disappears after a late conflict. Next, connect these stages to the command line.

## 7. Pipeline and audit trail

Trace `__main__.py` into `pipeline.run`. Try `python -m retailpulse --validate-only`
and open the logged output directory. Each run has a UTC timestamp and random
suffix. Inspect the clean and rejected CSVs and report.json. Read equals valid
plus rejected. For a committed batch, valid equals loaded plus unchanged.
Run `python -m retailpulse` twice against the demo database to check that the
second load reports zero inserts. Next, query committed sales.

## 8. Analytics

Run `python -m retailpulse.analytics`. Compare its CSVs with [the reference
exports](examples) on a fresh sample load. Each [SQL file](../sql/analytics)
includes its business question, method and output columns. Compare 03 with 04
to see why unit volume and dollar sales can rank products differently. In 06
the subquery changes the grain from a line to a basket. In 10, LAG reads the
prior calendar month. A blank change means no comparison is defined. Next,
test that independent aggregates agree with one another.

## 9. Test strategy

Run `python -m pytest -q tests/unit` offline after installation.
`python -m pytest -q tests/integration` needs local Docker and pulls the
Postgres image if absent. Each integration test creates a new container, chooses
a random password and host port, and stops that container on exit. No application
database URL is used. `python -m pytest -q` runs both groups.

Read `test_end_to_end.py` for reconciliation: compute revenue from the clean
CSVs in Python, compare all ten query outputs with the saved examples, and check
that cancelled sales do not fill a missing month. The next step is a persistent
local development database.

## 10. Local development

Read `scripts/demo.sh` before running `./scripts/demo.sh`. It uses the project
virtual environment, generates a random password on first use and waits for
PostgreSQL on loopback. Inspect `docker compose ps`. Run `docker compose down`
and `docker compose up -d --wait`, then rerun the pipeline. Zero new rows
illustrate how a named volume survives container replacement. Keep the same
password for that volume. The next step documents setup and operating limits.

## 11. Explain the project

Follow the [interview walkthrough](engineering-notes.md) using the sample
exports and run reports. Practice explaining the difference between a rejected
duplicate in one file and an unchanged record on retry. Review the assumptions
in the README before using another dataset. The final check is a fresh clone.

## 12. Reproduce and verify

In a new clone with an empty Compose volume, run the README quick start,
then run the following commands from the repository root.

```bash
source .venv/bin/activate
python -m pip check
python scripts/verify_demo.py
python -m retailpulse
python scripts/verify_demo.py
python -m pytest -q
git status --short
```

The verifier compares the latest local report to the expected initial or
repeat counts, checks snapshot bytes against the sample and compares the latest
analytics export to ten reference files. It reads local files only. Run the
export again after database changes. This check targets the unmodified demo.

The clean-clone check on Linux, Python 3.12 and PostgreSQL 16 passed 37 tests.
The first load added 41,008 records. The second added zero. All SQL outputs
matched, and Git reported no local changes. macOS uses the same Bash script
and Docker image, but was not directly tested.
