#!/bin/sh
# Local demo only. No AWS calls, registry credentials or writes to ~/.kube.
set -eu
ROOT=$(CDPATH= cd -- "$(dirname -- "$0")/.." && pwd)
cd "$ROOT"
KIND=${KIND:-kind}
STATE="$ROOT/kube-state.tmp"
BUILDX_CONFIG="$ROOT/kube-buildx.tmp"
export BUILDX_CONFIG
KUBECONFIG="$STATE/config"
export KUBECONFIG
context=kind-pingo-local
ENV_FILE=${ENV_FILE:-.env.kind}
kube() { kubectl --context "$context" "$@"; }
command -v "$KIND" >/dev/null
command -v kubectl >/dev/null
docker info >/dev/null
if "$KIND" get clusters 2>/dev/null | grep -qx pingo-local; then
  echo 'Refusing to overwrite an existing pingo-local cluster. Inspect it first.' >&2
  exit 1
fi
if [ ! -f "$ENV_FILE" ] || ! git check-ignore -q -- "$ENV_FILE"; then
  echo 'Create the ignored .env.kind privately from k8s/secret.env.example first.' >&2
  exit 1
fi
case "$(uname -s)" in
  Darwin) mode=$(stat -f '%Lp' "$ENV_FILE");;
  Linux) mode=$(stat -c '%a' "$ENV_FILE");;
  *) echo 'Unsupported host' >&2; exit 1;;
esac
if [ "$mode" != 600 ]; then
  echo '.env.kind must have permissions 600.' >&2
  exit 1
fi
sha=$(sed -n 's/^    newTag: //p' k8s/kustomization.yaml)
case "$sha" in ''|*[!0-9a-f]*) echo 'Invalid pinned source SHA' >&2; exit 1;; esac
[ "${#sha}" -eq 40 ]
git cat-file -e "$sha^{commit}"
image="pingo:$sha"
arch=$(docker info --format '{{.Architecture}}')
case "$arch" in aarch64|arm64) arch=arm64;; x86_64|amd64) arch=amd64;; *) exit 1;; esac
# Build the exact committed source, not uncommitted files; no secrets enter context.
if [ "${BUILD_IMAGE:-1}" = 1 ]; then
  git archive "$sha" | docker buildx build --platform "linux/$arch" \
    --no-cache-filter runtime --provenance=false --load --tag "$image" -
fi
docker image inspect "$image" --format 'Local image content: {{.Id}}'
mkdir -p "$STATE"
"$KIND" create cluster --name pingo-local --config k8s/kind.yaml --kubeconfig "$KUBECONFIG" --wait 180s
"$KIND" load docker-image --name pingo-local "$image"
kube apply -f k8s/namespace.yaml
# Only object status reaches stdout; secret YAML never reaches a file or terminal.
kube -n pingo create secret generic pingo-secrets --from-env-file="$ENV_FILE" \
  --dry-run=client -o json | kube apply --server-side --field-manager=pingo-kind -f -
kube apply --dry-run=server -k k8s
kube apply -k k8s
kube -n pingo wait --for=condition=complete job/pingo-migrate --timeout=600s
kube -n pingo wait --for=condition=complete job/pingo-seed --timeout=600s
kube -n pingo rollout status deployment/pingo-web --timeout=300s
kube -n pingo rollout status deployment/pingo-poller --timeout=300s
kube -n pingo get pods
printf '%s\n' 'Ready. Access only with:' \
  "KUBECONFIG=$KUBECONFIG kubectl --context $context -n pingo port-forward --address 127.0.0.1 service/pingo-web 18050:8000"
