# CI and image publishing

**Phase 3 and Phase 4 hosted workflows: VERIFIED.** Hosted CI passed, the GHCR package is private, and commit-SHA tags are published. The linked runs have successful conclusions and match the documented branches and commits. Phase 4 [CI #12 on main, commit `6d3483f`](https://github.com/Joemon24/Pingo/actions/runs/47517016597) passed all five jobs. These results do not establish cache hits in every job. The known image limitation remains **193 unfixed findings, including 47 HIGH**.

### Hosted run evidence

| Branch | Commit | Successful hosted run |
| --- | --- | --- |
| `deployment` | `1a0ec95` | [CI #2](https://github.com/Joemon24/Pingo/actions/runs/47508610946) |
| `main` | `05d9614` | [CI #4](https://github.com/Joemon24/Pingo/actions/runs/47508640898) |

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
| `test` | Runs the full pytest suite, including real PostgreSQL integration and CI-policy/privacy checks. |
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
```

In hosted CI the service container ID is also supplied. Locally, leaving that ID unset uses the original disposable-container mode. To reproduce service mode, create a PostgreSQL container with the same label, tmpfs, database and loopback settings as the workflow, then supply its ID as `PINGO_POSTGRES_SERVICE_CONTAINER`. Unmarked, persistent, non-loopback or non-test database targets are rejected.

## Pinned inputs and caches

Every `uses:` action is pinned to a full 40-character commit, with a release-version comment. The test environment uses Python 3.13 and an explicit uv version. CI helpers use the Ubuntu runner's existing Python 3 and its standard library; there is no additional language runtime. Scanner archives are versioned and verified against SHA-256 values recorded from their official release checksums before extraction. Only the expected regular-file binary is extracted, without executing downloaded installer scripts.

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
python3 scripts/ci_tools.py gitleaks tools.tmp
tools.tmp/gitleaks git --redact=100 --no-banner --log-level error --log-opts=--all --exit-code 1 .

python3 scripts/ci_tools.py trivy tools.tmp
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

Successful trusted pushes produce a full commit-SHA tag under `ghcr.io/joemon24/pingo`. There is no `latest` tag. This tag identifies the source revision; the registry digest identifies the immutable image content. Tags themselves are mutable registry references.

Before publishing, the helper checks existing package visibility through GitHub's API. An existing public/internal package, missing visibility, denied access or API error blocks the job. A preflight 404 permits first creation because GitHub documents new GHCR packages as private by default. After the push, the helper requires an explicit `private` response; 404 is then a failure. Permission to write packages does not set their visibility.

The package must remain private. The workflow checks visibility before/after each publish; it cannot prevent an administrator changing it outside the workflow or eliminate a concurrent administrator race. If an existing package is not linked to this repository, its Actions access may need to be granted in package settings. Inherited repository permissions and visibility are different settings. Phase 3 publication completed with a private GHCR package and commit-SHA tags; package settings were not changed during the local implementation.

GitHub references: [container defaults and GITHUB_TOKEN](https://docs.github.com/en/packages/working-with-a-github-packages-registry/working-with-the-container-registry), [package access and visibility](https://docs.github.com/en/packages/learn-github-packages/configuring-a-packages-access-control-and-visibility), [package API](https://docs.github.com/en/rest/packages/packages). Trivy flags: [image command reference](https://trivy.dev/docs/latest/references/configuration/cli/trivy_image/).

## Local evidence and hosted status

| Check | Local result |
| --- | --- |
| Full Python suite, original disposable mode | 177 passed / 1 skipped (21.46s) |
| Full Python suite, guarded service mode | 177 passed / 1 skipped (16.43s) |
| CI-policy/privacy checks | Included in pytest; previous separate checks ported without removing their assertions |
| actionlint 1.7.12 | Passed workflow validation |
| Gitleaks 8.30.1, non-shallow reachable history | 2 verified false positives; 0 remaining after exact historical fingerprints |
| linux/amd64 Buildx image | Built and exported successfully |
| Trivy 0.77.0, initial image | 12 fixable HIGH findings; gate failed as intended |
| Trivy 0.77.0, rebuilt working-tree image | 0 fixable HIGH/CRITICAL; gate passed. All 193 unfixed findings retained: 47 HIGH, 62 MEDIUM, 72 LOW, 12 UNKNOWN; 0 CRITICAL |
| Phase 3 hosted CI, GHCR private package, SHA tags | **VERIFIED**; linked runs #2 and #4 passed; individual cache hits not independently checked |

The one skipped test in the Phase 3 local suite is the live Groq test. One existing event-loop deprecation warning remains. Local validation did not trigger hosted workflows or registry pushes. The linked hosted runs verify Phase 3 and Phase 4 CI; CI for subsequent Kubernetes changes remains UNVERIFIED until pushed and run.

The CI-helper port was verified from the uncommitted working tree based on
`8fa6f0e`: both full-suite modes above, scanner downloads with checksum checks,
actionlint, full-history Gitleaks, and the workflow's build/hash/verification/scan
commands passed. The local image tag was `working-tree`, not a claimed commit
SHA. The existing nine policy/privacy checks are now pytest tests, with four
additional installer/toolchain checks. PyYAML 6.0.3 was already locked and is now
an explicit development dependency; the helper scripts use only the standard
library. Historical Gitleaks scanning covers committed history, not uncommitted
changes. The port was reviewed before committing and subsequently passed the linked hosted runs.

The workflow's exact build, archive-hash, archive-verification and two Trivy command
blocks were also executed locally at `df19ee3`. The first BuildKit cache import was
an expected cold-cache miss; cache export succeeded. One scanner-install replay
failed while the Mac had roughly 248 MiB free disk space. After removing only this
task's superseded image archives/exported cache, installation and both exact scan
commands passed. The failed attempt is not counted as a pass. The Trivy database
cache alone occupied about 1.8 GiB during this run.

The rebuilt runtime also passed local migration/seed commands and HTTP checks
(`/live` 200, `/ready` 200, dashboard 401) against disposable PostgreSQL, running as
the `pingo` account. Provider values were test-only configuration, so this is not live Gmail
or Groq verification. Temporary test services, builder state and scan caches were
removed after verification. The full finding inventory remains in `image-findings.md`.
