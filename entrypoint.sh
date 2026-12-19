#!/bin/sh
# Starts as root, hands /config to PUID:PGID and then drops to that user, so the
# subtitle files written next to your movies belong to the right user.
set -e
PUID="${PUID:-1000}"
PGID="${PGID:-1000}"
if [ "$(id -u)" = "0" ]; then
  mkdir -p "${CONFIG_DIR:-/config}"
  chown -R "$PUID:$PGID" "${CONFIG_DIR:-/config}" 2>/dev/null || true
  exec setpriv --reuid="$PUID" --regid="$PGID" --clear-groups "$@"
fi
exec "$@"
