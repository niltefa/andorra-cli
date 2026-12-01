#!/usr/bin/env bash
#
# Manage a dedicated, Andorra-only Overpass API container that serves the OSM
# tools of andorra-cli (places_search, aparcaments, salut_centres, gimnasos...).
#
# WHY: the public Overpass mirrors are shared infrastructure and can be slow
# (10-90 s) or return 502s. A local instance loaded with just the Andorra
# extract answers the same queries in well under 2 seconds. andorra-cli uses it
# automatically when you point ANDORRA_OVERPASS_URL at it, and falls back to the
# public mirrors if it is ever unreachable (see andorra_cli/packs/places.py).
#
# Commands:
#   overpass_manage.sh refresh   Download a fresh OSM extract, convert it and
#                                rebuild the container (clean import). Run monthly.
#   overpass_manage.sh ensure    Health-check the endpoint; start the container
#                                if it is stopped, or recreate it from the
#                                on-disk snapshot if it has gone missing. Run as a
#                                periodic watchdog.
#   overpass_manage.sh status    Print container state and the snapshot node count.
#
# Configuration (environment variables, all optional):
#   OVERPASS_DIR    data/working dir (default: this script's directory)
#   OVERPASS_BIND   host bind for the API (default: 127.0.0.1:12345)
#   OVERPASS_NAME   container name       (default: overpass-andorra)
#   OVERPASS_IMAGE  image                (default: wiktorn/overpass-api:latest)
#   OVERPASS_PBF_URL  source extract     (default: Andorra extract from OSM France)
#
# After the container is up, wire it into andorra-cli by exporting, for the MCP
# server or CLI:
#   ANDORRA_OVERPASS_URL=http://127.0.0.1:12345/api/interpreter
#
# The download/convert step runs in a temp dir and only promotes the new snapshot
# on success, so a network failure never leaves a half-written snapshot behind.
set -euo pipefail

