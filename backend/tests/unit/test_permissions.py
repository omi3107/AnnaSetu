"""Permissions table (personas.md §3), active-role resolution, suspension rules."""

import pytest

from annasetu.domain.permissions import (
    Access,
    Membership,
    Resource,
    can,
    resolve_active_role,
    site_fields_denied,
    suspension_check,
)
from annasetu.domain.roles import ActiveRole

U = "user1"
DONOR = ActiveRole(U, "DONOR", "d1")
SITE = ActiveRole(U, "SITE_INCHARGE", "s1")
VOL = ActiveRole(U, "VOLUNTEER", "o1")
ORG = ActiveRole(U, "ORG_ADMIN", "o1")
ADMIN = ActiveRole(U, "PLATFORM_ADMIN", None)
ALL_ROLES = {"DONOR": DONOR, "SITE": SITE, "VOL": VOL, "ORG": ORG, "ADMIN": ADMIN}

# A Listing of Donor d1, offered to Site s1 (org o1), with a Job for this Volunteer.
MINE = Resource(donor_id="d1", site_ids={"s1"}, org_ids={"o1"}, volunteer_ids={U})
# Somebody else's everything.
OTHERS = Resource(donor_id="d9", site_ids={"s9"}, org_ids={"o9"}, volunteer_ids={"u9"})
SELF = Resource(user_id=U, org_ids={"o1"})

# (action, roles allowed on MINE). Every row of personas.md §3; Public is not a role.
TABLE = [
    ("LISTING_CREATE", {"DONOR"}),
    ("LISTING_CONFIRM", {"DONOR"}),
    ("LISTING_WITHDRAW", {"DONOR"}),
    ("LISTING_VIEW", {"DONOR", "SITE", "VOL", "ORG", "ADMIN"}),
    ("OFFER_RESPOND", {"SITE"}),  # Org Admin on behalf of a Site is Designed (D78)
    ("HEADCOUNT_UPDATE", {"SITE", "ORG"}),
    ("SITE_VIEW", {"SITE", "ORG"}),
    ("SITE_PAUSE", {"SITE", "ORG"}),
    ("SITE_SETTINGS_EDIT", {"SITE", "ORG"}),  # which fields: SITE_FIELDS (D92)
    ("ORG_OVERVIEW_VIEW", {"ORG"}),
    ("JOB_ACCEPT", {"VOL"}),
    ("PICKUP_DECIDE", {"VOL"}),
    ("HAND_OVER", {"VOL"}),
    ("JOB_RELEASE", {"VOL"}),
    ("TRIP_TRACK", {"VOL"}),
    ("DELIVERY_CONFIRM", {"SITE"}),
    ("JOB_DISCARD", {"VOL"}),
    ("ORG_JOBS_VIEW", {"ORG", "ADMIN"}),
    ("ORG_STATUS_CHANGE", {"ADMIN"}),  # Verify Organization: Stubbed admin status change (D14)
    ("DONOR_STATUS_CHANGE", {"ADMIN"}),
    ("AUDIT_VIEW", {"DONOR", "SITE", "VOL", "ORG", "ADMIN"}),
    ("IMPACT_VIEW", {"DONOR", "SITE", "VOL", "ORG", "ADMIN"}),
    ("SAFETY_METRICS_VIEW", {"ADMIN"}),
    ("JOURNEY_HIDE", {"ADMIN"}),
]


@pytest.mark.parametrize(("action", "allowed"), TABLE)
@pytest.mark.parametrize("who", ALL_ROLES)
def test_permissions_table_own_resource(action, allowed, who):
    result = can(ALL_ROLES[who], action, MINE)
    assert result.allowed == (who in allowed), (who, action, result)


@pytest.mark.parametrize(("action", "allowed"), TABLE)
@pytest.mark.parametrize("who", ["DONOR", "SITE", "VOL", "ORG"])
def test_scoped_roles_never_reach_other_peoples_resources(action, allowed, who):
    result = can(ALL_ROLES[who], action, OTHERS)
    assert not result.allowed
    assert result.code == ("NOT_YOURS" if who in allowed else "WRONG_ROLE")


@pytest.mark.parametrize(("action", "allowed"), TABLE)
def test_platform_admin_sees_all(action, allowed):
    assert can(ADMIN, action, OTHERS).allowed == ("ADMIN" in allowed)


def test_wrong_role_code():
    assert can(VOL, "DELIVERY_CONFIRM", MINE) == Access(False, "WRONG_ROLE")


