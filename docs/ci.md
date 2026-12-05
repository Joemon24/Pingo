# CI and image publishing

**Hosted workflow: UNVERIFIED.** The workflow has not been pushed or run on GitHub during this work. Local results below are not hosted CI results. GHCR login, actual package visibility, artifact transfer and hosted caching remain unverified until a real run is supplied.

## What happens

```mermaid
flowchart LR
  T[Test with PostgreSQL] --> B[Build image archive]
  G[Scan full Git history] --> B
  B --> S[Trivy scan]
  S --> P[Publish same archive on trusted pushes]
```

| Job | What it proves or enforces |
| --- | --- |
| `test` | Runs the full Python suite, including real PostgreSQL integration tests, plus TypeScript CI-policy tests. |
| `gitleaks` | Fetches full history and scans all reachable refs with redaction. A finding fails the job. |
| `build` | Builds a linux/amd64 image once, exports a tar archive and records its SHA-256 checksum. |
| `scan` | Verifies the archive checksum, retains every Trivy finding as JSON, then fails for HIGH/CRITICAL findings that have fixes. |
| `publish` | Downloads that same artifact ID, checks the checksum and private-package policy, and pushes a full commit-SHA tag without rebuilding. |

Tests and history scanning must both pass before building. A failed scan prevents publishing. Pull requests, including forks, can test/build/scan but never publish. There is no `pull_request_target` trigger. Push-triggered publication is restricted to `Joemon24/Pingo` on `deployment` or `main`.

Only `publish` receives `packages: write`; other jobs have read-only repository access. Checkout does not persist Git credentials. No personal token or cloud credential is required. GHCR authentication uses the job's `GITHUB_TOKEN`; the workflow never puts it in a URL. No actual publishing command was run locally.

## PostgreSQL tests

The CI service starts PostgreSQL 16 with the database `pingo_ci_test`, temporary in-memory storage, a dedicated test label and a loopback-only port. Its throwaway CI configuration uses local trust authentication; this is deliberately not a production database configuration.

The fixture takes the service's Docker container ID, not a supplied connection URL. It verifies a valid ID, the test label, temporary storage, running state and loopback binding. The only accepted base database names are `pingo_test` and `pingo_ci_test` on `127.0.0.1`; URL query/fragment overrides are rejected. Each test creates and drops its own randomly named database inside that disposable server. `DATABASE_URL` is never used to select the integration-test server. The existing self-created-container mode remains available locally.

Pytest is pinned in `uv.lock`; CI uses `uv sync --locked`, then runs:

```sh
PINGO_POSTGRES_TESTS=1 PINGO_LIVE_GROQ=0 uv run --no-sync python -B -m pytest -p no:cacheprovider -q
bun test tests/ci.test.ts
```

In hosted CI the service container ID is also supplied. Locally, leaving that ID unset uses the original disposable-container mode. To reproduce service mode, create a PostgreSQL container with the same label, tmpfs, database and loopback settings as the workflow, then supply its ID as `PINGO_POSTGRES_SERVICE_CONTAINER`. Unmarked, persistent, non-loopback or non-test database targets are rejected.

## Pinned inputs and caches

Every `uses:` action is pinned to a full 40-character commit, with a release-version comment. Bun and uv tool versions are explicit. Scanner archives are versioned and verified against SHA-256 values recorded from their official release checksums before extraction; there is no `curl | sh` installer.

The Python base image, uv copy source and PostgreSQL CI service use multi-platform manifest digests. Docker selects the correct platform from that immutable index. The publish artifact is explicitly linux/amd64; the local image scan used that same platform on an ARM Mac.

The image has a dependency-build stage and a runtime stage. uv/uvx stay in the build stage. The runtime contains the locked virtualenv and application, runs as a non-root account, and removes unused pip/ensurepip code. Distro security packages are updated during the build; `--no-cache-filter runtime` forces that stage to refresh instead of reusing an old apt-update layer. Dependency layers can still be cached. Thus the base is immutable, but apt repository contents can still change between builds. The exact scanned archive is reused for publishing to avoid a second build selecting different package updates.

uv downloads are cached against `uv.lock`. Docker build layers use a local BuildKit cache restored/saved by Actions. Trivy caches its vulnerability database, while retaining its normal database freshness checks. A cache is an optimization, not permission to skip tests or scanning.

### Updating a digest or tool

1. Look up the desired official image tag using `docker buildx imagetools inspect`, or the action's release tag through its upstream repository. Verify the digest/commit rather than copying an unverified identifier.
2. Change the readable version and immutable digest/commit together. Python's two `FROM` lines must remain aligned. Update scanner archive checksums when changing scanner versions.
3. Run the full tests, build the target-platform image, and scan the exported archive again. Review all findings, not only the pass/fail summary.
4. Commit the update for review. No workflow updates pins automatically and nothing here pushes source changes.

The pinned input can become vulnerable later. A digest is reproducibility evidence, not evidence that an image stays secure forever.

## Scans and findings

