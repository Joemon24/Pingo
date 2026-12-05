# Local Kubernetes

This is a single-node kind demo on Docker Desktop. PostgreSQL runs in a
StatefulSet with a 1 GiB PVC. It is not a production database or an AWS setup;
managed PostgreSQL on RDS is the planned AWS database. No AWS commands are used.

Phase 4 hosted CI passed on [main, commit 6d3483f, CI #12](https://github.com/Joemon24/Pingo/actions/runs/47517016597).
Hosted CI for the Kubernetes changes is UNVERIFIED until pushed and run. The
previous image scan retained 193 unfixed findings, including 47 HIGH; a green
scan gate does not mean vulnerability-free.

## Layout

```mermaid
flowchart LR
  Host[localhost port-forward] --> Web[ClusterIP web Service :8000]
  Web --> App[Web Deployment]
  App --> PG[(PostgreSQL StatefulSet and PVC)]
  Poller[One poller, Recreate] --> PG
  PG --> M[Migration Job]
  M --> S[Non-overwriting seed Job]
  S --> App
  S --> Poller
```

There is one `k8s/kustomization.yaml`, plain manifests, and a separate kind
cluster configuration in `k8s/kind.yaml`. No Helm or additional programming
language toolchain is required.

## Tools and image identity

`kind` creates Kubernetes nodes as Docker containers. `kubectl` talks to the
cluster API. `kubeconform` validates rendered resource schemas; it is not a
substitute for API-server admission or a runtime test.

The local tools used here are kind 0.31.0, kubectl 1.36.1 and kubeconform 0.8.0.
The node is Kubernetes 1.35.0 pinned by manifest digest in `k8s/kind.yaml`; client
and server differ by one minor version. Downloaded kind/kubeconform binaries are
checksum-verified against their official GitHub release asset digests and kept
in ignored `kube-tools.tmp/`. Nothing is installed globally by the scripts.

These installation commands were run on macOS ARM64 after approval. `kubectl`
was already installed and was verified with `kubectl version --client`:

```sh
mkdir -p kube-tools.tmp
curl -fL https://github.com/kubernetes-sigs/kind/releases/download/v0.31.0/kind-darwin-arm64 -o kube-tools.tmp/kind
printf '%s\n' '88bf554fe9da6311c9f8c2d082613c002911a476f6b5090e9420b35d84e70c5c  kube-tools.tmp/kind' | shasum -a 256 -c -
chmod 755 kube-tools.tmp/kind
curl -fL https://github.com/yannh/kubeconform/releases/download/v0.8.0/kubeconform-darwin-arm64.tar.gz -o kube-tools.tmp/kubeconform.tar.gz
printf '%s\n' 'f84f4dfbebf4a6b0b230385fa065a39ea35e02608c2b50d025dcf64775a69d67  kube-tools.tmp/kubeconform.tar.gz' | shasum -a 256 -c -
tar -xzf kube-tools.tmp/kubeconform.tar.gz -C kube-tools.tmp kubeconform
kube-tools.tmp/kind version
kube-tools.tmp/kubeconform -v
kubectl version --client
```

The digests above apply only to those macOS ARM64 assets. Other host platforms
require their corresponding official release assets/checksums; those installs
are UNVERIFIED here. Upstream guidance: [kind quick start](https://kind.sigs.k8s.io/docs/user/quick-start/)
and [Kubernetes security contexts](https://kubernetes.io/docs/tasks/configure-pod-container/security-context/).

The app image uses the full source commit SHA from `k8s/kustomization.yaml`.
`kind-up.sh` builds `git archive` of that exact commit, not the uncommitted work
tree, and records the local image content ID. The current source is
`6d3483f688ad5d3da84ac54c1c7c5b1d398e5f2c`. Native ARM is used on an ARM host;
amd64 on an amd64 host. This local rebuild is not the CI-published amd64 binary
and does not claim its registry digest. Distro updates can change build content,
so the source-SHA tag and local content digest serve different purposes.

The primary local path loads that image using `kind load docker-image` and uses
`imagePullPolicy: Never`; no registry credentials are stored in Kubernetes.
A pre-existing host image of the pinned tag can be used with `BUILD_IMAGE=0`.
Do not retag unrelated code as the pinned source. For a new application version,
update the full source SHA, rebuild and rerun both Jobs before starting the new
workloads. Existing Job objects do not rerun when an image tag changes.

Private GHCR pulls from inside the cluster and `imagePullSecret` are not
implemented. That alternative requires explicit approval and a read-only
`read:packages` credential, never a write token or committed token.

## Private configuration

Create the env file privately, without printing its values:

```sh
umask 077
test -f .env.kind || cp k8s/secret.env.example .env.kind
chmod 600 .env.kind
```

Fill every empty key using a dedicated demo account. `DATABASE_URL` must select
PostgreSQL user `pingo`, host `postgres`, port 5432 and database `pingo`; its
password must match `POSTGRES_PASSWORD`. Use a random hexadecimal database
password so URI escaping is unnecessary. The other fields are Google client ID,
client secret, refresh token, Groq key and dashboard password. Never reuse
production credentials. The default `.gitignore` excludes `.env.kind`.

The script refuses non-ignored env files and files without mode 600. It sends
Secret data directly through a pipe; it does not save generated Secret YAML or
print values. The underlying command is:

```sh
kubectl --kubeconfig kube-state.tmp/config --context kind-pingo-local -n pingo \
  create secret generic pingo-secrets --from-env-file=.env.kind \
  --dry-run=client -o json |
  kubectl --kubeconfig kube-state.tmp/config --context kind-pingo-local \
    apply --server-side --field-manager=pingo-kind -f -
```

A Kubernetes Secret is not encrypted merely because its API representation uses
base64. kind does not provide a production secret-management boundary or an
at-rest encryption configuration here. The local runtime also uses the initial
PostgreSQL schema-owner role, not a separate least-privilege database login.

## Start and access

Commands that install tools, create/change/delete a cluster, build/load images,
create Secrets or inject failures require review before execution.

```sh
KIND="$PWD/kube-tools.tmp/kind" sh scripts/kind-up.sh
```

The helper refuses to overwrite an existing `pingo-local` cluster. It puts
kubeconfig in ignored `kube-state.tmp/config`; it does not modify `~/.kube`.
Every kubectl call uses the `kind-pingo-local` context. It creates the namespace
and Secret, runs server-side dry-run, applies all 12 resources, waits for both
Jobs, and waits for both Deployments. On failure the local cluster is retained
for inspection; it is not silently destroyed.

Access the app only through a loopback port-forward:

```sh
export KUBECONFIG="$PWD/kube-state.tmp/config"
kubectl --context kind-pingo-local -n pingo port-forward --address 127.0.0.1 service/pingo-web 18050:8000
```

In another shell:

```sh
curl --fail http://127.0.0.1:18050/live
curl --fail http://127.0.0.1:18050/ready
```

The dashboard still requires reviewer authentication. There is no NodePort,
LoadBalancer or Ingress. Metrics port 9100 is not exposed by any Service or
Ingress; it is reachable only at pod addresses or by an explicitly requested pod
port-forward. This is not NetworkPolicy isolation: kind's default network plugin
does not enforce NetworkPolicy. Cluster peers can reach pod ports. No claim of
network isolation is made, and no Prometheus/Grafana deployment is added here.

## Ordering and security

Migration init containers wait for creation/readiness of `pingo-postgres-0`.
Seed init containers wait for migration Job creation/completion; seed runs
without `--overwrite`. Web and poller init containers wait for seed Job
creation/completion. Explicit Job waits, not YAML resource ordering, enforce
this dependency chain even when all manifests are applied together. A failed
migration/seed leaves later processes blocked instead of serving traffic.

The startup ServiceAccount can only get/list/watch the two named Jobs and the
one named PostgreSQL pod in the namespace. Its projected API token is mounted
only in init containers. Application, poller and database containers do not
receive a service-account token.

The namespace enforces restricted Pod Security for v1.35. Containers use numeric
non-root UIDs, RuntimeDefault seccomp, no privilege escalation, all capabilities
dropped, CPU/memory requests and limits, and read-only root filesystems. Only
bounded temporary directories and PostgreSQL's data/socket mounts are writable.
The web startup/liveness probes call `/live`; readiness calls `/ready`. Database
loss must remove readiness without triggering liveness restarts.

The poller has one replica, `Recreate`, and 180 seconds termination grace. Its
175-second item deadline reserves cleanup time. Its startup/liveness checks use
a TCP connection to the internal metrics listener, not database-backed readiness.
Recreate avoids overlap during
a normal Deployment rollout, but does not replace a distributed poll lock or
fence a process on an unreachable node. A replacement after manual pod deletion
can start while the old pod is terminating. Never force-delete a poller and
assume it has stopped. No multi-replica safety claim is made.

## Validation

```sh
kubectl kustomize k8s | kube-tools.tmp/kubeconform -strict -summary -kubernetes-version 1.35.0
kubectl --context kind-pingo-local apply --dry-run=server -k k8s
sh -n scripts/kind-up.sh scripts/kind-down.sh
PINGO_POSTGRES_TESTS=1 PINGO_LIVE_GROQ=0 uv run --no-sync python -B -m pytest -p no:cacheprovider -q
```

Feed kubeconform via stdin: its file-extension filtering can skip a `.tmp` file
and report zero validated resources. Only a run reporting all 12 resources is
counted as validation.

## Failure drills and results

All four local failure drills below were executed. Test-only local configuration
uses a generated database password and deliberately unusable provider values;
successful startup does not verify Gmail or Groq integration.
The proxy used for fault injection does not enable delivery; `DRY_RUN=true` and
`DELIVERY_ENABLED=false` remain enforced in the ConfigMap.

The repeatable drill command, after reviewing its pod deletion, scaling and
image-update commands, is:

```sh
CONFIRM_DRILLS=pingo-local sh scripts/kind-drills.sh
```

This helper refuses a non-loopback cluster API and checks the expected kind node
name. It opens only a loopback web Service port-forward. The poller drill first
requires an in-flight TCP SYN to the test-only proxy `192.0.2.1:9999`, then scales
the Deployment to zero and deletes the terminating pod with normal grace. Only
after its `poller_stopped` log and termination does the helper restore one
replica. It never force-deletes a poller or starts an overlapping replacement.

For this fault injection, the ignored test env file is `.env.kind.demo`, with
test-only provider values and `HTTPS_PROXY`/`HTTP_PROXY` pointing to that proxy;
`NO_PROXY` covers PostgreSQL, loopback and cluster service domains. The helper
does not read provider secrets. A normal env file without this controlled proxy
will not pass the shutdown-during-tick precondition.

The database drill scales the StatefulSet to zero, checks six samples over 60
seconds, compares web/poller UIDs and restart counters, then restores PostgreSQL.
The broken-image drill applies `pingo:deliberately-missing`, expects
`ErrImageNeverPull` because pull policy is Never, and runs `kubectl rollout undo`.
It checks that the original image and readiness return. Cleanup traps attempt
to restore replicas and undo a bad image if a drill fails. No failure is counted
as a pass; logs identify the last completed assertion.

### Executed setup checks

| Check | Real result |
| --- | --- |
| Phase 4 evidence commit | `c35c6b1`; existing suite 185 passed, 2 skipped, 1 warning in 23.78s |
| Tool installation | kind 0.31.0 and kubeconform 0.8.0 SHA-256 verified; existing kubectl 1.36.1 |
| Shell syntax | `sh -n` passed for lifecycle and drill helpers |
| Manifest schemas | 12 resources validated; 0 invalid/errors/skipped |
| API admission | `kubectl apply --dry-run=server -k k8s` accepted all 12 resources |
| Fresh startup | Both Jobs completed, web/poller/PostgreSQL ready, zero restarts |
| Ordering, UTC pod timestamps | PostgreSQL started 12:18:14; migration 12:18:18–19; seed 12:18:23–24; web/poller started 12:18:28 |
| Persistence | PostgreSQL PVC Bound, 1 GiB, ReadWriteOnce, local `standard` StorageClass |
| Runtime identity/filesystem | Web UID/GID 1000; root mount `ro`; no service-account token in running web container |
| Startup RBAC | Named seed Job read allowed; Secret read denied |
| Exposure | Only ClusterIP ports 8000 and 5432; no metrics Service or Ingress |
| Web pod deletion | Replacement pod became ready; `/ready` returned 200 |
| Poller termination during a tick | Actual in-flight proxy TCP SYN observed; `poller_stopped` logged before restoring one replica |
| PostgreSQL outage | Six samples over 60 seconds: `/live` 200 and `/ready` 503; identical web/poller UIDs and restart counts before/after |
| PostgreSQL recovery | Same PVC retained; `/ready` returned 200 without rerunning seed |
| Broken image and rollback | Missing tag produced `ErrImageNeverPull`; `kubectl rollout undo` restored the original image and readiness 200 |
| Full recreation | First cluster deleted; a fresh cluster/PVC completed both Jobs and both rollouts again, all pods zero restarts |
| Final teardown | Second cluster deleted successfully; no kind cluster left running |
| Existing pytest suite before the deployment commit | 185 passed, 2 skipped, 1 existing warning in 24.44s; live Groq and opt-in Compose alert drill skipped |

Selected real stdout and before/after restart counters are retained in
[kubernetes-results.txt](kubernetes-results.txt). The rollback emitted kubectl's
warning that `rollout undo` does not update a client-side apply annotation. The
restored image was explicitly checked against the original image; manifests
remain the declared source of truth for later applies. The warning was not
suppressed or counted as a separate validation pass.

The first ready snapshot was at pod age 67 seconds; the fresh-cluster snapshot
was at age 86 seconds. These are pod ages, not complete build/download timings.
During the second initialization, PostgreSQL briefly failed its startup probe
while initdb ran, then became ready without a restart within the probe budget.

The local ARM image manifest is
`sha256:4bd3458f224d3c13366768578b824eb089eb15f2353ae6463d287dd05da49eb4`;
web and poller report the matching image configuration digest
`sha256:2ca81dc977c4c51fc228e96896046e06f781f30f91125a3bd6009c2f4912bbbd`.
Manifest and configuration digests identify different image objects.

The first build attempt failed before cluster creation because Buildx attempted
to write activity metadata outside the sandbox. The helper now keeps Buildx
metadata in ignored `kube-buildx.tmp/`; the repeat succeeded. A kubeconform run
against a `.tmp` filename reported zero resources and is not counted as a pass;
the corrected stdin command validated all 12.

**UNVERIFIED:** hosted CI for Kubernetes changes; scanning this local ARM rebuild;
live Gmail/Groq success; RDS or any AWS deployment; backup/restore, multi-node
failures and production network isolation. The retained 193/47 scan limitation
refers to the previously scanned image, not a scan of this ARM rebuild.

## Teardown

This deletes the local cluster and PostgreSQL PVC data, not only running pods.
It does not delete unrelated clusters, Docker images or host files:

```sh
KIND="$PWD/kube-tools.tmp/kind" CONFIRM_DELETE=pingo-local sh scripts/kind-down.sh
```

Inspect and approve this command before running it. Recreating kind is not a
backup/restore test; no database backups, high availability or production
persistence guarantees are provided by this demo.
