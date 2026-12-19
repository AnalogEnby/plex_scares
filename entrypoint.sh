#!/bin/sh
# Startet als root, gibt /config an PUID:PGID und läuft dann mit diesen Rechten,
# damit die Untertitel-Dateien in den Film-Ordnern dem richtigen Benutzer gehören.
set -e
PUID="${PUID:-1000}"
PGID="${PGID:-1000}"
if [ "$(id -u)" = "0" ]; then
  mkdir -p "${CONFIG_DIR:-/config}"
  chown -R "$PUID:$PGID" "${CONFIG_DIR:-/config}" 2>/dev/null || true
  exec setpriv --reuid="$PUID" --regid="$PGID" --clear-groups "$@"
fi
exec "$@"
