#!/usr/bin/env bash
# Starts or stops a throwaway PostgreSQL server for the conditions database,
# under build/pg, listening on localhost only. Prints the DSN on start.
#
#   scripts/pg_local.sh start   # then: export RATEKEEPER_PG_DSN=...
#   scripts/pg_local.sh stop
#
# Needs PostgreSQL 14 or later (apt-get install postgresql, brew install
# postgresql). When run as root, the server runs as the postgres user, which
# PostgreSQL requires.
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
DATA="$ROOT/build/pg"
PORT="${RATEKEEPER_PG_PORT:-54329}"

bindir() {
    if command -v pg_ctl >/dev/null 2>&1; then
        dirname "$(command -v pg_ctl)"
        return
    fi
    local d
    d="$(ls -d /usr/lib/postgresql/*/bin 2>/dev/null | sort -V | tail -1)"
    if [[ -z "$d" ]]; then
        echo "PostgreSQL not found; install it first" >&2
        exit 1
    fi
    echo "$d"
}

as_owner() {
    if [[ "$(id -u)" == "0" ]]; then
        su postgres -s /bin/bash -c "$*"
    else
        bash -c "$*"
    fi
}

BIN="$(bindir)"
case "${1:-}" in
    start)
        mkdir -p "$DATA"
        if [[ "$(id -u)" == "0" ]]; then chown postgres "$DATA"; fi
        if [[ ! -f "$DATA/PG_VERSION" ]]; then
            as_owner "'$BIN/initdb' -D '$DATA' -A trust -U postgres >/dev/null"
        fi
        as_owner "'$BIN/pg_ctl' -D '$DATA' -o \"-p $PORT -k /tmp -c listen_addresses=localhost\" -l '$DATA/server.log' -w start >/dev/null"
        echo "postgres://postgres@localhost:$PORT/postgres?sslmode=disable"
        ;;
    stop)
        as_owner "'$BIN/pg_ctl' -D '$DATA' -m fast -w stop >/dev/null"
        ;;
    *)
        echo "usage: $0 start|stop" >&2
        exit 2
        ;;
esac
