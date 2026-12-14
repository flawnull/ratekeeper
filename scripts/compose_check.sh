#!/usr/bin/env bash
# Smoke test for the Compose stack: the supervisor must reach the running
# state, close lumisections and write IOVs, and Prometheus must scrape it.
set -euo pipefail

status_url=http://127.0.0.1:8080/status
deadline=$((SECONDS + ${COMPOSE_CHECK_TIMEOUT_S:-120}))
min_ls=${COMPOSE_CHECK_MIN_LS:-80}

while :; do
  if status=$(curl -fsS "$status_url" 2>/dev/null); then
    state=$(python3 -c 'import json,sys; print(json.load(sys.stdin)["state"])' <<<"$status")
    ls=$(python3 -c 'import json,sys; print(json.load(sys.stdin)["last_closed_ls"])' <<<"$status")
    if [[ $state == running && $ls -ge $min_ls ]]; then
      break
    fi
  fi
  if ((SECONDS > deadline)); then
    echo "supervisor not running past LS $min_ls in time; last status: ${status:-none}" >&2
    docker compose logs --tail 30 >&2
    exit 1
  fi
  sleep 2
done
echo "status: $status"

run=$(python3 -c 'import json,sys; print(json.load(sys.stdin)["run"])' <<<"$status")
iovs=$(docker compose exec -T db psql -U postgres -tAc \
  "select count(*) from iovs where run = $run")
echo "IOVs recorded for run $run: $iovs"
((iovs >= 2)) || { echo "expected the configure IOV and at least one controller IOV" >&2; exit 1; }

curl -fsS http://127.0.0.1:8080/metrics | grep -m3 '^ratekeeper_' || {
  echo "no ratekeeper_ metrics on /metrics" >&2
  exit 1
}
# Prometheus scrapes every 5 s; wait for its first successful scrape.
health=unknown
while ((SECONDS <= deadline)); do
  health=$(curl -fsS 'http://127.0.0.1:9090/api/v1/targets?state=active' |
    python3 -c 'import json,sys; t=json.load(sys.stdin)["data"]["activeTargets"]; print(t[0]["health"] if t else "unknown")') || true
  [[ $health == up ]] && break
  sleep 2
done
echo "prometheus target: $health"
[[ $health == up ]]
echo "compose stack OK"
