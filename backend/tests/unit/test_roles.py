import pytest

from annasetu.domain.roles import ActiveRole, parse_active_role


def test_parses_role_with_scope():
    assert parse_active_role("SITE_INCHARGE:01JSITE", user_id="u1") == ActiveRole(
        user_id="u1", role="SITE_INCHARGE", scope_id="01JSITE"
    )


def test_platform_admin_has_no_scope():
    assert parse_active_role("PLATFORM_ADMIN", user_id="u1").scope_id is None


@pytest.mark.parametrize(
    "raw", ["", "CHEF:1", "DONOR", "DONOR:", "PLATFORM_ADMIN:x", "donor:1", "DONOR:a:b"]
)
def test_rejects_malformed_or_unknown(raw):
    with pytest.raises(ValueError):
        parse_active_role(raw, user_id="u1")
