#!/bin/sh
# Fault injection for the named disposable local cluster only.
set -eu
ROOT=$(CDPATH= cd -- "$(dirname -- "$0")/.." && pwd)
cd "$ROOT"
export KUBECONFIG="$ROOT/kube-state.tmp/config"
context=kind-pingo-local
kube() { kubectl --context "$context" -n pingo "$@"; }
[ "${CONFIRM_DRILLS:-}" = pingo-local ] || { echo 'Set CONFIRM_DRILLS=pingo-local after command review.' >&2; exit 1; }
case "$(kubectl --context "$context" config view --minify -o jsonpath='{.clusters[0].cluster.server}')" in
  https://127.0.0.1:*) ;; *) echo 'Refusing a non-loopback cluster API.' >&2; exit 1;;
esac
[ "$(kubectl --context "$context" get nodes -o jsonpath='{.items[0].metadata.name}')" = pingo-local-control-plane ]
forward_pid=
log_pid=
bad_image=0
cleanup() {
  [ -z "$forward_pid" ] || kill "$forward_pid" 2>/dev/null || :
  [ -z "$log_pid" ] || kill "$log_pid" 2>/dev/null || :
  kube scale statefulset/pingo-postgres --replicas=1 >/dev/null 2>&1 || :
  kube scale deployment/pingo-poller --replicas=1 >/dev/null 2>&1 || :
  if [ "$bad_image" = 1 ]; then kube rollout undo deployment/pingo-web >/dev/null 2>&1 || :; fi
}
trap cleanup EXIT HUP INT TERM
forward() {
  [ -z "$forward_pid" ] || { kill "$forward_pid" 2>/dev/null || :; wait "$forward_pid" 2>/dev/null || :; }
  kube port-forward --address 127.0.0.1 service/pingo-web 18050:8000 > "$ROOT/kube-forward.tmp" 2>&1 &
  forward_pid=$!
  for attempt in $(seq 1 60); do
    if curl -s --max-time 3 --fail http://127.0.0.1:18050/live >/dev/null; then return; fi
    sleep 1
  done
  echo 'Port-forward failed' >&2
  exit 1
}
ready() {
  kube rollout status "deployment/pingo-$1" --timeout=300s
  kube wait --for=condition=Ready pod -l "app=pingo-$1" --timeout=180s
}
probe() { curl -s --max-time 12 -o /dev/null -w '%{http_code}' "http://127.0.0.1:18050/$1"; }
fingerprint() {
  kube get pods -l 'app in (pingo-web,pingo-poller)' --sort-by=.metadata.name \
    -o jsonpath='{range .items[*]}{.metadata.name}{" "}{.metadata.uid}{" "}{.status.containerStatuses[0].restartCount}{"\n"}{end}'
}
ready web
ready poller
forward
[ "$(probe live)" = 200 ] && [ "$(probe ready)" = 200 ]
[ "$(probe metrics)" = 404 ]
echo 'BASELINE live=200 ready=200 public_metrics=404'

old_web=$(kube get pod -l app=pingo-web -o jsonpath='{.items[0].metadata.name}')
kube delete pod "$old_web" --wait=true --timeout=190s
ready web
new_web=$(kube get pod -l app=pingo-web -o jsonpath='{.items[0].metadata.name}')
[ "$old_web" != "$new_web" ]
forward
[ "$(probe ready)" = 200 ]
printf 'WEB_REPLACED old=%s new=%s ready=200\n' "$old_web" "$new_web"

poller=$(kube get pod -l app=pingo-poller -o jsonpath='{.items[0].metadata.name}')
in_tick=0
for attempt in $(seq 1 100); do
  # Test-only proxy 192.0.2.1:9999, state 02 = an actual in-flight TCP SYN.
  if kube exec "$poller" -c poller -- /bin/sh -c \
    'awk '\''$3=="010200C0:270F" && $4=="02" {found=1} END {exit !found}'\'' /proc/net/tcp' >/dev/null 2>&1; then
    in_tick=1
    break
  fi
  sleep 1
done
[ "$in_tick" = 1 ] || { echo 'No in-flight test proxy connection observed; shutdown-during-tick UNVERIFIED.' >&2; exit 1; }
echo 'POLLER_IN_TICK observed TCP SYN_SENT to test-only proxy'
kube logs "$poller" -c poller --follow > "$ROOT/kube-poller-shutdown.tmp" 2>&1 &
log_pid=$!
# Scale-to-zero prevents a replacement overlapping the terminating poller.
kube scale deployment/pingo-poller --replicas=0
kube delete pod "$poller" --ignore-not-found --wait=true --timeout=190s
wait "$log_pid" || :
log_pid=
grep '"event":"poller_stopped"' "$ROOT/kube-poller-shutdown.tmp"
echo 'POLLER_GRACEFUL_STOP verified, before replacement'
kube scale deployment/pingo-poller --replicas=1
ready poller

fingerprint > "$ROOT/kube-before-db.tmp"
kube scale statefulset/pingo-postgres --replicas=0
kube wait --for=delete pod/pingo-postgres-0 --timeout=120s
for sample in 1 2 3 4 5 6; do
  live=$(probe live)
  ready_code=$(probe ready)
  printf 'DATABASE_DOWN sample=%s live=%s ready=%s\n' "$sample" "$live" "$ready_code"
  [ "$live" = 200 ] && [ "$ready_code" = 503 ]
  sleep 10
done
fingerprint > "$ROOT/kube-after-db.tmp"
cmp "$ROOT/kube-before-db.tmp" "$ROOT/kube-after-db.tmp"
echo 'DATABASE_DOWN same web/poller pod UIDs and restart counts after 60 seconds'
kube scale statefulset/pingo-postgres --replicas=1
kube rollout status statefulset/pingo-postgres --timeout=180s
for attempt in $(seq 1 60); do
  if [ "$(probe ready)" = 200 ]; then break; fi
  sleep 2
done
[ "$(probe ready)" = 200 ]
echo 'DATABASE_RECOVERED ready=200'

original_image=$(kube get deployment/pingo-web -o jsonpath='{.spec.template.spec.containers[0].image}')
kube set image deployment/pingo-web web=pingo:deliberately-missing
bad_image=1
reason=
for attempt in $(seq 1 60); do
  reason=$(kube get pods -l app=pingo-web -o jsonpath='{.items[*].status.containerStatuses[*].state.waiting.reason}')
  case "$reason" in *ErrImageNeverPull*|*ImagePullBackOff*) break;; esac
  sleep 2
done
case "$reason" in *ErrImageNeverPull*|*ImagePullBackOff*) ;; *) echo 'Broken-image failure was not observed' >&2; exit 1;; esac
printf 'BAD_IMAGE observed=%s\n' "$reason"
kube rollout undo deployment/pingo-web
bad_image=0
ready web
[ "$(kube get deployment/pingo-web -o jsonpath='{.spec.template.spec.containers[0].image}')" = "$original_image" ]
forward
[ "$(probe ready)" = 200 ]
echo 'ROLLBACK_RECOVERED original image restored, ready=200'
kube get service -o custom-columns='NAME:.metadata.name,TYPE:.spec.type,PORTS:.spec.ports[*].port'
echo 'ALL_LOCAL_DRILLS_PASSED'
