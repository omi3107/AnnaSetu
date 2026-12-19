"""Amazon Location Tracker adapter (stubbed client; no AWS)."""

import pytest

from annasetu.adapters.tracker import LocationTracker, Position


class Client:
    def __init__(self, errors=()):
        self.calls, self.errors = [], list(errors)

    def batch_update_device_position(self, **kw):
        self.calls.append(kw)
        return {"Errors": self.errors}


def test_sends_lng_lat_in_batches_of_ten():
    c = Client()
    ps = [Position(28.6 + i / 1000, 77.2, f"2026-12-18T12:00:{i:02d}Z", 8.0) for i in range(12)]
    LocationTracker(c, tracker_name="jobs").update("JOB#j1", ps)
    assert [len(call["Updates"]) for call in c.calls] == [10, 2]
    first = c.calls[0]["Updates"][0]
    assert first["DeviceId"] == "JOB#j1" and first["Position"] == [77.2, 28.6]
    assert first["Accuracy"] == {"Horizontal": 8.0} and c.calls[0]["TrackerName"] == "jobs"


def test_errors_raise():
    with pytest.raises(RuntimeError):
        LocationTracker(Client(errors=[{"DeviceId": "x"}]), tracker_name="t").update(
            "JOB#j1", [Position(1, 2, "2026-12-18T12:00:00Z")]
        )
