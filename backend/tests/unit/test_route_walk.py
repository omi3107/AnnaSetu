"""Simulator route walking (jobs-tracking 05; D39): pure stepping along a polyline."""

import pytest

from annasetu.domain.route_walk import walk

LINE = [(28.6000, 77.2000), (28.6100, 77.2000)]  # ~1.11 km north


def test_steps_are_evenly_spaced_and_end_at_destination():
    pts = walk(LINE, speed_kmh=20, step_s=10)  # ~55.6 m per step
    assert pts[0] == LINE[0] and pts[-1] == LINE[-1]
    assert 20 <= len(pts) <= 22


def test_multi_segment_route_passes_corners():
    pts = walk([(28.60, 77.20), (28.61, 77.20), (28.61, 77.21)], speed_kmh=36, step_s=10)
    assert pts[-1] == (28.61, 77.21)
    assert any(abs(lat - 28.61) < 1e-9 for lat, _ in pts)


@pytest.mark.parametrize("line", [[], [(28.6, 77.2)]])
def test_degenerate_routes(line):
    assert walk(line, speed_kmh=20, step_s=10) == list(line)
