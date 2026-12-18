"""Active role on every request: criteria 8, 9, 10 (role header, wrong role, suspension)."""

import pytest

from annasetu.adapters.accounts import AccountStore
from annasetu.domain.permissions import Resource
from annasetu.services.accounts import acting_role, authorize
from annasetu.services.errors import ServiceError


@pytest.fixture
def store(ddb, core_table):
    return AccountStore(ddb, core_table=core_table)


def code(fn):
    with pytest.raises(ServiceError) as e:
        fn()
    return e.value.status, e.value.code


def test_role_not_held(store, put_membership):
    put_membership("u1", "DONOR", "d1")
    assert code(lambda: acting_role(store, user_id="u1", header="DONOR:d2")) == (
        403,
        "ROLE_NOT_HELD",
    )
    assert code(lambda: acting_role(store, user_id="u1", header=None))[1] == "ROLE_NOT_HELD"


def test_invited_role_needs_onboarding(store, put_membership):
    put_membership("u1", "VOLUNTEER", "o1", "INVITED")
    assert code(lambda: acting_role(store, user_id="u1", header="VOLUNTEER:o1")) == (
        403,
        "ONBOARDING_REQUIRED",
    )


def test_volunteer_on_site_endpoint_is_403(store, put_membership):
    put_membership("u1", "VOLUNTEER", "o1")
    m = acting_role(store, user_id="u1", header="VOLUNTEER:o1")
    res = Resource(site_ids={"s1"}, org_ids={"o1"})
    assert code(lambda: authorize("u1", m, "DELIVERY_CONFIRM", res)) == (403, "WRONG_ROLE")


def test_suspended_donor_cannot_create_listing(store, put_membership):
    put_membership("u1", "DONOR", "d1")
    m = acting_role(store, user_id="u1", header="DONOR:d1")
    res = Resource(donor_id="d1")
    assert authorize("u1", m, "LISTING_CREATE", res).scope_id == "d1"
    assert code(lambda: authorize("u1", m, "LISTING_CREATE", res, donor_status="SUSPENDED")) == (
        403,
        "SUSPENDED",
    )


def test_platform_admin_unscoped(store, put_membership):
    put_membership("u1", "PLATFORM_ADMIN")
    m = acting_role(store, user_id="u1", header="PLATFORM_ADMIN")
    assert authorize("u1", m, "ORG_STATUS_CHANGE", Resource()).role == "PLATFORM_ADMIN"
