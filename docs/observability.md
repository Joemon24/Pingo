# Logs, metrics and poller health

Pingo remains draft-only: `DRY_RUN=true`, `DELIVERY_ENABLED=false`. Monitoring
does not enable delivery. Phase 4 hosted CI passed on
[main, commit `6d3483f` (CI #12)](https://github.com/Joemon24/Pingo/actions/runs/47517016597),
with test, Gitleaks, build, scan and publish all successful. Phase 3 hosted CI passed on
[deployment, commit `1a0ec95` (CI #2)](https://github.com/Joemon24/Pingo/actions/runs/47508610946)
and [main, commit `05d9614` (CI #4)](https://github.com/Joemon24/Pingo/actions/runs/47508640898).
The GHCR package is private and commit-SHA tags are published. The image retains
**193 unfixed findings, including 47 HIGH**.

## What runs

```mermaid
flowchart LR
  User[Reviewer] --> Web[Web app :8000]
  Web --> DB[(PostgreSQL)]
  Poller[Poller: one process] --> Gmail[Gmail and model providers]
  Poller --> DB
  Prom[Prometheus: internal only] --> WM[Web metrics :9100]
  Prom --> PM[Poller metrics :9100]
  WM --> DB
  PM --> DB
```

Use the existing local configuration instructions, then run:

```sh
docker compose up --build -d
docker compose ps
docker compose logs --tail=20 app poller
docker compose exec prometheus wget -qO- 'http://127.0.0.1:9090/api/v1/targets'
docker compose exec prometheus wget -qO- 'http://127.0.0.1:9090/api/v1/alerts'
```

PostgreSQL must become healthy, migrations must finish, and the non-overwriting
seed must finish before either the app or poller starts. The poller restarts
unless explicitly stopped. Compose gives it 180 seconds to stop; each worker
tick is capped at 175 seconds, reserving five seconds for exporter cleanup.
SIGTERM/SIGINT stops new work and lets the current bounded tick finish. No email
send is retried or enabled by this phase.

## Metrics stay private by default

There is **no `/metrics` route on the web application's port**. Each process
serves `/metrics` on a separate HTTP listener, port 9100. Outside Compose the
default `METRICS_HOST=127.0.0.1` binds it only to loopback. Compose explicitly uses
`0.0.0.0` inside the containers so Prometheus can scrape them, but publishes
neither exporter port nor Prometheus's port. Only the app's 8000 port is
published, and that defaults to host loopback as well.

This is network isolation, not metrics authentication. Containers on the Compose
network are trusted and can scrape these unauthenticated listeners. Do not add a
host port for 9100 or 9090, expose them through a reverse proxy, or open them in
an AWS security group. A future deployment must preserve that network boundary.
No cloud or Kubernetes deployment was performed here.

To inspect a private exporter from inside its own container:

```sh
docker compose exec app /app/.venv/bin/python -c 'import urllib.request; print(urllib.request.urlopen("http://127.0.0.1:9100/metrics", timeout=15).read().decode())'
```

| Metric | Meaning and bounded labels |
| --- | --- |
| `pingo_http_requests_total` | Completed HTTP responses, including 5xx; `route`, `method`, `status`. Use `rate(...[2m])` for requests/errors per second. |
| `pingo_http_request_duration_seconds` | Histogram in seconds; `route`, `method`. |
| `pingo_poll_outcomes_total` | Completed attempts, `outcome=success/failure`; process-local counter resets on restart. |
| `pingo_poller_last_success_timestamp_seconds` | Persistent database timestamp; zero before first success or when the database/config cannot be read. No labels. |
| `pingo_events` | Current database event counts; only `processing`, `processed`, `skipped`, `failed` status labels. |
| `pingo_database_ready` | 1 when config, schema and seven seeded sections pass; otherwise 0. No labels. |
| `pingo_process_started_timestamp_seconds` | Process start time, used to give a fresh poller its initial ten-minute window. |

HTTP labels use registered route templates such as `/api/queue/{event_id}`;
unknown paths become `unmatched`. Methods are a fixed allowlist. Neither raw
paths, query strings, email addresses, message IDs nor correlation IDs become
labels. Prometheus adds the fixed job/instance target labels. Metrics are
process-local: run one web worker per container; multiple Uvicorn workers would
need a different collection arrangement and cannot share this exporter port.

Both exporters read the same aggregate database state at scrape time. Collection
uses the existing five-second connection timeout plus stricter 1.5-second query
and 0.5-second lock timeouts. An unavailable database produces readiness 0 and
zero aggregates, not an exception or credential-bearing driver message. Those
zeros mean **unavailable**, not proof that there are no events. Counting all
events every 15 seconds is suitable for this project's scale; growing data may
require cheaper maintained aggregates. The metrics listener being reachable
does not prove the public HTTP listener is reachable.

## Logs and heartbeat

Each JSON log has `timestamp` (UTC), `level`, `event`, `stage`, `duration`
(seconds), `outcome` and `correlation_id`. HTTP requests and poll ticks generate
their own random correlation IDs; incoming headers and provider IDs are never
trusted. Model/retrieval/citation stages record their durations without logging
their inputs, outputs, selected articles or exceptions. Lifecycle events have
duration zero.

The formatter allowlists event/stage/outcome values and drops arbitrary messages,
arguments, extra fields and traceback text. Unknown library logs become
`external_log`. Uvicorn access logging is disabled, including OAuth callback
queries. This deliberately sacrifices third-party error details to prevent
credential/customer data appearing in logs. The safe event and stage identify
the failing operation; detailed provider troubleshooting must use a separate,
deliberately reviewed process rather than enabling raw debug logs.

A successful poll means the Gmail listing returned and every handled item in
that tick completed without an error. An empty inbox counts as success. A failed
item, failed provider call, failed heartbeat write, or tick interrupted for
shutdown does not advance success. `poller_state` stores one timestamp without
provider identifiers; the upsert uses the database clock. Dashboard-triggered
successful polls also update it, because they perform the same inbox check.

The poller's Docker healthcheck checks its metrics listener, so it proves the
process can answer a request, not that Gmail works. A private metrics port gives
live counters and detects a dead exporter via `up`; a database heartbeat survives
restarts and is readable by another process, but depends on the database and
cannot alone distinguish a dead poller from a provider outage. This implementation
uses both. It does not add a distributed poll lock or prove multi-replica safety.

Earlier application-table migrations enable RLS without policies or forced owner
enforcement; `poller_state` follows the same pattern. The current local runtime
uses the schema owner, which retains access under that pattern; separate
non-owner runtime roles will require explicit grants and policies before use.

## Two alerts

Rules live in `monitoring/alerts.yml`; scrapes and evaluations run every 15
seconds. The `for: 1m` hold requires the condition to remain true for a minute,
so a transient failure does not immediately fire; see the upstream
[alert rule semantics](https://prometheus.io/docs/prometheus/latest/configuration/alerting_rules/).

| Alert | Condition and first response |
| --- | --- |
| `PingoPollerStalled` | Last success older than ten minutes, or no first success within ten minutes of process start; also fires if the poller target is unreachable. Check poller events, Gmail connectivity and DB readiness. |
| `PingoServiceUnhealthy` | Database/config/schema/seed readiness is 0, web exporter is unreachable, or HTTP 5xx rate exceeds 0.1/second over two minutes. Check PostgreSQL, migrations and web events. |

Alerts are visible in Prometheus's API; there is no Alertmanager, notification
integration or Grafana yet. Prometheus data is disposable and retained for at
most 24 hours; it is not an audit store or a database backup.

Validate syntax without starting a server:

```sh
docker compose run --rm --no-deps --entrypoint /bin/promtool prometheus check config /etc/prometheus/prometheus.yml
```

## Verification record

The local drill uses a separate `pingo-phase4` Compose project, test-only
provider configuration and an unreachable proxy so no Gmail/Groq call leaves
the containers. It does not read the real `.env`. The database has the explicit
`pingo.test=observability` label; the destructive pytest drill refuses any other
container/project. Its SQL changes touch only that disposable database and are
restored in `finally` blocks.

The live drill is opt-in, not run against a normal development database. Its
checked-in override removes all `.env` file loading and uses test-only values and a
blocked provider proxy. Use only a throwaway local database password:

```sh
export POSTGRES_PASSWORD=local-drill-only PINGO_PORT=18040
docker buildx build --platform linux/amd64 --no-cache-filter runtime --tag pingo:phase4-review --load .
docker compose --env-file /dev/null -f compose.yaml -f tests/fixtures/compose.observability.yaml -p pingo-phase4 up -d --no-build
PINGO_ALERT_DRILL=1 PINGO_POSTGRES_TESTS=1 PINGO_LIVE_GROQ=0 uv run --no-sync python -B -m pytest -p no:cacheprovider -q -s
docker compose --env-file /dev/null -f compose.yaml -f tests/fixtures/compose.observability.yaml -p pingo-phase4 down -v
unset POSTGRES_PASSWORD PINGO_PORT
```

It requires the explicitly labelled isolated stack on loopback port 18040. It
ages the real database heartbeat by eleven minutes, waits through the actual
alert hold, restores the heartbeat and checks recovery. It then temporarily
renames the knowledge table, sends real readiness requests that return 503 for
80 seconds, observes the service alert, restores the table, checks that the
5xx-rate branch keeps firing after readiness recovers, and waits for the rate
window to drain. Aging a heartbeat is fault injection, not a live Gmail success.

### Executed locally on 2026-12-05

All results below are from the uncommitted Phase 4 working tree based on
`05d9614`, not a hosted CI run.

| Check | Real result |
| --- | --- |
| Initial Phase 4 suite including disposable PostgreSQL and live Compose alert drill | **185 passed, 1 skipped, 1 warning in 342.44 seconds**; before the RLS follow-up |
| RLS follow-up full suite with disposable PostgreSQL | **185 passed, 2 skipped, 1 warning in 23.48 seconds**; live Groq and opt-in Compose drill skipped |
| RLS runtime access | Non-superuser, non-BYPASSRLS table-owner role can insert, read and update the heartbeat through the application helper; equally granted non-owner role cannot see or upsert it |
| Log privacy/schema, template labels, HTTP errors/latency and separate exporter | Passed unit tests; fake secret, address, message ID and OAuth URL absent from formatted logs |
| Database heartbeat | Real PostgreSQL test passed: empty successful polls advance it across connections; failed polls do not |
| Public application probes | `/live` 200, `/ready` 200 after recovery, `/metrics` 404 |
| Network exposure | Only `8000/tcp -> 127.0.0.1:18040` published in the drill; poller and Prometheus have no host bindings |
| Poller configuration | Docker reports `restart=unless-stopped`, stop grace 180 seconds; healthcheck healthy despite deliberately blocked providers |
| Prometheus validation and targets | `promtool check config` passed, two rules accepted; both scrape targets reported `up=1` |
| Stalled-poller fault | Real database heartbeat aged eleven minutes; alert fired after **81.9s**, cleared **30.7s** after heartbeat restoration |
| Readiness / HTTP error fault | Knowledge table temporarily renamed; **151 real HTTP 503 responses over 80s**; service alert fired |
| Independent 5xx branch and recovery | Both readiness gauges returned to 1; aggregated 5xx alert was still firing; cleared **102.2s** later as the two-minute window drained |
| End state | `/ready` 200; Prometheus alert list empty before teardown |
| linux/amd64 image rebuild | Passed, non-root `pingo`; same image used by web and poller and scanned from its exported archive |
| Trivy 0.77.0 | Gate exit 0: **0 fixable HIGH/CRITICAL**. Full report: **193 unfixed** findings: 47 HIGH, 62 MEDIUM, 72 LOW, 12 UNKNOWN, 0 CRITICAL |
| Gitleaks 8.30.1, complete working-tree diff | Passed with redaction enabled; no added exclusions |
| Diff whitespace | `git diff --check` passed |

Initial Phase 4 image manifest, before the RLS follow-up:
`sha256:88a1a99273c5ba97c399b44a6253fda7068a66ee47baaecb1294aef1a5c8aaaa`.
Initial exported image archive SHA-256:
`62aa53c05df5fccb8fbe4422566621414ec88590db9181bec39af14fd470de2b`.

The RLS follow-up image was rebuilt for linux/amd64 and rescanned with Trivy
0.77.0. Both scan commands exited 0; the fixable HIGH/CRITICAL count remains 0,
with the same 193 unfixed findings (47 HIGH). The follow-up manifest is
`sha256:c5f99f96d6d2422ed0ce2691f43f613259c1cefc99d8efc9b6096b12c54ae476`;
its archive SHA-256 is
`0b5fbddda19905e9f93ee75614cafdc2c0ad20c050b87c9bcd8e290b2a4134a5`.

The first live-drill attempt failed: it asserted firing after a fixed 80 seconds,
which did not allow for scrape phase, evaluation phase and the actual alert hold.
The test now waits for the real firing transition and specifically checks the
aggregated rate alert, rather than confusing it with a stale readiness alert.
The failed attempt is not counted as a pass; the full repeat produced the result
above. The live Groq test is the one skip; the existing event-loop deprecation
warning remains.

**UNVERIFIED:** live Gmail/Groq success; public/cloud network
controls; dead-exporter `up=0` fault branches; the full ten-minute first-success
grace measured by waiting ten minutes; and a worst-case 175-second shutdown.
The existing short real-signal and deadline tests passed. Alert delivery to a
human is not configured or tested. These results do not establish production
readiness or multi-replica safety. No push, package publication or Phase 5 work
was performed during local verification.
