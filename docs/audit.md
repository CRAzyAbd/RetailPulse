# RetailPulse v1.0.0 · release audit

**Scope** · Python and SQL, dependency advisories, local configuration, GitHub
workflows, access controls, data correctness, recovery and query performance.
The checks below ran on Linux with Python 3.12 and PostgreSQL 16.16.
This is a maintainer review of the release, not an independent certification.

## Verification record

| Check | Observed result |
|---|---|
| Ruff format and lint, pip check | Passed |
| Regular pytest suite | 48 passed, including disposable PostgreSQL tests |
| Scale workload | 1,100,002 inserts, zero business inserts on replay |
| Synthetic snapshot | 41,019 read, 41,008 valid, 11 rejected |
| Ten SQL exports | Matched reference CSVs, including $3,451,974.87 revenue |
| Public workbook | 541,909 rows, 13 monthly groups, zero new lines on replay |
| Historical products | Late version inserted between two prior boundaries, revenue preserved |
| Database roles | Loader could ingest but could not delete products. Reader could query marts but could not read customer email |
| Recovery | Restored full demo and UCI data into a disposable container. Ordered table digests matched. Zero quality violations |
| Documentation | Four Mermaid diagrams parsed. Relative document links checked |

## Integrity controls

The [assertions](../sql/quality.sql) run before each operational commit.
They check completed line coverage, unique fact keys, revenue less refunds,
nonnegative units, nonempty orders and product validity intervals.
An assertion failure rolls back the ledger and business records together.
The integration suite exercises over-refunds, invalid historical status,
immutable-key conflicts, migration tampering and late product changes.
The standalone `python -m retailpulse.quality` command checks an existing database.
UCI uses separate archive digest and row-count checks.

The [recovery script](../scripts/recovery.sh) compared SHA-256 digests of all
ordered application tables after restoring a custom-format pg_dump archive.
Role memberships and object grants are excluded. Reprovision them separately.
See [operations](operations.md) for the backup procedure and access matrix.

## Security review

| Finding | Resolution or disposition |
|---|---|
| Installed pytest, python-dotenv and local pip had published advisories | Updated the project pins to pytest 9.0.3 and python-dotenv 1.2.2. Updated the audit environment to pip 26.3.1. The follow-up pip-audit scan reported no known vulnerabilities in the scanned third-party packages. The local project was reviewed separately |
| Bearer token could travel to a different supplied HTTPS endpoint | Require an exact configured endpoint match, reject redirects and test the mismatch path |
| Ambiguous JSON keys and partial HTTP responses | Reject duplicate object keys and non-200 responses |
| Mutable GitHub Action tags | Pin actions to commit hashes, restrict workflow permissions to read, disable persisted checkout credentials |
| Workbook provenance and XML parsing | Check the complete ZIP digest before parsing, disable redirects, use read-only openpyxl with defusedxml |
| Credential and file exposure | Reviewed tracked paths and common token patterns. No raw inputs, private .env, dumps or database credentials were staged. Only synthetic analytics and reports are uploaded |
| Bandit B608, four SQL construction sites | Reviewed all four. Table and column identifiers come from the fixed Python contract, not source field values. Values use COPY or bound parameters |
| Bandit B311, seeded generator | Used only for repeatable fictional records. Database passwords use secrets |

The dependency result applies to the tested environment and advisory data at
scan time. Review future releases and transitive updates separately. Raw and
rejected files are sensitive. Local Compose is a development deployment.

## SQL performance

The [profiler](../scripts/profile_queries.py) uses one read-only, repeatable-read
transaction. It executes EXPLAIN (ANALYZE, BUFFERS, FORMAT JSON) once to warm
each query and five more times to measure the median PostgreSQL execution time.
Shared blocks are hits plus reads on the root plan node of the median sample.
Detailed plans stay in the ignored processed directory.

The [one-day UK query](../sql/uk_day.sql) selects 1,786 lines from 541,909
using half-open timestamp bounds. We analyzed the populated table, measured
the original plan, applied [migration 005](../sql/migrations/005_invoice_time.sql)
and measured again in the same environment.

| Plan | Median execution | Shared blocks |
|---|---:|---:|
| Parallel sequential scan | 26.637 ms | 8,024 |
| B-tree index scan | 0.624 ms | 33 |

This comparison applies to a selective day range. Full-period summaries must
still process most rows. The index adds storage and write cost. Re-run the
profiler on the target hardware before sizing a deployment.

| Demo query | Median execution | Shared blocks |
|---|---:|---:|
| Total revenue | 31.603 ms | 28,723 |
| Monthly revenue | 47.457 ms | 28,723 |
| Top products by revenue | 41.998 ms | 28,725 |
| Top products by units | 39.673 ms | 28,725 |
| Top customers | 50.147 ms | 57,223 |
| Average order | 42.166 ms | 28,723 |
| Monthly orders | 6.517 ms | 74 |
| Historical category revenue | 57.785 ms | 28,727 |
| Purchase frequency | 8.006 ms | 84 |
| Revenue trends | 45.103 ms | 28,723 |

## Reproduction

After [setup](../README.md) and with Docker running, use a clean checkout
and dedicated database. The public data command requires the reviewed UCI
archive or internet access. Pause writers during recovery verification.

```bash
source .venv/bin/activate
python -m pip check
python -m pytest -q
python -m pytest -q -s tests/integration/scale.py
python scripts/verify_demo.py
python -m retailpulse.uci
python -m retailpulse.quality
python scripts/profile_queries.py
./scripts/recovery.sh
```
