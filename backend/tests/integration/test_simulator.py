"""Demo simulator through the same positions API (jobs-tracking 05; criterion 17; D39)."""

from datetime import timedelta

import pytest

from annasetu.domain.permissions import Membership
from annasetu.handlers.rest import jobs as jobs_api
from annasetu.services.jobs import claim_share, get_position
from annasetu.simulator import (
    InProcessTransport,
    LocationRoute,
    Simulator,
    SimulatorError,
    StraightRoute,
)


@pytest.fixture
def sim(rest_env, jobs, monkeypatch, put_membership):
    monkeypatch.setattr(jobs_api, "ports", jobs.ports)
    monkeypatch.setattr(jobs_api, "utc_now", lambda: jobs.NOW + timedelta(minutes=5))
    v = jobs.volunteer("u-sim")
    put_membership("u-sim", "VOLUNTEER", "O1")
    job = claim_share(jobs.ports(), jobs.share_id, **v, plates=40, now=jobs.NOW)
    s = Simulator(
        InProcessTransport("u-sim", "VOLUNTEER:O1"),
        StraightRoute(),
        speed_kmh=60,
        step_s=60,
        sleep=lambda _s: None,
        now=lambda: jobs.NOW + timedelta(minutes=5),
        wait_polls=2,
    )
    return s, job["jobId"]


def test_walks_pickup_leg_then_waits_for_pickup(sim, jobs):
    s, job_id = sim
    assert s.run(job_id) == "ASSIGNED"
    device = jobs.tracker.devices[f"JOB#{job_id}"]
    assert len(device) >= 3  # ~3 km at 1 km per step
    job = jobs.ports().store.job(job_id)
    assert job["tripStartedAt"] and job["simulated"] is True
    donor = get_position(
        jobs.ports(),
        job_id,
        user_id="u-d",
        membership=Membership("DONOR", "d1", "ACTIVE"),
        now=jobs.NOW + timedelta(minutes=5),
    )
    assert donor["simulated"] is True and "position" in donor


def test_walks_delivery_leg_after_pickup_and_stops_at_hand_over(sim, jobs):
    s, job_id = sim
    item = jobs.ports().store.job(job_id)
    jobs.w.put({**item, "state": "PICKED_UP", "tripStartedAt": "2026-12-18T11:31:00.000Z"})
    assert s.run(job_id) == "PICKED_UP"
    assert jobs.tracker.devices[f"JOB#{job_id}"]
    jobs.w.put({**jobs.ports().store.job(job_id), "state": "HANDED_OVER"})
    with pytest.raises(SimulatorError, match="TRACKING_OFF|addresses"):
        s._post(job_id, [(28.6, 77.2)])  # same checks as a phone: refused after Hand-over


def test_other_volunteer_cannot_drive_the_job(sim, jobs, put_membership):
    s, job_id = sim
    jobs.volunteer("u-x")
    put_membership("u-x", "VOLUNTEER", "O1")
    s.transport = InProcessTransport("u-x", "VOLUNTEER:O1")
    with pytest.raises(SimulatorError):
        s.run(job_id)


def test_location_route_reads_simple_geometry():
    class Client:
        def calculate_routes(self, **kw):
            assert kw["LegGeometryFormat"] == "Simple" and kw["Origin"] == [77.2, 28.6]
            return {
                "Routes": [{"Legs": [{"Geometry": {"LineString": [[77.2, 28.6], [77.21, 28.61]]}}]}]
            }

    assert LocationRoute(Client()).route((28.6, 77.2), (28.61, 77.21)) == [
        (28.6, 77.2),
        (28.61, 77.21),
    ]
