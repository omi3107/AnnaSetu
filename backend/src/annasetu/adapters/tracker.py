"""Live positions to the Amazon Location Tracker (D27, D89; device `JOB#<jobId>`).

Positions are tied to the Job, not the person. `FakeTracker` keeps them in
memory for local runs and tests (no AWS spend).
"""

from collections.abc import Sequence
from dataclasses import dataclass
from typing import Any, Protocol


@dataclass(frozen=True)
class Position:
    lat: float
    lng: float
    at: str  # ISO 8601 UTC
    accuracy_m: float | None = None


class Tracker(Protocol):
    def update(self, device_id: str, positions: Sequence[Position]) -> None: ...


class LocationTracker:
    def __init__(self, client: Any, *, tracker_name: str) -> None:
        self._client, self._name = client, tracker_name

    def update(self, device_id: str, positions: Sequence[Position]) -> None:
        for i in range(0, len(positions), 10):  # API limit: 10 updates per call
            updates = []
            for p in positions[i : i + 10]:
                u: dict[str, Any] = {
                    "DeviceId": device_id,
                    "Position": [p.lng, p.lat],
                    "SampleTime": p.at,
                }
                if p.accuracy_m is not None:
                    u["Accuracy"] = {"Horizontal": p.accuracy_m}
                updates.append(u)
            out = self._client.batch_update_device_position(TrackerName=self._name, Updates=updates)
            if out.get("Errors"):
                raise RuntimeError(f"Tracker rejected {len(out['Errors'])} positions")


class FakeTracker:
    """In-memory Tracker: local runs and tests."""

    def __init__(self) -> None:
        self.devices: dict[str, list[Position]] = {}

    def update(self, device_id: str, positions: Sequence[Position]) -> None:
        self.devices.setdefault(device_id, []).extend(positions)
