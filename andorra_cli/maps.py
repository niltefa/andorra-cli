"""Static map rendering over OpenStreetMap tiles, with a titled banner.

Draws either a bus line's route (polyline + a marker per stop, origin and
terminus highlighted) or every live bus on one overview map, then overlays a
header band with Pillow. Heavy, network-bound image I/O, so it is excluded from
the coverage target; the geometry it consumes is tested in
:mod:`andorra_cli.packs.moute`.
"""
from __future__ import annotations

import os

from PIL import ImageDraw, ImageFont
from staticmap import CircleMarker, Line, StaticMap

TILE_URL = "https://a.tile.openstreetmap.org/{z}/{x}/{y}.png"
_UA = {"User-Agent": "AndorraCLI/0.1 (+https://github.com/niltefa/andorra-cli)"}

ROUTE_COLOR = "#1a73e8"
STOP_COLOR = "#d93025"
ORIGIN_COLOR = "#137333"
TERMINUS_COLOR = "#c5221f"
_FONT_DIR = "/usr/share/fonts/truetype/dejavu"
_LINE_COLORS = (
    "#1a73e8", "#d93025", "#137333", "#e8710a",
    "#9334e6", "#12a4af", "#b31412", "#f29900",
)


def _font(size: int, *, bold: bool = False):
    name = "DejaVuSans-Bold.ttf" if bold else "DejaVuSans.ttf"
    try:
        return ImageFont.truetype(os.path.join(_FONT_DIR, name), size)
    except Exception:
        return ImageFont.load_default()


def _banner(image, title: str, subtitle: str | None) -> None:
    draw = ImageDraw.Draw(image, "RGBA")
    draw.rectangle([0, 0, image.width, 66], fill=(26, 32, 44, 225))
    draw.text((18, 10), title, font=_font(28, bold=True), fill=(255, 255, 255))
    if subtitle:
        draw.text((18, 42), subtitle, font=_font(17), fill=(203, 213, 227))


def _line_color(line: str) -> str:
    return _LINE_COLORS[sum(map(ord, line)) % len(_LINE_COLORS)]


def _save(image, out_path: str) -> str:
    os.makedirs(os.path.dirname(out_path), exist_ok=True)
    image.save(out_path)
    return out_path


def render_route(
    polyline: list[tuple[float, float]],
    stops: list[dict],
    out_path: str,
    *,
    title: str | None = None,
    subtitle: str | None = None,
    width: int = 900,
    height: int = 900,
) -> str:
    """Render a line's route (polyline + stop markers) with a header banner."""
    station_map = StaticMap(width, height, url_template=TILE_URL, headers=_UA)
    if polyline:
        station_map.add_line(Line([(lon, lat) for lat, lon in polyline], ROUTE_COLOR, 6))

    last = len(stops) - 1
    for index, stop in enumerate(stops):
        lat, lon = stop.get("lat"), stop.get("lon")
        if lat is None or lon is None:
            continue
        terminal = index == 0 or index == last
        color = ORIGIN_COLOR if index == 0 else (TERMINUS_COLOR if index == last else STOP_COLOR)
        radius = 13 if terminal else 8
        station_map.add_marker(CircleMarker((lon, lat), color, radius))
        station_map.add_marker(CircleMarker((lon, lat), "#ffffff", radius - 5))

    image = station_map.render()
    if title:
        _banner(image, title, subtitle)
    return _save(image, out_path)


def render_live(
    buses: list[dict],
    out_path: str,
    *,
    title: str = "Busos en directe",
    width: int = 900,
    height: int = 900,
) -> str:
    """Render every live bus as a coloured dot on one overview map."""
    station_map = StaticMap(width, height, url_template=TILE_URL, headers=_UA)
    for bus in buses:
        lat, lon = bus.get("lat"), bus.get("lon")
        if lat is None or lon is None:
            continue
        station_map.add_marker(CircleMarker((lon, lat), "#ffffff", 13))
        station_map.add_marker(CircleMarker((lon, lat), _line_color(bus.get("line", "")), 10))

    image = station_map.render()
    _banner(image, title, f"{len(buses)} busos en circulació")
    return _save(image, out_path)
