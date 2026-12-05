# Pingo AI Customer Support Agent

[![CI](https://github.com/Joemon24/Pingo/actions/workflows/checks.yml/badge.svg?branch=deployment)](https://github.com/Joemon24/Pingo/actions/workflows/checks.yml?query=branch%3Adeployment)

**Hosted CI verified:** Phase 3 passed on [deployment, commit `1a0ec95` (run #2)](https://github.com/Joemon24/Pingo/actions/runs/47508610946) and [main, commit `05d9614` (run #4)](https://github.com/Joemon24/Pingo/actions/runs/47508640898). Phase 4 passed on [main, commit `6d3483f` (CI #12)](https://github.com/Joemon24/Pingo/actions/runs/47517016597), with all five jobs successful. The GHCR package is private and commit-SHA tags are published. The image retains **193 unfixed findings, including 47 HIGH**; see [local vulnerability findings](docs/image-findings.md).

Local logs, private metrics, poller health and alert commands are explained in [observability](docs/observability.md).

The [local Kubernetes guide](docs/kubernetes.md) covers kind startup, ordered database Jobs, hardened web/poller pods, port-forward access and recorded failure drills. PostgreSQL in kind is a disposable local demo; managed PostgreSQL on RDS is the planned AWS database.

The [AWS guide](docs/aws.md) describes an offline-validated Terraform configuration for one Amazon Linux 2023 Compose host with SSM-only access. It has not been planned, applied or runtime-tested on AWS; this initial design keeps PostgreSQL on EC2 and runs no Prometheus.

Pingo turns support email into a cited reply draft for a human reviewer. Its demo retailer, Gears and Co, sells chargers, power banks, and wireless earbuds. A plausible answer can still invent product behavior or promise a refund. Pingo retrieves company articles, validates model output, and records why each message became a draft or an escalation. Email delivery is disabled by default.

## Architecture

```mermaid
flowchart TD
    A[Gmail inbox] --> B[Manual check or polling worker]
    B --> C[Claim event in PostgreSQL]
    C --> D{Safety and routing rules}
    D -->|Sensitive request| H[Human review]
    D -->|Routine request| E[Groq classification]
    E --> F[Retrieve knowledge sections from PostgreSQL]
    F --> G[Generate structured draft and verify citations]
    G --> H
    H --> I[Persist approval or rejection]
    I -->|Approved and delivery explicitly enabled| J[Separate Gmail send action]
```

The backend uses Python 3.13, FastAPI, Pydantic AI, Groq, psycopg, and the Gmail API with OAuth. FastAPI serves the plain HTML, CSS, and JavaScript dashboard. PostgreSQL stores application state (Supabase is one hosting option). Docker packages the web process and GitHub Actions defines test and image-build jobs.

## How an email moves through the system

1. The poller claims a Gmail message by its unique ID. Tickets group messages by thread. Processing leases and bounded attempts support recovery after interruption.
2. Python checks untrusted email text for refund, safety, injury, legal, sensitive-data, and suspicious-instruction cases. Routine messages go to the Groq-hosted GPT-OSS 20B classifier.
3. Python retrieves the selected knowledge-base section and supporting policies. GPT-OSS 120B generates a structured reply with article IDs, snippets, and cited claims. The versioned generation prompt is stored under `prompts/`.
4. The validator checks that each cited article was retrieved, its snippet occurs in that article, and the cited claim occurs in the reply. Invalid evidence routes the case to review. A matching snippet can still be irrelevant to the claim.
5. The dashboard shows tickets, drafts, approval decisions, and execution traces. Reviewers can edit drafts and approve or reject them. Approval persists independently of sending. An uncertain delivery outcome requires manual reconciliation.

## Local setup

Install Python 3.13 and uv. From the repository root:

```sh
uv sync --locked
test -f .env || cp .env.example .env
chmod 600 .env
```

Use a dedicated demo Gmail account and a development database. Fill the following values privately in `.env`.

| Variables | Purpose |
| --- | --- |
| `DATABASE_URL` | TLS PostgreSQL connection URI for the demo database |
| `GOOGLE_CLIENT_ID`, `GOOGLE_CLIENT_SECRET` | Gmail OAuth client credentials |
| `GOOGLE_REFRESH_TOKEN` | Offline access for the dedicated inbox |
| `GROQ_API_KEY` | Classifier and reply generation |
| `DASHBOARD_USERNAME`, `DASHBOARD_PASSWORD` | Single reviewer login |
| `DRY_RUN=true`, `DELIVERY_ENABLED=false` | Process messages and save drafts with sending disabled |
| `GOOGLE_REDIRECT_URI` | Hosted OAuth callback when using the web client flow |

Enable the Gmail API and authorize the demo account. For a local desktop OAuth client run `uv run python -m scripts.get_refresh_token`. For hosted OAuth, follow [DEPLOY.md](DEPLOY.md). Apply pending SQL files in `supabase/migrations/` in timestamp order. On a fresh database, apply all migrations. Then run:

```sh
uv run python -m scripts.seed_knowledge_base
uv run uvicorn app.main:app --host 127.0.0.1 --port 8000 --no-access-log
```

Open http://127.0.0.1:8000 and sign in. **Check Gmail** processes one inbox message. Dry-run intake still writes tickets and applies Gmail labels.

### Health probes

Both probes work without reviewer authentication and return only a generic status:

- `GET /live`: HTTP 200 when the web process responds; never queries the database. `/health` remains a compatible alias.
- `GET /ready`: HTTP 200 when supported draft-only configuration is present, expected database tables are accessible, and at least seven knowledge sections are seeded. Otherwise HTTP 503. Only `DRY_RUN=true` and `DELIVERY_ENABLED=false` are supported.

The web service and poller validate required settings at startup. Missing configuration, an unsupported mode, or `POLL_INTERVAL_SECONDS` outside 1–3,600 prevents startup. No credentials are validated with external providers at startup.

Readiness does not call Gmail or Groq, validate credentials with those providers, or prove the full workflow works. Reviewer routes remain authenticated. Keep probes on an internal network or restrict their public ingress in a hosted deployment.

### Local Docker Compose

Requires a running Docker daemon and Docker Compose v2 or newer. This is a **local demo**: the app binds to loopback, PostgreSQL has no published port, and Compose forces `DRY_RUN=true` and `DELIVERY_ENABLED=false`.

```sh
test -f .env || cp .env.example .env
chmod 600 .env
```

Privately fill in the provider/reviewer values listed above. Set `POSTGRES_PASSWORD` to a new random hexadecimal password in `.env` (hex avoids URI-escaping issues). The following command writes it directly to the ignored file without printing it; it replaces only that setting:

```sh
python3 - <<'PY'
from pathlib import Path
import secrets
path = Path('.env')
lines = [line for line in path.read_text().splitlines() if not line.startswith('POSTGRES_PASSWORD=')]
path.write_text('\n'.join(lines + ['POSTGRES_PASSWORD=' + secrets.token_hex(32)]) + '\n')
path.chmod(0o600)
PY
docker compose up --build -d
docker compose ps -a
curl --fail http://127.0.0.1:8000/live
curl --fail http://127.0.0.1:8000/ready
```

Compose starts PostgreSQL, waits for its health check, runs migrations, seeds the knowledge base, then starts the app and poller. The `migrate` and `seed` containers must exit successfully (code 0); they are jobs, not long-running servers. The app and poller fail startup if required configuration is absent. Test-only provider configuration does not establish a verified provider integration.

The migration runner records filenames/checksums in `schema_migrations`, applies pending SQL in one transaction, and takes a database lock so two runners cannot migrate together. It rejects edits to previously applied migrations. Use it only on a fresh database or one already managed by this runner; it does not automatically adopt a pre-existing manually migrated Supabase database.

Compose uses the initial PostgreSQL user as the schema owner for this local demo. Separate migration-owner/runtime roles and least-privilege grants remain deployment work. The seed job inserts missing articles and preserves existing content; replacing maintained articles requires `python -m scripts.seed_knowledge_base --overwrite`. PostgreSQL initialization passwords only take effect on the first creation of its data volume; do not regenerate the password for an existing volume without also changing the database role password.

For local Python access to this Compose database, execute commands inside the app container or explicitly configure a loopback PostgreSQL port; the container hostname `postgres` is not a host-machine address. Compose overrides `DATABASE_URL` inside the app, poller and jobs.

```sh
docker compose logs --tail=100 migrate seed app
docker compose down
```

`down` stops/removes this Compose stack but retains database data. `docker compose down --volumes` also deletes its local database volume; only use it for disposable demo data. Avoid printing `docker compose config` with resolved variables: it can expose secrets. The stack includes an automatic inbox poller and internal Prometheus monitoring; neither metrics ports nor Prometheus have published host ports.

Setup verification and known limitations are recorded in [docs/local-development.md](docs/local-development.md).

## Tests and evaluations

```sh
PINGO_LIVE_GROQ=0 uv run --no-sync --with pytest python -m pytest -q
```

For disposable PostgreSQL integration tests, start Docker and cache the image, then run:

```sh
docker pull postgres:16-bookworm
PINGO_POSTGRES_TESTS=1 PINGO_LIVE_GROQ=0 uv run --no-sync --with pytest python -m pytest -q
```

The database fixture generates its own credentials, creates a temporary container with a loopback-only port and in-memory data, uses a fresh database per test, and removes it afterward. It never selects the test server from `DATABASE_URL`. Enabling these tests requires Docker; an unavailable daemon/image fails the run rather than being counted as a pass. Live provider tests are disabled by default.

The default suite exercises routing, citation rejection, structured outputs, provider failures, duplicate events, reviewer authorization, and delivery safeguards with mocked dependencies. Live provider checks require explicit opt-in. The evaluation harness supports seeded claims, extraction coverage, agreement with reference annotations, and prompt-version replay. Raw reports and completed human-label files are local artifacts. See [the evaluation protocol](docs/phase1b.md).

## Limitations and planned work

The dashboard supports one reviewer. Its login limiter runs in process. Citation checks establish provenance, while factual support and coverage require separate evaluation. In a live replay of one Bluetooth email, v2 passed citation validation in 3 of 10 drafts and v3 in 5 of 10. These counts describe repeated generations for one input.

Planned work includes evaluating a bounded citation correction, measuring groundedness on independently labeled natural drafts, and verifying the hosted review workflow. The repository contains a Render configuration and [deployment checklist](DEPLOY.md). Phase 3 and Phase 4 hosted CI have passed; public application deployment remains unverified.
