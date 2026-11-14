#!/usr/bin/env bash
# Local PostgreSQL helper for Ask Your Database (no Docker required).
# Uses the conda-installed postgresql in ./.venv.
set -euo pipefail

ROOT="$(cd "$(dirname "$0")/.." && pwd)"
export PGDATA="$ROOT/.pgdata"
export PGHOST=localhost
export PGPORT=5432
export PATH="$ROOT/.venv/Library/bin:$PATH"

BIN="$ROOT/.venv/Library/bin"

init() {
  if [ ! -d "$PGDATA" ]; then
    "$BIN/initdb" -D "$PGDATA" -U app --auth=trust --auth-local=trust -A trust
  fi
  if ! "$BIN/pg_ctl" -D "$PGDATA" -l "$PGDATA/logfile" -o "-p $PGPORT" start 2>/dev/null; then
    "$BIN/pg_ctl" -D "$PGDATA" -l "$PGDATA/logfile" -o "-p $PGPORT" -w start
  fi
}

seed() {
  # Create the database if it does not exist
  "$BIN/psql" -h "$PGHOST" -p $PGPORT -U app -d postgres -v ON_ERROR_STOP=1 \
    -c "CREATE DATABASE ask_your_db;" 2>/dev/null || true
  "$BIN/psql" -h "$PGHOST" -p $PGPORT -U app -d ask_your_db -v ON_ERROR_STOP=1 \
    -f "$ROOT/data/demo_db/init.sql"
  "$BIN/psql" -h "$PGHOST" -p $PGPORT -U app -d ask_your_db -v ON_ERROR_STOP=1 \
    -f "$ROOT/data/demo_db/seed.sql"
  "$BIN/psql" -h "$PGHOST" -p $PGPORT -U app -d ask_your_db -v ON_ERROR_STOP=1 \
    -f "$ROOT/data/demo_db/roles.sql"
}

stop() {
  "$BIN/pg_ctl" -D "$PGDATA" -m fast stop || true
}

status() {
  "$BIN/pg_ctl" -D "$PGDATA" status || true
}

case "${1:-}" in
  init) init ;;
  start) init ;;
  stop) stop ;;
  status) status ;;
  seed) seed ;;
  *)
    echo "Usage: $0 {init|start|stop|status|seed}"
    exit 1
    ;;
esac