"""Email / push text for action-needed alerts (notifications 03 criterion 11; D27)."""

import pytest

from annasetu.config.loader import load_config
from annasetu.domain.notification_templates import Templates

T = Templates.from_config(load_config("notification_templates_v1"))
ACTION_TYPES = [
    "OFFER_NEW",
    "OFFER_REMINDER",
    "MATCHING_EXHAUSTED",
    "SHARE_NEEDS_VOLUNTEERS",
    "DECISION",
    "CLOCK_15",
    "CLOCK_PASSED",
    "SPLIT_PROOF_FAILED",
    "HANDOVER_NOT_CONFIRMED",
]


@pytest.mark.parametrize("lang", ["en", "hi"])
@pytest.mark.parametrize("type_", ACTION_TYPES)
def test_every_action_needed_type_has_text_in_both_languages(type_, lang):
    m = T.render(type_, lang, {"plates": 40, "platesUnclaimed": 12}, "https://app/x?role=R")
    assert m.title and "{" not in m.title and "{" not in m.body
    assert m.body.endswith("https://app/x?role=R")
    assert m.link == "https://app/x?role=R"


def test_criterion_11_hindi_user_gets_hindi_text():
    m = T.render("OFFER_NEW", "hi", {"plates": 40}, "https://app/offers")
    assert m.title == "नया ऑफ़र: 40 प्लेट"
    assert "AnnaSetu खोलें" in m.body


def test_unknown_language_falls_back_to_english_and_unknown_type_to_default():
    assert T.render("OFFER_NEW", "ta", {"plates": 5}, "l").title == "New Offer: 5 Plates"
    assert T.render("NEW_THING", "en", {}, "l").title == "AnnaSetu: action needed"


def test_missing_params_never_leak_placeholders():
    m = T.render("OFFER_NEW", "en", {}, "l")
    assert "{" not in m.title


def test_email_subject_is_ascii_for_sns():
    """SNS email subjects must be ASCII: Hindi title moves into the body."""
    m = T.render("OFFER_NEW", "hi", {"plates": 40}, "l")
    assert m.email_subject.isascii() and m.email_subject
    assert m.title in m.email_body
    en = T.render("OFFER_NEW", "en", {"plates": 40}, "l")
    assert en.email_subject == "New Offer: 40 Plates"
