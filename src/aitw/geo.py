"""Minimal TopoJSON reader and equirectangular projection.

Written once, in the standard library, because the brief has to open offline with
no tile server, no CDN and no map library. 110 m resolution gives roughly 10k
points for the whole world, which is small enough to inline as SVG paths.
"""

from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path

from .models import DATA_DIR

WORLD_TOPO = DATA_DIR / "cache" / "world_110m.json"

# Equirectangular, in map units rather than pixels: the whole globe is
# 1000 wide and 500 tall, so one degree is 1000/360 units on both axes.
VIEW_WIDTH = 1000.0
DEGREE = VIEW_WIDTH / 360.0
VIEW_HEIGHT = 180.0 * DEGREE

# The inhabited band. Cropping here removes the polar stretch that makes an
# equirectangular map unreadable, without hiding any market that matters.
CROP_TOP = 84.0
CROP_BOTTOM = -56.0
VIEWBOX = (
    f"0 {(90 - CROP_TOP) * DEGREE:.1f} "
    f"{VIEW_WIDTH:.0f} {(CROP_TOP - CROP_BOTTOM) * DEGREE:.1f}"
)

DROPPED_IDS = {"010"}  # Antarctica: no rollout decision happens there


@dataclass
class CountryShape:
    numeric_id: str
    name: str
    rings: list[list[tuple[float, float]]]  # lon, lat


def _decode_arcs(topology: dict) -> list[list[tuple[float, float]]]:
    scale = topology.get("transform", {}).get("scale", [1, 1])
    translate = topology.get("transform", {}).get("translate", [0, 0])
    sx, sy = scale
    tx, ty = translate
    decoded = []
    for arc in topology["arcs"]:
        x = y = 0
        points = []
        for dx, dy in arc:
            x += dx
            y += dy
            points.append((x * sx + tx, y * sy + ty))
        decoded.append(points)
    return decoded


def _ring(indices: list[int], arcs: list[list[tuple[float, float]]]) -> list[tuple[float, float]]:
    coords: list[tuple[float, float]] = []
    for index in indices:
        segment = arcs[index] if index >= 0 else list(reversed(arcs[~index]))
        if coords:
            segment = segment[1:]
        coords.extend(segment)
    return coords


def load_shapes(path: Path | None = None) -> list[CountryShape]:
    with (path or WORLD_TOPO).open(encoding="utf-8") as handle:
        topology = json.load(handle)
    arcs = _decode_arcs(topology)
    shapes: list[CountryShape] = []
    for geometry in topology["objects"]["countries"]["geometries"]:
        numeric_id = str(geometry.get("id", "")).zfill(3)
        if numeric_id in DROPPED_IDS:
            continue
        rings: list[list[tuple[float, float]]] = []
        if geometry["type"] == "Polygon":
            polygons = [geometry["arcs"]]
        elif geometry["type"] == "MultiPolygon":
            polygons = geometry["arcs"]
        else:
            continue
        for polygon in polygons:
            for indices in polygon:
                ring = _ring(indices, arcs)
                if len(ring) >= 4:
                    rings.append(ring)
        if rings:
            shapes.append(
                CountryShape(
                    numeric_id=numeric_id,
                    name=geometry.get("properties", {}).get("name", numeric_id),
                    rings=rings,
                )
            )
    return shapes


def project(lon: float, lat: float) -> tuple[float, float]:
    """Plain equirectangular. No latitude clamping: clamping flattens every polar
    coordinate onto one line, which draws a horizontal band across the map."""
    x = (lon + 180.0) * DEGREE
    y = (90.0 - lat) * DEGREE
    return x, y


def ring_to_path(ring: list[tuple[float, float]], precision: int = 1) -> str:
    """Project one ring to a path string, breaking it at the antimeridian.

    A ring that wraps past ±180° would otherwise be drawn as one straight line
    across the whole map. Splitting the subpath there keeps each half on its own
    side; the seam is invisible at this resolution.
    """
    points = [project(lon, lat) for lon, lat in ring]
    first = points[0]
    parts = [f"M{first[0]:.{precision}f},{first[1]:.{precision}f}"]
    previous_lon = ring[0][0]
    for (lon, lat), (x, y) in zip(ring[1:], points[1:]):
        command = "M" if abs(lon - previous_lon) > 180 else "L"
        parts.append(f"{command}{x:.{precision}f},{y:.{precision}f}")
        previous_lon = lon
    parts.append("Z")
    return "".join(parts)


def shape_to_path(shape: CountryShape, precision: int = 1) -> str:
    return "".join(ring_to_path(ring, precision) for ring in shape.rings)


def shape_centroid(shape: CountryShape) -> tuple[float, float]:
    """Projected centroid of the largest ring — good enough for labels."""
    largest = max(shape.rings, key=len)
    lon = sum(p[0] for p in largest) / len(largest)
    lat = sum(p[1] for p in largest) / len(largest)
    return project(lon, lat)