def test_availability_is_self_only_for_volunteer():
    assert can(VOL, "AVAILABILITY_TOGGLE", SELF).allowed
    assert can(VOL, "AVAILABILITY_TOGGLE", Resource(user_id="u9", org_ids={"o1"})).code == (
        "NOT_YOURS"
    )
    assert can(DONOR, "AVAILABILITY_TOGGLE", SELF).code == "WRONG_ROLE"


def test_volunteer_job_needs_own_org_and_own_job():
    other_vol_same_org = Resource(org_ids={"o1"}, volunteer_ids={"u9"})
    assert can(VOL, "HAND_OVER", other_vol_same_org).code == "NOT_YOURS"
    # Accept Job: any Job of own org, not yet anyone's.
    assert can(VOL, "JOB_ACCEPT", Resource(org_ids={"o1"})).allowed
    assert can(VOL, "JOB_ACCEPT", Resource(org_ids={"o9"})).code == "NOT_YOURS"


def test_site_sees_listing_only_when_offered():
    assert can(SITE, "LISTING_VIEW", Resource(donor_id="d1")).code == "NOT_YOURS"


def test_unknown_action_is_a_programming_error():
    with pytest.raises(ValueError):
        can(DONOR, "FLY", MINE)


# --- resolve_active_role (criterion 8) ---

MEMBERSHIPS = [
    Membership("DONOR", "d1", "ACTIVE"),
    Membership("VOLUNTEER", "o1", "INVITED"),
    Membership("SITE_INCHARGE", "s2", "REMOVED"),
    Membership("PLATFORM_ADMIN", None, "ACTIVE"),
]


def test_resolves_held_role():
    assert resolve_active_role(MEMBERSHIPS, "DONOR:d1") == MEMBERSHIPS[0]
    assert resolve_active_role(MEMBERSHIPS, "PLATFORM_ADMIN") == MEMBERSHIPS[3]


def test_invited_role_resolves_so_the_app_can_ask_for_onboarding():
    assert resolve_active_role(MEMBERSHIPS, "VOLUNTEER:o1").status == "INVITED"


@pytest.mark.parametrize("header", ["DONOR:d2", "ORG_ADMIN:o1", "SITE_INCHARGE:s2", "", None, "x"])
def test_role_not_held(header):
    assert resolve_active_role(MEMBERSHIPS, header) == Access(False, "ROLE_NOT_HELD")


def test_membership_as_active_role():
    assert MEMBERSHIPS[0].as_active_role(U) == DONOR


# --- suspension rules ---

NEW = ["LISTING_CREATE", "LISTING_CONFIRM", "OFFER_RESPOND", "JOB_ACCEPT", "HEADCOUNT_UPDATE"]
RUNNING = ["LISTING_VIEW", "LISTING_WITHDRAW", "PICKUP_DECIDE", "HAND_OVER", "DELIVERY_CONFIRM"]


@pytest.mark.parametrize("action", NEW)
def test_suspended_donor_or_org_cannot_start_new_actions(action):
    assert suspension_check(action, donor_status="SUSPENDED") == Access(False, "SUSPENDED")
    assert suspension_check(action, org_status="SUSPENDED") == Access(False, "SUSPENDED")
    assert suspension_check(action, membership_status="SUSPENDED") == Access(False, "SUSPENDED")


@pytest.mark.parametrize("action", NEW)
def test_unverified_org_cannot_start_new_actions(action):
    assert suspension_check(action, org_status="PENDING") == Access(False, "ORG_NOT_VERIFIED")


@pytest.mark.parametrize("action", RUNNING)
def test_running_jobs_may_finish(action):
    assert suspension_check(action, donor_status="SUSPENDED", org_status="SUSPENDED").allowed


@pytest.mark.parametrize("action", NEW + RUNNING)
def test_active_parties_pass(action):
    assert suspension_check(action, donor_status="ACTIVE", org_status="VERIFIED").allowed


def test_site_incharge_edits_only_storage_plates():
    # criterion 8: Sensitive flag and address are Org Admin only (D27, D92)
    assert site_fields_denied("SITE_INCHARGE", {"storagePlates"}) == []
    assert site_fields_denied("SITE_INCHARGE", {"storagePlates", "sensitive"}) == ["sensitive"]
    fields = {"storagePlates", "mealServices", "diets", "canReheat", "sensitive", "exactAddress"}
    assert site_fields_denied("ORG_ADMIN", fields | {"location"}) == []
