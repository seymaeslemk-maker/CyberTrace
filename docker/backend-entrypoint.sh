#!/bin/sh
set -eu

if [ "$1" = gunicorn ]; then
  python -m app.bootstrap
fi
exec "$@"
