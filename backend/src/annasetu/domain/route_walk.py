"""Walk a route polyline at a steady speed (demo simulator, D39). Pure."""

import math
from collections.abc import Sequence

Point = tuple[float, float]  # (lat, lng)


def _km(a: Point, b: Point) -> float:
    lat1, lng1, lat2, lng2 = map(math.radians, (*a, *b))
    h = (
        math.sin((lat2 - lat1) / 2) ** 2
        + math.cos(lat1) * math.cos(lat2) * math.sin((lng2 - lng1) / 2) ** 2
    )
    return 2 * 6371.0 * math.asin(math.sqrt(h))


def walk(line: Sequence[Point], *, speed_kmh: float, step_s: float) -> list[Point]:
    """Points every `step_s` seconds along `line`; always starts and ends on its ends."""
    if len(line) < 2:
        return list(line)
    step_km = speed_kmh * step_s / 3600
    out: list[Point] = [line[0]]
    carried = 0.0  # km walked since the last emitted point
    for a, b in zip(line, line[1:], strict=False):
        seg = _km(a, b)
        pos = step_km - carried
        while seg > 0 and pos < seg:
            f = pos / seg
            out.append((a[0] + (b[0] - a[0]) * f, a[1] + (b[1] - a[1]) * f))
            pos += step_km
        carried = seg - (pos - step_km)
    if out[-1] != line[-1]:
        out.append(line[-1])
    return out
