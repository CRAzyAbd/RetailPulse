# Operations

Run from the checkout root. Use a dedicated database and a local Docker daemon.
The [quick start](../README.md) provisions the synthetic demo. The commands
below assume an active virtual environment.

## Setup and configuration

For manual setup with Python 3.11–3.13, run the following once.

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -e .
cp -n .env.example .env
# Set a random POSTGRES_PASSWORD in .env before starting the database.
docker compose up -d --wait
python -m retailpulse.migrations
python -m retailpulse.sample
```

| Variable | Default | Purpose |
|---|---|---|
| POSTGRES_HOST | 127.0.0.1 | Database host |
| POSTGRES_PORT | 55432 | Host port mapped to 5432 in Compose |
| POSTGRES_DB | retailpulse | Target database |
| POSTGRES_USER | retailpulse | Local database owner |
| POSTGRES_PASSWORD | Required | Generated on first demo setup |
| RETAILPULSE_API_TOKEN | Optional | Bearer token for an HTTPS feed |
| RETAILPULSE_API_ENDPOINT | Required with a token | Exact permitted HTTPS endpoint |

Shell variables take precedence over .env. Keep .env private. The Compose role
owns the local database. Use a dedicated role and encrypted connections for any
remote deployment. Keep real customer data out of public CI and example fixtures.

## Daily operation

```bash
docker compose ps
python -m retailpulse --source data/sample --validate-only
python -m retailpulse --source data/sample
python -m retailpulse.analytics
docker compose down
```

The named volume persists after shutdown. Use `docker compose up -d --wait` to restart.
If the port is occupied, change POSTGRES_PORT before startup. Check
`docker compose logs db` for initialization errors. Changing the password in
.env does not rotate the credentials in an existing volume.

## Incident handling

| Symptom | Check | Recovery |
|---|---|---|
| Nonzero command exit | Run report, source headers, first failing record or SQLSTATE | Correct the delivery in a new folder and rerun |
| Conflicting key | Compare incoming fields with the stored row and its source_run | Review upstream corrections. Use an event for a status change or refund |
| Connection lost during commit | Search batch_runs by run_id | Retry the identical delivery if uncertain |
| Checksum mismatch | Compare schema_migrations with the SQL history | Restore the applied file. Add a new numbered migration for changes |
| Partial analytics export | Check the command exit code | Rerun the export and use its new output directory |

Use this query to check commit state independently of local files.

```sql
SELECT recorded_at, run_id, mode, inserted
FROM batch_runs
ORDER BY recorded_at DESC
LIMIT 10;
```

Snapshots and API pages can contain personal data. Restrict local permissions,
set a retention period and import untrusted CSV cells as text. The application
does not automatically delete evidence or back up the database.

## Hosted execution

[CI](../.github/workflows/ci.yml) runs lint, format checks and pytest for pull
requests and main pushes. The [daily job](../.github/workflows/sales.yml)
runs on a GitHub-hosted Linux runner at 05:17 UTC, on relevant main pushes, or
by manual dispatch. Scheduled starts can be delayed by GitHub. The job creates
an isolated database, runs the synthetic batch, checks reference outputs, retries
the load, verifies a backup restore and publishes only the ten SQL results and two run reports for 14 days.
The runner and its database are ephemeral. Local Compose data persists independently.

For failures, configure GitHub Actions notifications in your GitHub notification
settings. Scheduled failure recipients depend on GitHub's schedule ownership
rules. For a team channel, set the optional repository secret
`RETAILPULSE_ALERT_WEBHOOK` to an HTTPS webhook accepting a JSON text field.
The failure step sends only a link to the run. Never place the URL in Git.

## Database roles

On a dedicated cluster, run migrations as the owner, then provision the optional
group roles using a database administrator account.

```bash
docker compose exec -T db psql -X -1 -v ON_ERROR_STOP=1 -U retailpulse -d retailpulse < sql/roles.sql
```

Both groups are NOLOGIN. The script creates no users, credentials or memberships.
Grant a group only to a separate, non-owner login after reviewing the cluster's
existing memberships and PUBLIC privileges. Groups are cluster-wide.

| Group | Access |
|---|---|
| retailpulse_reader | SELECT on the three aggregate marts. No direct contact data or line-level access |
| retailpulse_loader | Read source relations, insert business records, record load counts and run quality checks. No application DELETE or schema changes |

The loader needs the database's normal CONNECT and TEMP permissions. The
administrator handles upgrades and the optional UCI import. The ten detailed
exports include shopper names and require a separate trusted account. Keep the
Compose owner account local. Grant access to the aggregate marts for reporting.

## Backup and recovery drill

Pause writers first. Run `./scripts/recovery.sh` from the root with the Compose
database running and Python 3.11+ available as python3. The script writes a
private custom-format dump and a SHA-256 digest under `data/backups/`. It
restores into a new network-isolated PostgreSQL 16 container and compares
ordered table contents across public and uci schemas. It also runs the same
warehouse checks as the loader. The temporary container is removed on exit.
A mismatched digest or a failed check returns a nonzero exit code.

The dump excludes access grants. Database roles, credentials, source files
and retention policy are separate recovery concerns. Encrypt and rotate
stored dumps. For recovery, restore a trusted archive into a **new, empty**
database, then apply reviewed role grants. For example, with a configured
libpq connection and paths supplied through the shell, run

```bash
pg_restore --exit-on-error --single-transaction --no-owner --no-acl -d "$RECOVERY_DB" "$DUMP_FILE"
psql -X -v ON_ERROR_STOP=1 -d "$RECOVERY_DB" -f sql/quality.sql
```

The quality query must return zero rows. Compare the restored digest to the
saved source digest before moving any traffic. A local recovery drill does
not provide off-site disaster recovery.
