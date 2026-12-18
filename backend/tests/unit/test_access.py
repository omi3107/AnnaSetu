"""Who may watch a Listing or Job live (D27, server-side; ticket 05)."""

import pytest

from annasetu.domain.access import JobRef, ListingView, ShareRef, can_watch_job, can_watch_listing
from annasetu.domain.roles import ActiveRole

LISTING = ListingView(
    listing_id="L1",
    donor_id="D1",
    shares=(ShareRef(share_id="S1", site_id="SITE1", org_id="ORG1"),),
    jobs=(JobRef(job_id="J1", site_id="SITE1", org_id="ORG1", volunteer_id="vol-1"),),
)
JOB = LISTING.jobs[0]


def who(role, scope=None, user="u-x"):
    return ActiveRole(user_id=user, role=role, scope_id=scope)


@pytest.mark.parametrize(
    "viewer, allowed",
    [
        (who("DONOR", "D1"), True),
        (who("DONOR", "D2"), False),
        (who("SITE_INCHARGE", "SITE1"), True),
        (who("SITE_INCHARGE", "SITE9"), False),
        (who("ORG_ADMIN", "ORG1"), True),
        (who("ORG_ADMIN", "ORG9"), False),
        (who("VOLUNTEER", "ORG1", user="vol-1"), True),
        (who("VOLUNTEER", "ORG1", user="vol-2"), False),  # same org, not on a Job
        (who("PLATFORM_ADMIN"), True),
    ],
)
def test_listing_watchers(viewer, allowed):
    assert can_watch_listing(viewer, LISTING) is allowed


@pytest.mark.parametrize(
    "viewer, allowed",
    [
        (who("DONOR", "D1"), True),
        (who("DONOR", "D2"), False),
        (who("SITE_INCHARGE", "SITE1"), True),
        (who("SITE_INCHARGE", "SITE9"), False),
        (who("ORG_ADMIN", "ORG1"), True),
        (who("ORG_ADMIN", "ORG9"), False),
        (who("VOLUNTEER", "ORG1", user="vol-1"), True),
        (who("VOLUNTEER", "ORG2", user="vol-1"), False),  # acting for another org
        (who("VOLUNTEER", "ORG1", user="vol-2"), False),
        (who("PLATFORM_ADMIN"), True),
    ],
)
def test_job_watchers(viewer, allowed):
    assert can_watch_job(viewer, JOB, LISTING) is allowed


def test_site_of_another_share_cannot_watch_this_job():
    listing = ListingView(
        listing_id="L1",
        donor_id="D1",
        shares=LISTING.shares + (ShareRef(share_id="S2", site_id="SITE2", org_id="ORG2"),),
        jobs=LISTING.jobs,
    )
    assert can_watch_listing(who("SITE_INCHARGE", "SITE2"), listing)
    assert not can_watch_job(who("SITE_INCHARGE", "SITE2"), JOB, listing)


def test_unknown_role_sees_nothing():
    assert not can_watch_listing(ActiveRole(user_id="u", role="SYSTEM", scope_id=None), LISTING)
