#!/bin/sh
# Restore-if-empty, then run the API under Litestream (same pattern as traceability-matrix).
set -e
DB=/data/mail.db
APP="uvicorn app.main:app --host 0.0.0.0 --port 8080"
[ -n "$LITESTREAM_BUCKET" ] && export BUCKET_NAME="$LITESTREAM_BUCKET"
if [ -n "$BUCKET_NAME" ]; then
  [ -f "$DB" ] || litestream restore -if-replica-exists -config /etc/litestream.yml "$DB"
  exec litestream replicate -config /etc/litestream.yml -exec "$APP"
fi
exec $APP
