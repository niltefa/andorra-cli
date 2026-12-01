# Self-hosted Overpass (OSM) for andorra-cli

andorra-cli's `places` tools (restaurant/POI search, `aparcaments`, `salut_centres`,
`gimnasos`, waste/recycling points...) query the [Overpass API](https://wiki.openstreetmap.org/wiki/Overpass_API).
By default they use the public Overpass mirrors, which are shared infrastructure
and can be slow (10–90 s) or return `502`s under load.

Because every one of these queries only ever touches **Andorra**, you can run a
tiny dedicated Overpass loaded with just the Andorra extract. It answers the same
queries in **under 2 seconds**. andorra-cli uses it automatically once you point
`ANDORRA_OVERPASS_URL` at it, and **falls back to the public mirrors** if it is
ever unreachable — so self-hosting is a pure speed win with no new single point of
failure.

> This is entirely optional. Without it, the OSM tools work fine against the
> public mirrors.

## Requirements

- Docker
- `curl`
- ~250 MB of disk (the Andorra extract is ~4 MB; the built Overpass DB ~200 MB)

## One-time setup

```sh
# pick a working directory for the snapshot + DB
export OVERPASS_DIR=/srv/overpass-andorra
mkdir -p "$OVERPASS_DIR/db"
cp deploy/overpass/overpass_manage.sh "$OVERPASS_DIR/"
chmod +x "$OVERPASS_DIR/overpass_manage.sh"

# download + convert the extract and build the container
"$OVERPASS_DIR/overpass_manage.sh" refresh
"$OVERPASS_DIR/overpass_manage.sh" status
```

`refresh` downloads the Andorra extract from OSM France, converts it to the
`.osm.bz2` the image expects (using the image's own `osmium`, so you need no extra
tools), then (re)creates the container with a clean import. `status` should then
show the container `healthy` and a node count around half a million.

## Wire it into andorra-cli

Point the OSM tools at your instance via one environment variable. For the MCP
server (e.g. in your `mcp_config.json` `env` block) or the CLI:

```sh
ANDORRA_OVERPASS_URL=http://127.0.0.1:12345/api/interpreter
```

When set, this host is added to the HTTP allowlist automatically and tried first;
the public mirrors remain as fallback. See `andorra_cli/packs/places.py` and
`andorra_cli/core/config.py`.

## Keep it fresh and healthy (cron)

The snapshot is static (OSM data for Andorra changes slowly). A monthly refresh is
plenty, plus a lightweight watchdog that restarts/recreates the container if it
ever goes down:

```cron
# monthly snapshot refresh (1st of the month, 04:30)
30 4 1 * * OVERPASS_DIR=/srv/overpass-andorra /srv/overpass-andorra/overpass_manage.sh refresh >/dev/null 2>&1

# watchdog: ensure it is up and answering (every 10 min)
*/10 * * * * OVERPASS_DIR=/srv/overpass-andorra /srv/overpass-andorra/overpass_manage.sh ensure >/dev/null 2>&1
```

- `refresh` is **safe**: it downloads/converts into a temp dir and only promotes
  the new snapshot on success, so a failed download never corrupts the running one.
- `ensure` is a **watchdog**: silent while the endpoint answers; it starts the
  container if stopped, or recreates it from the on-disk snapshot if it has gone
  missing. Activity is logged to `overpass.log` (auto-rotated).

## Configuration

All optional, via environment variables:

| Variable | Default | Purpose |
|---|---|---|
| `OVERPASS_DIR` | script's directory | snapshot + DB working dir |
| `OVERPASS_BIND` | `127.0.0.1:12345` | host bind for the API |
| `OVERPASS_NAME` | `overpass-andorra` | container name |
| `OVERPASS_IMAGE` | `wiktorn/overpass-api:latest` | Overpass image |
| `OVERPASS_PBF_URL` | Andorra extract (OSM France) | source extract |

## Credits

- Overpass container image: [`wiktorn/overpass-api`](https://github.com/wiktorn/Overpass-API)
- Andorra extract: [OSM France extracts](https://download.openstreetmap.fr/extracts/europe/)
- Data © OpenStreetMap contributors, [ODbL](https://www.openstreetmap.org/copyright).
