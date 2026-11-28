#!/bin/sh
set -e

# The compose healthcheck already gates startup on Postgres; migrate is retried
# briefly anyway so `docker run` without compose also works.
attempts=0
until python manage.py migrate --noinput; do
  attempts=$((attempts + 1))
  if [ "$attempts" -ge 15 ]; then
    echo "Database not reachable, giving up." >&2
    exit 1
  fi
  echo "Migration failed, retrying in 2s..."
  sleep 2
done

exec gunicorn config.wsgi:application --bind 0.0.0.0:8000 --workers 3 --timeout 30
