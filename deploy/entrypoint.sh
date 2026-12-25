#!/bin/sh
# Single-container Deplexo entrypoint: Nginx (public PORT) + Uvicorn (loopback).
set -eu

PORT="${PORT:-3000}"
case "$PORT" in
    ''|*[!0-9]*) echo "PORT must be numeric" >&2; exit 1 ;;
esac

UPSTREAM_PORT=8001
if [ "$PORT" = "$UPSTREAM_PORT" ]; then
    UPSTREAM_PORT=8002
fi

# Deplexo mounts a fresh writable /tmp at runtime; recreate nginx's temp dirs.
mkdir -p /tmp/nginx /tmp/edp_exports

sed -e "s/__PORT__/$PORT/g" -e "s/__UPSTREAM_PORT__/$UPSTREAM_PORT/g" \
    /app/deploy/nginx.conf.template > /tmp/edp-nginx.conf

# Startup migrations run before the API accepts traffic; credentials come from env only.
alembic upgrade head

nginx -c /tmp/edp-nginx.conf &
NGINX_PID=$!
uvicorn app.main:app --host 127.0.0.1 --port "$UPSTREAM_PORT" \
    --workers "${WEB_CONCURRENCY:-1}" &
UVICORN_PID=$!

TERMINATED=0
shutdown() {
    if [ "$TERMINATED" -eq 1 ]; then
        return
    fi
    TERMINATED=1
    kill -TERM "$NGINX_PID" "$UVICORN_PID" 2>/dev/null || true
    wait "$NGINX_PID" 2>/dev/null || true
    wait "$UVICORN_PID" 2>/dev/null || true
}
trap 'shutdown; exit 0' TERM INT HUP

while kill -0 "$NGINX_PID" 2>/dev/null && kill -0 "$UVICORN_PID" 2>/dev/null; do
    sleep 1
done
shutdown
exit 1
