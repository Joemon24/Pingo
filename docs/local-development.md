# Health checks and local development

Last verified: 5 December 2026.

## Setup

- `/live` answers without accessing PostgreSQL. `/health` remains an alias for compatibility.
- `/ready` needs no reviewer authentication, checks required configuration and database/schema/seed access, and permits either `DRY_RUN` value. Successful responses contain only `status`.
- Dashboard APIs still require authentication. Probe availability does not grant reviewer access.
- Compose defines PostgreSQL, one-off migrations, one-off knowledge seeding, and the web app, in that order. It forces dry-run intake and disables email delivery.
- The migration runner uses a PostgreSQL transaction, advisory lock and filename/checksum history. Repeated runs skip recorded SQL; editing an applied migration is rejected.
- The image includes the SQL migrations required by the migration job.

## Verification

Before the probe commit: `PINGO_LIVE_GROQ=0 uv run --no-sync --with pytest python -m pytest -q` returned **114 passed, 1 skipped**.

After adding the migration runner tests: the same command returned **117 passed, 1 skipped**. The existing skipped test is an opt-in live Groq check. One pre-existing event-loop deprecation warning remains.

Real local Uvicorn HTTP checks, with database/reviewer configuration deliberately absent:

| Request without authentication | Result |
| --- | --- |
| `/live` | 200 |
| `/health` | 200 |
| `/ready` | 503 |
| `/` | 401 |

The unit suite also exercises successful readiness with both `DRY_RUN=true` and `DRY_RUN=false`, missing configuration, a failed database connection and absent seed data. Those database responses are **mocked**, not PostgreSQL integration evidence.

`docker compose config --no-env-resolution --format json` passed configuration parsing with a non-secret validation placeholder. Additional static assertions verified four services, startup dependencies, loopback app binding, no published PostgreSQL port, and forced delivery safeguards. Resolved configuration was captured privately rather than printed.

`git diff --check` passed before committing.

## Container verification

Docker Engine **29.8.0**, Docker Compose **v5.5.1**; verified on 5 December 2026. Both image builds and both fresh-database startups completed successfully.

The checks used the Compose project `pingo-runtime-check` and loopback port `18763` to avoid touching another stack. An ignored, mode-0600 environment fixture held a generated local database password; a temporary Compose override replaced the app/jobs' `env_file`. The existing `.env` was untouched. Provider values were initially blank, then replaced with explicit test placeholders and a generated reviewer password. No live Gmail or Groq calls were made.

The actual command prefix was:

```sh
docker compose -p pingo-runtime-check --env-file runtime-check.env.tmp \
  -f compose.yaml -f runtime-check.compose.tmp
```

Using that prefix, the following commands ran: `up --build -d`, `ps -a`, `logs --no-color --timestamps migrate seed`, `up -d --no-build` after changing test configuration, `down -v`, and a second `up --build -d`. PostgreSQL counts were read using `exec -T postgres psql -U pingo -d pingo -Atc ...`. HTTP checks used Python's HTTP client without authorization headers. The temporary fixtures are not part of the repository; use the README's `.env` setup for normal local development.

### Startup ordering

Compose's first-start output included the following lines in order (creation/progress lines omitted):

```text
Container pingo-runtime-check-postgres-1 Healthy
Container pingo-runtime-check-migrate-1 Starting
Container pingo-runtime-check-migrate-1 Exited
Container pingo-runtime-check-seed-1 Starting
Container pingo-runtime-check-seed-1 Exited
Container pingo-runtime-check-app-1 Starting
```

On the clean second startup, Docker reported these actual state timestamps (UTC):

```text
app health: healthy
postgres: running exit=0 started=2026-12-05T07:08:32.100475638Z finished=0001-01-01T00:00:00Z
migrate: exited exit=0 started=2026-12-05T07:08:37.750936335Z finished=2026-12-05T07:08:38.79872071Z
seed: exited exit=0 started=2026-12-05T07:08:38.914323669Z finished=2026-12-05T07:08:39.782818669Z
app: running exit=0 started=2026-12-05T07:08:40.006777002Z finished=0001-01-01T00:00:00Z
```

