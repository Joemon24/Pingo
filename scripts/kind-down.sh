#!/bin/sh
# Deletes this demo cluster, including its local PostgreSQL PVC data.
set -eu
ROOT=$(CDPATH= cd -- "$(dirname -- "$0")/.." && pwd)
KIND=${KIND:-kind}
if [ "${CONFIRM_DELETE:-}" != pingo-local ]; then
  echo 'This deletes pingo-local and its database. Set CONFIRM_DELETE=pingo-local only after review.' >&2
  exit 1
fi
"$KIND" delete cluster --name pingo-local --kubeconfig "$ROOT/kube-state.tmp/config"
