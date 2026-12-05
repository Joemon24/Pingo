# Deploy the draft-only Pingo demo

One Docker web service serves the dashboard and API. Supabase holds tickets, drafts,
reviews, and knowledge. Render's environment holds OAuth credentials. Use a **dedicated
demo Gmail account** and synthetic support messages. Keep `DRY_RUN=true` and
`DELIVERY_ENABLED=false` in every environment used below.

Render supports a Docker web service on **Free compute**. After 15 minutes without
inbound traffic it spins down, and the next request can take about a minute to wake it.
The container filesystem is ephemeral. The demo polls one inbox message per **Check Gmail**
click and provisions only the web service. The existing worker entry point is
`.venv/bin/python -m app.poller`; leave it stopped for the thin demo.

[Render Free limits](https://render.com/docs/free) · [Docker web services](https://render.com/hosting/docker) · [Blueprint reference](https://render.com/docs/blueprint-spec)

## 1. Prepare Supabase and test locally

Copy the environment template into a new checkout if necessary, then edit it privately.

```sh
uv sync --locked
test -f .env || cp .env.example .env
chmod 600 .env
```

In your demo Supabase project, open **Connect → Session pooler** and use the
PostgreSQL connection URI with your database password and `sslmode=require`.
Put it in `DATABASE_URL`. Use the same database on Render.

- For a **fresh** demo project, use `uv run --no-sync python -m scripts.migrate`.
  It applies all five SQL files in order and records their checksums.
- For an **existing** project, apply only migrations the database is missing.
  If you use the CLI, start with `bunx supabase migration list --linked`. SQL Editor
  runs can be absent from this history. Check what is present before applying more.
  Keep the existing data and do not rerun the table-creation migration. The new runner
  cannot automatically adopt a database previously migrated by hand; do not run it
  against that database until its migration history has been reconciled.

Seeding inserts missing articles and preserves existing content. Replacing maintained
articles requires the explicit `--overwrite` flag; do not use that flag during normal deployment.

```sh
uv run --no-sync python -m scripts.seed_knowledge_base
PINGO_LIVE_GROQ=0 uv run --no-sync --with pytest python -m pytest -q
```

Expected seed output is `Seeded up to 32 knowledge entries (existing entries preserved)`.
The default test run skips disposable PostgreSQL tests and the live provider test.
To include the real database suite, first pull `postgres:16-bookworm`, then run
`PINGO_POSTGRES_TESTS=1 PINGO_LIVE_GROQ=0 uv run --no-sync --with pytest python -m pytest -q`.
For a Docker check on your machine, start Docker
Desktop and run:

```sh
docker build -t pingo:m1 .
docker run --rm --env-file .env -e PORT=8000 -e DELIVERY_ENABLED=false -p 127.0.0.1:8000:8000 pingo:m1
```

Docker's env-file format uses plain `KEY=value` lines. Remove shell quoting around
older generated token values in the private env file before passing it to Docker.
In a second terminal, run the health and readiness checks in step 3 with
`BASE_URL=http://127.0.0.1:8000`.

The web service and poller fail startup when required provider/database/reviewer
settings are missing, `DRY_RUN` is false, `DELIVERY_ENABLED` is true, or the polling
interval is outside 1–3,600 seconds. Complete configuration before starting the app.
Readiness repeats these configuration checks and queries the schema/seed data;
it does not validate credentials with Google or Groq.

Gmail requests and token refresh transport have a 15-second socket timeout. The
transport does not retry or follow redirects; email sending explicitly uses zero
API retries. Database connections use a 5-second connect timeout, 10-second statement
timeout and 2-second lock timeout. These database session limits also apply to the
current migration and seed commands; larger future migrations need a deliberate
separate migration budget.

The optional poller handles SIGTERM/SIGINT with a stop event, starts at most one item
per tick, and finishes the current item before exiting. A POSIX 180-second tick
deadline interrupts stalled work; failure bookkeeping can then take a further bounded
database operation. Allow at least 210 seconds of stop grace when deploying this
worker (for example Docker's `--stop-timeout 210`). The worker targets Linux/macOS,
not native Windows. This guide still provisions only the web service.

## 2. Configure Google and Render

1. In Google Cloud, enable **Gmail API**. Under Google Auth Platform, configure the
   external consent screen and add the dedicated Gmail address as a test user.
   Request the `https://www.googleapis.com/auth/gmail.modify` scope. Create an OAuth
   client of type **Web application**. Keep the ID and secret in your private local
   `.env` and Render environment. A refresh token is tied to its OAuth client.
2. Publish the reviewed commits to a GitHub repository you own. If the checkout has
   no remote, create the empty GitHub repository first, then run:

   ```sh
   export GITHUB_REPO_URL='https://github.com/YOUR_ACCOUNT/YOUR_REPO.git'
   git remote add origin "$GITHUB_REPO_URL"
   git push -u origin HEAD
   ```

   For an existing remote, check `git remote -v` and publish the reviewed branch there.
   In GitHub **Actions → Pingo checks**, confirm the test and image-build steps for
   the commit Render will deploy.
3. In Render choose **New → Blueprint**, select that repository and branch, and
   review `render.yaml`. Confirm **Free** compute and apply. Fill the table below.
   If Render asks for a token before the callback URL exists, use
   `pending-authorization` temporarily. Keep delivery disabled. After the first
   deploy, copy the exact HTTPS web-service URL shown in Render.

| Variable | Purpose | Secret |
| --- | --- | --- |
| `DATABASE_URL` | TLS Supabase PostgreSQL session-pooler connection | Yes |
| `GROQ_API_KEY` | Groq classifier and reply calls | Yes |
| `GOOGLE_CLIENT_ID` | ID of the Google OAuth web client | No |
| `GOOGLE_CLIENT_SECRET` | Google OAuth web client secret | Yes |
| `GOOGLE_REFRESH_TOKEN` | Durable Gmail credential stored as a Render secret | Yes |
| `GOOGLE_REDIRECT_URI` | Exact hosted HTTPS callback URL | No |
| `DASHBOARD_USERNAME` | Single reviewer login, default `admin` | No |
| `DASHBOARD_PASSWORD` | Generated unique login password | Yes |
| `DRY_RUN` | Set to `true` for intake, drafts, and labels | No |
| `DELIVERY_ENABLED` | Set to `false` to refuse all delivery requests | No |
| `PORT` | Provided by Render, read by the container | No |
| `CLASSIFIER_MODEL` | Optional override, defaults to `groq:openai/gpt-oss-20b` | No |
| `AGENT_MODEL` | Optional override, defaults to `groq:openai/gpt-oss-120b` | No |
| `POLL_INTERVAL_SECONDS` | Optional for the separate worker only, default 60 | No |

4. Set the final callback URL using the exact service URL. For example, if Render
   assigned `https://pingo-support.onrender.com`, register
   **`https://pingo-support.onrender.com/oauth/gmail/callback`** as an
   **Authorized redirect URI** on the Google Web application client. Use your actual
   assigned hostname, including any suffix, with no trailing slash.
   Set this exact URI as `GOOGLE_REDIRECT_URI` in Render and save.

   ```sh
   export BASE_URL='https://YOUR-ACTUAL-SERVICE.onrender.com'
   export GOOGLE_REDIRECT_URI="$BASE_URL/oauth/gmail/callback"
   curl -fsS --max-time 120 "$GOOGLE_REDIRECT_URI"
   uv run --no-sync python -m scripts.get_refresh_token --hosted
   ```

   The callback returns a short instruction. In the consent browser select the
   dedicated account. Paste the redirected address into the script's hidden prompt.
   The local script checks state and completes the code exchange with PKCE. It
   writes the refresh token to the private local `.env`. Copy just that token
   privately into Render's `GOOGLE_REFRESH_TOKEN` secret and redeploy. Clear the
   clipboard and close the callback tab. Never include the redirect address after
   consent, the code, or tokens in screenshots or logs. The image's Uvicorn access
   log is disabled so it does not record OAuth callback query strings.

Google external apps in **Testing** receive refresh tokens that expire after seven
days for Gmail scopes. On expiry, repeat the local authorization step and update the
Render secret. A filesystem-only token would be lost on a Render restart or redeploy.
The previous local Desktop OAuth command remains available without `--hosted`.

[Google token expiration](https://developers.google.com/identity/protocols/oauth2#expiration) · [Google redirect URI rules](https://developers.google.com/identity/protocols/oauth2/web-server)

## 3. Run the post-deploy smoke check

```sh
curl -i --max-time 120 "$BASE_URL/live"
curl -i --max-time 120 "$BASE_URL/health"
curl -i --max-time 120 "$BASE_URL/ready"
curl -i --max-time 120 "$BASE_URL/"
```

Expect HTTP 200 with `{"status":"ok"}` from `/live` and `/health`, HTTP 200 with
`{"status":"ready"}` from `/ready`, and HTTP 401 from the dashboard without login.
All probes are public and require no reviewer credentials. Readiness returns 503 for
an unavailable database or missing schema/seed data; unsupported configuration prevents
startup. Render uses `/ready` for routing health, while `/live` remains the process-only
probe. None of these checks establishes live Google or Groq connectivity.

1. Open `$BASE_URL/` in a private window. Sign in, check that the case list loads,
   and confirm the sidebar shows **Delivery disabled**.
2. From a separate email account, send a fresh synthetic Bluetooth pairing request
   to the dedicated demo inbox. Click **Check Gmail**, then open the matching case.
   Confirm the draft, citations, and execution history are visible. If another inbox
   message is picked up first, continue with **Check Gmail** until the demo email
   appears. Use a second independently threaded email to exercise rejection.
3. Approve one draft and reject the other. In Render select **Manual Deploy →
   Deploy latest commit**. Reopen both cases and verify their review statuses and
   approved text survived. No send control should be visible.
4. Set `CASE_ID` to an approved demo case ID (available in the authenticated queue
   response). With delivery still disabled, verify refusal:

   ```sh
   export CASE_ID='REPLACE_WITH_NUMERIC_APPROVED_CASE_ID'
   curl -i -u admin -X POST -H 'X-Pingo-Action: dashboard' \
     "$BASE_URL/api/queue/$CASE_ID/send"
   ```

   Expect HTTP 409 and `{"detail":"Delivery is disabled"}`.
5. When ready to reauthorize the dedicated Gmail account, revoke this app's access
   in the demo account's Google Account third-party connections settings. Click
   **Check Gmail** and verify **Gmail connection expired, reauthorize**. Reauthorize
   using the command above, update the Render secret, redeploy, and verify inbox
   check recovers.

The five-attempt login lockout is shared by clients in one process. A bad client can
briefly lock out the reviewer, and restart clears the counter. Use the public HTTPS
URL with a strong unique password and only demo data.

Paste back the public URL, the health/ready/refusal status lines and bodies, the
GitHub Actions run URL, and the result of the ingest, review-persistence, banner,
and reauthorization checks. Leave credentials, callback query strings, and email
addresses out.