```sh
bun scripts/ci-tools.ts gitleaks tools.tmp
tools.tmp/gitleaks git --redact=100 --no-banner --log-level error --log-opts=--all --exit-code 1 .

bun scripts/ci-tools.ts trivy tools.tmp
tools.tmp/trivy image --input artifacts.tmp/image.tar --scanners vuln --ignorefile /dev/null \
  --format json --output artifacts.tmp/trivy-all.json --exit-code 0 --no-progress
tools.tmp/trivy image --input artifacts.tmp/image.tar --scanners vuln --ignorefile /dev/null \
  --ignore-unfixed --severity HIGH,CRITICAL --exit-code 1 --no-progress
```

The first Trivy command is for reporting, not approval: it records all severities and includes unfixed issues. The second is the requested gate. Both use `/dev/null` as the ignore file. The current local gate passes after the fixes listed in [image-findings.md](image-findings.md); unresolved distro findings remain visible there. Hosted scan reports are retained for seven days, including on a failed gate.

The original full-history Gitleaks run found two false positives:

| Commit | File and line | Verified reason |
| --- | --- | --- |
| `0cdf930851dccef81ffb2a0a5e3e853ff9600de9` | `.env.example:11` | Empty password assignment followed by the non-secret banner flag. |
| `0576a0f6ab44f0bfdeff8b68e06dfe3285e3c009` | `scripts/.env.example:10` | Empty password assignment in a template. |

`.gitleaksignore` contains only those exact historical fingerprints, with written reasons. It excludes no whole file, credential rule or future commit. The follow-up full-history scan reported no remaining findings. No history was rewritten. This does not prove that every possible secret format is detectable.

## Private GHCR publishing

Successful trusted pushes produce `ghcr.io/joemon24/pingo:<full-commit-sha>`. There is no `latest` tag. This tag identifies the source revision; the registry digest identifies the immutable image content. Do not treat tags themselves as immutable registry objects.

Before publishing, the helper checks existing package visibility through GitHub's API. An existing public/internal package, missing visibility, denied access or API error blocks the job. A preflight 404 permits first creation because GitHub documents new GHCR packages as private by default. After the push, the helper requires an explicit `private` response; 404 is then a failure. Permission to write packages does not set their visibility.

Do not change the package to public in GitHub's UI. The workflow checks visibility before/after each publish; it cannot prevent an administrator changing it outside the workflow or eliminate a concurrent administrator race. If an existing package is not linked to this repository, its Actions access may need to be granted in package settings. Inherited repository permissions and visibility are different settings; review package access as well as the private visibility flag. No package setting has been changed or verified during this work.

GitHub references: [container defaults and GITHUB_TOKEN](https://docs.github.com/en/packages/working-with-a-github-packages-registry/working-with-the-container-registry), [package access and visibility](https://docs.github.com/en/packages/learn-github-packages/configuring-a-packages-access-control-and-visibility), [package API](https://docs.github.com/en/rest/packages/packages). Trivy flags: [image command reference](https://trivy.dev/docs/latest/references/configuration/cli/trivy_image/).

## Local evidence and hosted status

| Check | Local result |
| --- | --- |
| Full Python suite, original disposable mode | 164 passed / 1 skipped |
| Full Python suite, guarded service mode | 164 passed / 1 skipped |
| TypeScript policy/privacy checks | 9 passed |
| actionlint 1.7.12 | Passed workflow validation |
| Gitleaks 8.30.1, non-shallow reachable history | 2 verified false positives; 0 remaining after exact historical fingerprints |
| linux/amd64 Buildx image | Built and exported successfully |
| Trivy 0.77.0, initial image | 12 fixable HIGH findings; gate failed as intended |
| Trivy 0.77.0, rebuilt image | 0 fixable HIGH/CRITICAL; gate passed; other findings retained |
| Hosted jobs, cache transfer, GITHUB_TOKEN/GHCR/private package | **UNVERIFIED** |

The one skipped test is the live Groq test. One existing event-loop deprecation warning remains. No GitHub workflow run, fork PR or registry push was executed locally. The README badge is explicitly marked unverified for this change until a real hosted run is reviewed.

The workflow's exact build, archive-hash, archive-verification and two Trivy command
blocks were also executed locally at `df19ee3`. The first BuildKit cache import was
an expected cold-cache miss; cache export succeeded. One scanner-install replay
failed while the Mac had roughly 248 MiB free disk space. After removing only this
task's superseded image archives/exported cache, installation and both exact scan
commands passed. The failed attempt is not counted as a pass. The Trivy database
cache alone occupied about 1.8 GiB during this run.

The rebuilt runtime also passed local migration/seed commands and HTTP checks
(`/live` 200, `/ready` 200, dashboard 401) against disposable PostgreSQL, running as
the `pingo` account. Provider values were placeholders, so this is not live Gmail
or Groq verification. Temporary test services, builder state and scan caches were
removed after verification. The full finding inventory remains in `image-findings.md`.
