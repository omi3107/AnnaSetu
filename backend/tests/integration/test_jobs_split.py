"""Split duty and Split Proof (jobs-tracking 07; criterion 12; D74, D79, D89)."""

from datetime import timedelta

import pytest

from annasetu.services.errors import ServiceError
from annasetu.services.jobs import claim_share, create_job_upload, get_job, pickup, split_proof

YES = {
    "looksOk": True,
    "smellsOk": True,
    "containersClean": True,
    "dietsApart": True,
    "fssaiLabel": True,
}


@pytest.fixture
def split(world, jobs_world):
    world.site("S1", 100, km=1)
    world.site("S2", 100, km=2)
    world.listing(200, dishes=(("kheer", "VEG", True), ("dal", "VEG")))
    jw = jobs_world
    s1, s2 = jw.accept("S1"), jw.accept("S2")
    jw.assess(cooked_minutes_ago=30)
    out = {}
    for name, sid in (("a", s1), ("b", s2)):
        who = jw.volunteer(f"u-{name}", plates=100)
        plates = int(jw.share(sid)["platesUnclaimed"])
        job = claim_share(jw.ports(), sid, **who, plates=plates, now=jw.NOW + timedelta(minutes=3))
        out[name] = (job["jobId"], who)
    jw.jobs = out
    return jw


def later(w, m=20):
    return w.NOW + timedelta(minutes=m)


def do_pickup(w, name):
    job_id, who = w.jobs[name]
    body = {"checklist": YES, "holdingState": "HOT", "platesActual": 50}
    return pickup(w.ports(), job_id, **who, body=body, now=later(w))


def upload(w, name):
    job_id, who = w.jobs[name]
    key = create_job_upload(
        w.ports().store,
        w.media,
        user_id=who["user_id"],
        membership=who["membership"],
        body={"kind": "SPLIT_PROOF", "jobId": job_id, "contentType": "image/jpeg"},
        now=later(w),
    )["key"]
    w.media.uploaded.add(key)
    return key


def test_first_volunteer_must_send_split_proof(split):
    job_id, who = split.jobs["a"]
    view = get_job(split.ports(), job_id, user_id=who["user_id"], membership=who["membership"])
    assert view["split"]["duty"] is True and view["split"]["dishIds"] == ["kheer"]
    assert 0 < view["split"]["myRatios"]["kheer"] < 1
    with pytest.raises(ServiceError) as e:
        do_pickup(split, "a")
    assert (e.value.status, e.value.code) == (422, "SPLIT_PROOF_REQUIRED")  # criterion 12


def test_proof_then_pickup_and_later_volunteer_sees_it(split, events, audit_log):
    events()
    key = upload(split, "a")
    job_id, who = split.jobs["a"]
    split_proof(split.ports(), job_id, **who, body={"photoKey": key}, now=later(split))
    ev = next(e for e in events() if e["type"] == "SplitProofUploaded")
    assert ev["data"]["otherVolunteers"] == ["u-b"]  # `job.splitProof`
    assert "SPLIT_PROOF_UPLOADED" in {a["action"] for a in audit_log()}
    assert do_pickup(split, "a")["state"] == "PICKED_UP"
    b_id, b = split.jobs["b"]
    view = get_job(split.ports(), b_id, user_id=b["user_id"], membership=b["membership"])["split"]
    assert view["duty"] is False and view["doneBy"] == job_id
    assert view["proofUrl"] == f"https://get/{key}"
    assert do_pickup(split, "b")["state"] == "PICKED_UP"  # no proof needed from later Volunteers


def test_cannot_photograph_reason_notifies_org_admin(split, events):
    job_id, who = split.jobs["a"]
    events()
    split_proof(
        split.ports(), job_id, **who, body={"cannotPhotograph": "Camera broken"}, now=later(split)
    )
    ev = next(e for e in events() if e["type"] == "SplitProofSkipped")
    assert ev["data"]["notifyOrgAdmin"] is True and ev["data"]["reason"] == "Camera broken"
    assert do_pickup(split, "a")["state"] == "PICKED_UP"


def test_proof_must_be_this_jobs_upload(split):
    job_id, who = split.jobs["a"]
    for key in ("jobs/other/SPLIT_PROOF/x.jpg", f"jobs/{job_id}/SPLIT_PROOF/never-uploaded.jpg"):
        with pytest.raises(ServiceError) as e:
            split_proof(split.ports(), job_id, **who, body={"photoKey": key}, now=later(split))
        assert e.value.code == "VALIDATION_FAILED"


def test_second_proof_is_refused(split):
    job_id, who = split.jobs["a"]
    split_proof(split.ports(), job_id, **who, body={"cannotPhotograph": "x"}, now=later(split))
    b_id, b = split.jobs["b"]
    with pytest.raises(ServiceError) as e:
        split_proof(split.ports(), b_id, **b, body={"cannotPhotograph": "y"}, now=later(split))
    assert e.value.code == "SPLIT_NOT_NEEDED"


def test_single_share_has_no_split(jobs):
    jobs.assess()
    v = jobs.volunteer("u-a")
    job = claim_share(jobs.ports(), jobs.share_id, **v, plates=40, now=jobs.NOW)
    assert (
        get_job(jobs.ports(), job["jobId"], user_id="u-a", membership=v["membership"])["split"]
        is None
    )
