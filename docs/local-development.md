# Health checks and local development

Last verified: 5 December 2026.

## Setup

- `/live` answers without accessing PostgreSQL. `/health` remains an alias for compatibility.
- `/ready` needs no reviewer authentication and checks supported configuration plus database/schema/seed access. Only `DRY_RUN=true` with `DELIVERY_ENABLED=false` is supported. Successful responses contain only `status`.
- Dashboard APIs still require authentication. Probe availability does not grant reviewer access.
- Compose defines PostgreSQL, one-off migrations, one-off knowledge seeding, and the web app, in that order. It forces dry-run intake and disables email delivery.
- The migration runner uses a PostgreSQL transaction, advisory lock and filename/checksum history. Repeated runs skip recorded SQL; editing an applied migration is rejected.
- The image includes the SQL migrations required by the migration job.

## Verification

The startup/readiness and seed behavior changed during hardening. The container transcripts below record the earlier local setup; the current hardening results and behavior are recorded at the end of this document. Missing configuration now prevents startup rather than leaving a running, unready app.

Before the probe commit: `PINGO_LIVE_GROQ=0 uv run --no-sync --with pytest python -m pytest -q` returned **114 passed, 1 skipped**.

After adding the migration runner tests: the same command returned **117 passed, 1 skipped**. The existing skipped test is an opt-in live Groq check. One pre-existing event-loop deprecation warning remains.

Real local Uvicorn HTTP checks, with database/reviewer configuration deliberately absent:

| Request without authentication | Result |
| --- | --- |
| `/live` | 200 |
| `/health` | 200 |
| `/ready` | 503 |
| `/` | 401 |

The original unit suite exercised successful readiness with both `DRY_RUN` values. Hardening replaced that contract: unsupported mode now fails startup and returns 503 from readiness if configuration changes in a running process. The earlier database responses were mocked; the new integration suite also checks real PostgreSQL readiness.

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

A readiness 200 validates configuration presence and real PostgreSQL schema/seed access. It does **not** validate provider credentials or live email/model operations. Compose deliberately forces `DRY_RUN=true` and delivery off; current startup validation also rejects unsupported modes.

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

These are the earlier manual runtime acceptance results. The repeatable PostgreSQL suite added during hardening is described below.

## Known limitations

- Probes do not call external providers or prove credentials are valid.
- This Compose setup is a local demo, uses the database-owner role and does not start the poller.
- The seed job preserves existing knowledge articles unless `--overwrite` is explicitly supplied.
- Migration history cannot automatically adopt an existing manually migrated database.
- A persistent volume retains the original database password; editing an environment variable alone does not rotate it.

## Hardening and integration tests

### Current behavior

- Web and worker startup reject missing provider/database/reviewer settings, unsupported mode, and polling intervals outside 1–3,600 seconds. Readiness calls the same configuration validator. The intake safety guard remains in place.
- Gmail and OAuth refresh transport use a 15-second socket timeout. The adapter disables transport retries and redirects; a 401 is not replayed after a token refresh. Token refresh happens before requests when needed. The send call explicitly specifies zero API retries. This reduces ambiguity; it does not make remote sending exactly-once.
- Every application database connection requests `statement_timeout=10000` and `lock_timeout=2000`, in addition to a 5-second connect timeout. These apply to the current migration/seed jobs as well.
- The poller responds to SIGTERM/SIGINT by setting a stop event. It processes at most one message per tick, does not begin the next item after stopping, and closes its Gmail client. The POSIX tick deadline is 180 seconds; cleanup/failure bookkeeping has its own bounded database waits. Give an eventual worker deployment at least 210 seconds of termination grace. There is still no poller service in Compose or the hosting template.
- Seeding inserts missing articles and preserves maintained content. `python -m scripts.seed_knowledge_base --overwrite` deliberately replaces matching articles.
- `render.yaml` now uses public `/ready`, while `/live` and `/health` remain process-only checks. No Render deployment was performed.

### Executed suite

```sh
PINGO_POSTGRES_TESTS=1 PINGO_LIVE_GROQ=0 uv run --no-sync --with pytest \
  python -B -m pytest -p no:cacheprovider -q
```

`PYTHONDONTWRITEBYTECODE=1` was also set for these runs. The first implementation runs used the already cached pytest environment; the final runs used the command above. Full successful suite results before the corresponding commits were:

| Change | Passed | Skipped |
| --- | ---: | ---: |
| Shared startup/readiness validation | 129 | 1 |
| Gmail transport and database timeouts | 134 | 1 |
| Corrected shutdown test initialization | 138 | 1 |
| Explicit seed overwrite | 140 | 1 |
| Disposable PostgreSQL suite enabled | 147 | 1 |
| Startup checked before worker model initialization | 149 | 1 |
| Real HTTP transport probes and portable signal fixture | 151 | 1 |

One intermediate shutdown commit (`2019955`) was made after a collection failure, contrary to the test-before-commit requirement. `9ca510c` corrected the test import order and passed the full suite. A subsequent run using the standard uv command exposed a subprocess import-path assumption; that fixture was corrected before `7b5d460`. Failed runs are not counted as passing verification.

The one skipped test is the explicitly disabled live Groq test. One existing event-loop deprecation warning remains. The seven PostgreSQL tests ran, rather than being skipped:

1. All five migrations are recorded; rerunning does not change recorded application timestamps.
2. Eight simultaneous connections claim one message: exactly one owner, seven unsuccessful claims.
3. A stale lease is reclaimed with an incremented attempt; its old owner cannot complete the event.
4. An exhausted stale lease is marked failed rather than reclaimed.
5. Real queries and blocked table access are cancelled by the configured 10-second statement and 2-second lock timeouts; the connection remains usable afterward.
6. Edited knowledge survives normal seeding and changes only when overwrite is explicit.
7. Readiness checks real schema/seed state and rejects unsupported mode; liveness remains independent.

Each run creates a uniquely named `pingo-pgtest-*` container, publishes only a random loopback port, and uses temporary in-memory PostgreSQL data. Each test gets a separate fresh database. Credentials are generated in memory, supplied through child environment variables, never printed, and never taken from your `DATABASE_URL`. The container is removed afterward. Enabling the suite without a working Docker daemon or cached `postgres:16-bookworm` image is a failure, not a skip.

Other executed checks include real SIGTERM and SIGINT delivery to subprocesses with simulated work, a short POSIX deadline interrupt, and the actual Google discovery client's POST behavior against a loopback HTTP server. A 401 and a read timeout each resulted in one POST; those tests contacted no external provider.

### Rebuilt image smoke check

Built `pingo:hardening-check` with the updated lockfile and source. An isolated Docker
network and disposable PostgreSQL container were used for migrations, seeding and
HTTP checks. Generated database/reviewer credentials stayed in child environments;
provider fields were test placeholders. Actual output (five individual migration
filenames omitted here) was:

```text
scripts.migrate: exit 0
Migrations complete
scripts.seed_knowledge_base: exit 0
Seeded up to 32 knowledge entries (existing entries preserved)
missing configuration: startup rejected (exit 3)
unsupported configuration: startup rejected (exit 3)
GET /live: 200
GET /health: 200
GET /ready: 200
GET /: 401
Removed isolated app, PostgreSQL and network.
```

This exercises the rebuilt image, not a hosted Render deployment or live provider
credentials. The image remains cached locally; the test services were removed.

### Remaining limits

No real Gmail/OAuth/Groq round trip, production load test, multi-replica worker coordination, cloud deployment, backup restoration, or vulnerability scan was performed. Successful local readiness with test placeholders is not provider verification. Delivery stays disabled.