DIR=${OVERPASS_DIR:-"$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"}
BIND=${OVERPASS_BIND:-127.0.0.1:12345}
CONTAINER=${OVERPASS_NAME:-overpass-andorra}
IMAGE=${OVERPASS_IMAGE:-wiktorn/overpass-api:latest}
PBF_URL=${OVERPASS_PBF_URL:-https://download.openstreetmap.fr/extracts/europe/andorra.osm.pbf}

LOG="$DIR/overpass.log"
# [out:json];out count;  -- minimal query, just proves the server answers.
CHECK_URL="http://${BIND}/api/interpreter?data=%5Bout%3Ajson%5D%3Bout%20count%3B"
# node count inside the Andorra bbox -- proves the snapshot actually loaded.
COUNT_URL="http://${BIND}/api/interpreter?data=%5Bout%3Ajson%5D%3Bnode%2842.42%2C1.41%2C42.66%2C1.79%29%3Bout%20count%3B"

log() { echo "[$(date '+%F %T')] $*" | tee -a "$LOG"; }

rotate_log() {
  if [ -f "$LOG" ] && [ "$(wc -l <"$LOG")" -gt 2000 ]; then
    tail -n 1000 "$LOG" >"$LOG.tmp" && mv -f "$LOG.tmp" "$LOG"
  fi
}

# (Re)create the container with a clean import from the on-disk snapshot.
# Single source of truth for the container parameters.
recreate_container() {
  log "Recreating container $CONTAINER (clean import)..."
  docker rm -f "$CONTAINER" >/dev/null 2>&1 || true
  # The DB is written as root inside the container, so clean it with a throwaway
  # root container (the host user cannot remove those files).
  docker run --rm -v "$DIR/db:/db" --entrypoint sh "$IMAGE" \
    -c 'rm -rf /db/* /db/.[!.]* 2>/dev/null || true'
  docker run -d --name "$CONTAINER" --restart unless-stopped \
    -p "${BIND}:80" \
    -e OVERPASS_MODE=init \
    -e OVERPASS_META=no \
    -e OVERPASS_PLANET_URL=file:///planet/andorra.osm.bz2 \
    -e OVERPASS_RULES_LOAD=10 \
    -e OVERPASS_USE_AREAS=true \
    -e OVERPASS_ALLOW_DUPLICATE_QUERIES=no \
    -v "$DIR/andorra.osm.bz2:/planet/andorra.osm.bz2:ro" \
    -v "$DIR/db:/db" \
    "$IMAGE" >/dev/null
  log "Container started; importing (may take ~1-2 min)."
}

wait_until_ready() {
  local tries=${1:-60} i
  for ((i = 1; i <= tries; i++)); do
    if curl -fsS --max-time 15 "$CHECK_URL" 2>/dev/null | grep -q '"type"'; then
      return 0
    fi
    sleep 10
  done
  return 1
}

snapshot_nodes() {
  curl -fsS --max-time 25 "$COUNT_URL" 2>/dev/null |
    grep -o '"nodes": *"[0-9]*"' | grep -o '[0-9]*' || echo "?"
}

cmd_refresh() {
  rotate_log
  log "=== refresh: start ==="
  local tmp
  tmp=$(mktemp -d "$DIR/.refresh.XXXXXX")
  # shellcheck disable=SC2064
  trap "rm -rf '$tmp'" RETURN

  log "Downloading OSM extract..."
  if ! curl -fsSL --retry 3 --max-time 180 -o "$tmp/andorra.osm.pbf" "$PBF_URL"; then
    log "ERROR: download failed; keeping current snapshot. Aborting."
    return 1
  fi
  local sz
  sz=$(stat -c%s "$tmp/andorra.osm.pbf")
  if [ "$sz" -lt 1000000 ]; then
    log "ERROR: pbf suspiciously small ($sz bytes); keeping current. Aborting."
    return 1
  fi
  log "Downloaded ($sz bytes). Converting pbf -> osm.bz2 (image's osmium)..."
  if ! docker run --rm -v "$tmp:/w" --entrypoint osmium "$IMAGE" \
    cat /w/andorra.osm.pbf -o /w/andorra.osm.bz2 >/dev/null 2>&1; then
    log "ERROR: osmium conversion failed; keeping current. Aborting."
    return 1
  fi
  if [ ! -s "$tmp/andorra.osm.bz2" ]; then
    log "ERROR: empty bz2 after conversion; keeping current. Aborting."
    return 1
  fi

  mv -f "$tmp/andorra.osm.pbf" "$DIR/andorra.osm.pbf"
  mv -f "$tmp/andorra.osm.bz2" "$DIR/andorra.osm.bz2"
  log "Snapshot updated on disk."

  recreate_container
  if wait_until_ready 60; then
    log "=== refresh: OK ($(snapshot_nodes) nodes) ==="
  else
    log "=== refresh: WARN - endpoint did not answer in time; check 'docker logs $CONTAINER' ==="
    return 1
  fi
}

cmd_ensure() {
  rotate_log
  # Happy path: it answers -> do nothing (this is a watchdog, stay quiet).
  if curl -fsS --max-time 20 "$CHECK_URL" 2>/dev/null | grep -q '"type"'; then
    exit 0
  fi
  local state
  state=$(docker inspect -f '{{.State.Status}}' "$CONTAINER" 2>/dev/null || echo missing)
  case "$state" in
    running)
      log "ensure: container 'running' but not answering (import in progress?). No action."
      ;;
    missing)
      log "ensure: container absent. Recreating from on-disk snapshot..."
      if [ -s "$DIR/andorra.osm.bz2" ]; then
        recreate_container
      else
        log "ensure: ERROR no snapshot on disk; run 'refresh'."
      fi
      ;;
    *)
      log "ensure: container in state '$state'. Starting..."
      docker start "$CONTAINER" >/dev/null 2>&1 || log "ensure: 'docker start' failed."
      ;;
  esac
}

cmd_status() {
  local state
  state=$(docker inspect -f '{{.State.Status}} (health={{if .State.Health}}{{.State.Health.Status}}{{else}}n/a{{end}})' "$CONTAINER" 2>/dev/null || echo "missing")
  echo "container : $CONTAINER -> $state"
  echo "endpoint  : http://${BIND}/api/interpreter"
  echo "snapshot  : $(ls -l --time-style=+%F\ %T "$DIR/andorra.osm.bz2" 2>/dev/null | awk '{print $6" "$7" ("$5" bytes)"}')"
  echo "nodes     : $(snapshot_nodes)"
}

case "${1:-}" in
  refresh) cmd_refresh ;;
  ensure)  cmd_ensure ;;
  status)  cmd_status ;;
  *) echo "usage: $0 {refresh|ensure|status}" >&2; exit 2 ;;
esac
