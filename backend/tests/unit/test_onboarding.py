"""Role onboarding validators, FSSAI format check, terms gate (D13, D15, D45, D70, D76, D91)."""

import pytest

from annasetu.config.loader import load_config
from annasetu.domain.onboarding import (
    DonorSignUp,
    DonorTypes,
    Field,
    fssai_format_ok,
    onboarding_needed,
    terms_acceptance_needed,
    validate_donor_signup,
    validate_site_incharge,
    validate_volunteer,
)
from annasetu.domain.permissions import Membership

TYPES = DonorTypes.from_config(load_config("donor_types"))
TERMS = "terms_v1"
ADDRESS = {"text": "12 Main Rd", "lat": 28.6, "lng": 77.2, "area": "Shahdara", "city": "delhi"}
CATERER = {"name": "Sharma Caterers", "fssaiNumber": "12345678901234"}


def signup(**kw):
    base = dict(
        donor_type="CATERER",
        business_name="Rajesh Caterers",
        fssai_number="12345678901234",
        licensed_caterer=None,
        pickup_address=ADDRESS,
        terms_version=TERMS,
    )
    return DonorSignUp(**(base | kw))


def codes(errors):
    return {(e.field, e.code) for e in errors}


# --- fssai_format_ok (criterion 4) ---


@pytest.mark.parametrize("number", ["12345678901234", "20000000000000"])
def test_fssai_ok(number):
    assert fssai_format_ok(number)


@pytest.mark.parametrize(
    "number",
    [
        "32345678901234",
        "1234567890123",
        "123456789012345",
        "1234567890123a",
        "",
        None,
        "1234 5678901234",
        "02345678901234",
        "１2345678901234",
    ],
)
def test_fssai_bad(number):
    assert not fssai_format_ok(number)


# --- Donor sign-up (criteria 3, 4, 5) ---


def test_valid_donor_signup():
    assert validate_donor_signup(signup(), TYPES, current_terms=TERMS) == []


def test_bad_fssai_gives_format_error():
    assert codes(validate_donor_signup(signup(fssai_number="3234567890123"), TYPES, TERMS)) == {
        ("fssaiNumber", "FSSAI_FORMAT_INVALID")
    }


def test_donor_type_from_config():
    assert "FUNCTION_ORGANIZER" in TYPES.codes
    assert codes(validate_donor_signup(signup(donor_type="HOUSEHOLD"), TYPES, TERMS)) == {
        ("donorType", "UNKNOWN_DONOR_TYPE")
    }


def test_function_organizer_must_name_licensed_caterer():
    s = signup(donor_type="FUNCTION_ORGANIZER", fssai_number="12345678901234")
    assert codes(validate_donor_signup(s, TYPES, TERMS)) == {
        ("licensedCaterer", "LICENSED_CATERER_REQUIRED")
    }
    ok = signup(donor_type="FUNCTION_ORGANIZER", fssai_number=None, licensed_caterer=CATERER)
    assert validate_donor_signup(ok, TYPES, TERMS) == []


def test_religious_place_own_number_or_caterer():
    own = signup(donor_type="RELIGIOUS_PLACE")
    via_caterer = signup(donor_type="RELIGIOUS_PLACE", fssai_number=None, licensed_caterer=CATERER)
    neither = signup(donor_type="RELIGIOUS_PLACE", fssai_number=None)
    assert validate_donor_signup(own, TYPES, TERMS) == []
    assert validate_donor_signup(via_caterer, TYPES, TERMS) == []
    assert codes(validate_donor_signup(neither, TYPES, TERMS)) == {
        ("fssaiNumber", "FSSAI_REQUIRED")
    }


def test_caterer_number_is_format_checked():
    bad = {"name": "X", "fssaiNumber": "999"}
    s = signup(donor_type="FUNCTION_ORGANIZER", fssai_number=None, licensed_caterer=bad)
    assert ("licensedCaterer.fssaiNumber", "FSSAI_FORMAT_INVALID") in codes(
        validate_donor_signup(s, TYPES, TERMS)
    )


def test_caterer_type_cannot_use_a_caterer_instead():
    s = signup(fssai_number=None, licensed_caterer=CATERER)
    assert ("fssaiNumber", "FSSAI_REQUIRED") in codes(validate_donor_signup(s, TYPES, TERMS))


@pytest.mark.parametrize(
    ("change", "expected"),
    [
        ({"business_name": "  "}, ("businessName", "REQUIRED")),
        ({"pickup_address": None}, ("pickupAddress", "REQUIRED")),
        (
            {"pickup_address": {"text": "x", "area": "a", "city": "c"}},
            ("pickupAddress", "REQUIRED"),
        ),
        ({"pickup_address": ADDRESS | {"lat": 99}}, ("pickupAddress", "OUT_OF_RANGE")),
        ({"terms_version": "terms_v0"}, ("termsVersion", "TERMS_NOT_CURRENT")),
    ],
)
def test_other_donor_fields(change, expected):
    assert expected in codes(validate_donor_signup(signup(**change), TYPES, TERMS))


# --- Volunteer and Site In-charge ---


def test_volunteer_details():
    assert (
        validate_volunteer(vehicle="SCOOTER", capacity_plates=40, vehicles={"SCOOTER", "CAR"}) == []
    )
    assert codes(validate_volunteer(vehicle="BUS", capacity_plates=0, vehicles={"SCOOTER"})) == {
        ("vehicle", "UNKNOWN_VEHICLE"),
        ("capacityPlates", "OUT_OF_RANGE"),
    }


def test_site_incharge_needs_name_and_contact():
    assert validate_site_incharge(name="Sunita", phone=None, email="s@x.in") == []
    assert codes(validate_site_incharge(name="", phone=None, email=None)) == {
        ("name", "REQUIRED"),
        ("contact", "REQUIRED"),
    }


# --- onboarding_needed (criteria 6, 7) and terms gate (criterion 11) ---


def test_onboarding_needed_only_for_invited():
    assert onboarding_needed(Membership("VOLUNTEER", "o1", "INVITED"))
    assert not onboarding_needed(Membership("ORG_ADMIN", "o1", "ACTIVE"))
    assert not onboarding_needed(Membership("SITE_INCHARGE", "s1", "ACTIVE"))


def test_volunteer_needs_training_before_first_claim():
    m = Membership("VOLUNTEER", "o1", "ACTIVE")
    assert onboarding_needed(m, training_completed=False)
    assert not onboarding_needed(m, training_completed=True)


def test_terms_gate():
    assert terms_acceptance_needed("terms_v1", current="terms_v2")
    assert terms_acceptance_needed(None, current="terms_v1")
    assert not terms_acceptance_needed("terms_v1", current="terms_v1")


def test_error_shape():
    assert Field("x", "REQUIRED").to_dict() == {"field": "x", "code": "REQUIRED"}


def test_current_terms_from_config():
    terms = load_config("terms")
    assert terms.version == "terms_v1"
    assert terms.data["text"]["en"] and terms.data["text"]["hi"]


def test_vehicles_config_prefills_plates():
    caps = load_config("vehicles").data["capacityPlates"]
    assert validate_volunteer(vehicle="CAR", capacity_plates=caps["CAR"], vehicles=caps) == []