Both one-off jobs exited with code 0. App startup followed seed completion, and seed startup followed migration completion. The app subsequently became healthy. The fresh database migration/seed output was:

```text
migrate-1  | 2026-12-05T07:08:38.745297918Z Applied 20261112114028_create_tables.sql
migrate-1  | 2026-12-05T07:08:38.745327877Z Applied 20261114000000_event_recovery.sql
migrate-1  | 2026-12-05T07:08:38.745330627Z Applied 20261114000100_draft_reviews.sql
migrate-1  | 2026-12-05T07:08:38.745331710Z Applied 20261120000000_approved_delivery.sql
migrate-1  | 2026-12-05T07:08:38.745332835Z Applied 20261120000100_evaluations_and_knowledge_audit.sql
migrate-1  | 2026-12-05T07:08:38.745333752Z Migrations complete
seed-1     | 2026-12-05T07:08:39.734672127Z Upserted 32 knowledge entries
```

### HTTP results

Without provider/reviewer configuration:

```text
GET /live: 200 {"status":"ok"}
GET /health: 200 {"status":"ok"}
GET /ready: 503 {"detail":"Service not ready"}
GET /: 401 (authentication required)
migrations=5
knowledge_sections=7
knowledge_entries=32
```

With test configuration present:

```text
GET /live: 200 {"status":"ok"}
GET /health: 200 {"status":"ok"}
GET /ready: 200 {"status":"ready"}
GET /: 401 (authentication required)
migrations=5
knowledge_sections=7
knowledge_entries=32
```

A readiness 200 validates configuration presence and real PostgreSQL schema/seed access. It does **not** validate provider credentials or live email/model operations. `DRY_RUN=false` remains covered by the unit suite; Compose deliberately forces `DRY_RUN=true` and delivery off.

### Empty-volume rebuild

`down -v` returned:

```text
Volume pingo-runtime-check_postgres-data Removed
Network pingo-runtime-check_default Removed
```

A separate `docker volume inspect pingo-runtime-check_postgres-data` failed as expected, proving that volume no longer existed. The second `up --build -d` created a new volume and reapplied all five migrations. The image build reused Docker's layer cache; this proves fresh-database reproducibility, not an offline or cache-free build.

```text
GET /live: 200 {"status":"ok"}
GET /health: 200 {"status":"ok"}
GET /ready: 200 {"status":"ready"}
GET /: 401 (authentication required)
migrations=5
knowledge_sections=7
knowledge_entries=32
```

Changing only test configuration before the volume reset also reran the migration job successfully: it printed `Migrations complete` without reapplying any SQL; the history count stayed 5.

### Database availability

After `stop postgres`, actual HTTP checks returned:

```text
GET /live: 200 {"status":"ok"}
GET /health: 200 {"status":"ok"}
GET /ready: 503 {"detail":"Database unavailable. Check the connection and migrations."}
GET /: 401 (authentication required)
```

After `start postgres`, readiness returned 200 again. Database counts remained 5 migrations / 7 sections / 32 entries. The app and PostgreSQL both reached healthy status. This checks the HTTP behavior directly; Docker's periodic health status can lag an outage.

### Fixes and cleanup

- The first build attempt hit a host permission error writing Docker buildx activity under `~/.docker/buildx`. Setting `BUILDX_CONFIG="$PWD/runtime-buildx.tmp"` for build commands fixed it without changing global permissions or application code.
- Added `*.tmp` and `**/*.tmp` to `.dockerignore` so temporary verification configuration, logs and builder state do not enter the build context. The second build included this change.
- No application, readiness, migration or Compose service changes were needed.
- After verification, the isolated stack and disposable volume were removed with the same project's `down -v`; temporary configuration, passwords and builder state were removed locally. The built image remains cached.

These are manual runtime acceptance results. A repeatable PostgreSQL integration test suite has not been added.

## Known limitations

- Probes do not call external providers or prove credentials are valid.
- This Compose setup is a local demo, uses the database-owner role and does not start the poller.
- The seed job can overwrite edited knowledge articles when rerun.
- Migration history cannot automatically adopt an existing manually migrated database.
- A persistent volume retains the original database password; editing an environment variable alone does not rotate it.

