#!/bin/sh
set -eu

CONFIG_PATH="/data/options.json"
TIMEZONE="Europe/Lisbon"
BACKUP_INTERVAL_HOURS=24
BACKUP_RETENTION=10
APP_VERSION="${SAVGTRACKER_APP_VERSION:-unknown}"

if [ -f "$CONFIG_PATH" ]; then
    TIMEZONE="$(python3 -c 'import json,sys; print(json.load(open(sys.argv[1])).get("timezone") or "Europe/Lisbon")' "$CONFIG_PATH")"
    BACKUP_INTERVAL_HOURS="$(python3 -c 'import json,sys; print(json.load(open(sys.argv[1])).get("backup_interval_hours",24))' "$CONFIG_PATH")"
    BACKUP_RETENTION="$(python3 -c 'import json,sys; print(json.load(open(sys.argv[1])).get("backup_retention",10))' "$CONFIG_PATH")"
fi

export TZ="$TIMEZONE"
export SAVGTRACKER_TIMEZONE="$TIMEZONE"
export SAVGTRACKER_BACKUP_DIR="/config/backups"
export SAVGTRACKER_ARTWORK_DIR="/config/artwork"
export SAVGTRACKER_EXPORT_DIR="/config/exports"
export SAVGTRACKER_BACKUP_INTERVAL_HOURS="$BACKUP_INTERVAL_HOURS"
export SAVGTRACKER_BACKUP_RETENTION="$BACKUP_RETENTION"
export SAVGTRACKER_INGRESS_ONLY="${SAVGTRACKER_INGRESS_ONLY:-true}"
export SAVGTRACKER_DATABASE_URL="postgresql+asyncpg://savgtracker@127.0.0.1:5432/savgtracker"
export POSTGRES_DB="savgtracker"
export POSTGRES_USER="savgtracker"
export POSTGRES_HOST_AUTH_METHOD="trust"
export PGDATA="/data/postgres"

mkdir -p /data "$PGDATA" /config/artwork /config/backups /config/exports

echo "============================================================"
echo "  SAVG TRACKER HA"
echo "  Version: $APP_VERSION"
echo "  Timezone: $TIMEZONE"
echo "============================================================"
echo "$(date '+%Y/%m/%d %H:%M:%S') savgtracker-ha $APP_VERSION starting..."

docker-entrypoint.sh postgres -c listen_addresses=127.0.0.1 &
DB_PID=$!

shutdown() {
    echo "Stopping SAVG Tracker services..."
    if [ -n "${APP_PID:-}" ]; then
        kill -TERM "$APP_PID" 2>/dev/null || true
        wait "$APP_PID" 2>/dev/null || true
    fi
    kill -TERM "$DB_PID" 2>/dev/null || true
    wait "$DB_PID" 2>/dev/null || true
}
trap shutdown EXIT INT TERM

attempt=0
until pg_isready -h 127.0.0.1 -p 5432 -U savgtracker -d savgtracker >/dev/null 2>&1; do
    attempt=$((attempt + 1))
    if [ "$attempt" -ge 60 ]; then
        echo "PostgreSQL did not become ready in time."
        exit 1
    fi
    sleep 2
done

echo "$(date '+%Y/%m/%d %H:%M:%S') PostgreSQL is ready."
alembic -c /opt/savgtracker/alembic.ini upgrade head

uvicorn app.main:app \
    --app-dir /opt/savgtracker \
    --host 0.0.0.0 \
    --port 8000 \
    &
APP_PID=$!

wait "$APP_PID"
