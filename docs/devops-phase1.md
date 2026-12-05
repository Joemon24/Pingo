# Phase 1: probes and local Compose

Branch: `devops-showcase`. Verification date: 5 December 2026.

## What changed and why

- `/live` answers without accessing PostgreSQL. `/health` remains an alias for compatibility.
- `/ready` needs no reviewer authentication, checks required configuration and database/schema/seed access, and permits either `DRY_RUN` value. Successful responses contain only `status`.
- Dashboard APIs still require authentication. Probe availability does not grant reviewer access.
- Compose defines PostgreSQL, one-off migrations, one-off knowledge seeding, and the web app, in that order. It forces dry-run intake and disables email delivery.
- The migration runner uses a PostgreSQL transaction, advisory lock and filename/checksum history. Repeated runs skip recorded SQL; editing an applied migration is rejected.
- The image now includes the existing SQL migrations. No AWS resources or additional cloud services were created.

## Verification actually executed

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

## Runtime blocker and remaining checks

**Compose has not been built or started.** The Docker daemon socket is absent. Docker Desktop is installed incompletely: launching its nested application reports `kLSNoExecutableErr` (executable missing). `docker info` fails. No container success is claimed.

After Docker Desktop is repaired, repeat the README Compose setup on a disposable database and verify:

1. Image build succeeds; PostgreSQL becomes healthy.
2. Migration and seed jobs exit 0; all five SQL migrations are recorded.
3. With dedicated provider/reviewer configuration, `/ready` returns 200 without authentication. This validates configuration presence, not live Gmail/Groq access.
4. Re-running the migration job does not reapply SQL; data survives a normal Compose restart.
5. A database outage makes readiness fail while liveness stays 200.

Phase 2 will add repeatable disposable-PostgreSQL integration tests. Phase 1 runtime acceptance remains pending until the Compose checks above run.

## Limitations to explain in an interview

- Probes do not call external providers or prove credentials are valid.
- This Compose setup is a local demo, uses the database-owner role and does not start the poller.
- The seed job can overwrite edited knowledge articles when rerun.
- Migration history cannot automatically adopt an existing manually migrated database.
- A persistent volume retains the original database password; editing an environment variable alone does not rotate it.

## Three interview questions

1. What is the difference between liveness and readiness, and why should a database outage affect only readiness?
2. How do Compose dependencies prevent the app from starting before its database schema and seed data exist?
3. How do transactions, an advisory lock and migration checksums make database setup safer to repeat?
