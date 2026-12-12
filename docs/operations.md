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
the load, and publishes only the ten SQL results and two run reports for 14 days.
The runner and its database are ephemeral. Local Compose data persists independently.

For failures, configure GitHub Actions notifications in your GitHub notification
settings. Scheduled failure recipients depend on GitHub's schedule ownership
rules. For a team channel, set the optional repository secret
`RETAILPULSE_ALERT_WEBHOOK` to an HTTPS webhook accepting a JSON text field.
The failure step sends only a link to the run. Never place the URL in Git.
