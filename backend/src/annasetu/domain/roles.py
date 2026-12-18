"""Roles and the active role a request acts as (D76, api.md §1)."""

import re
from dataclasses import dataclass

ROLES = ("DONOR", "SITE_INCHARGE", "VOLUNTEER", "ORG_ADMIN", "PLATFORM_ADMIN")
UNSCOPED_ROLES = ("PLATFORM_ADMIN",)
_SCOPE = re.compile(r"[A-Za-z0-9_-]+")


@dataclass(frozen=True)
class ActiveRole:
    """`scope_id` is the donorId, siteId or orgId the role applies to."""

    user_id: str
    role: str
    scope_id: str | None


def parse_active_role(raw: str, *, user_id: str) -> ActiveRole:
    """Parse `<ROLE>:<scopeId>` (or a bare unscoped role like `PLATFORM_ADMIN`)."""
    role, sep, scope = (raw or "").partition(":")
    if role not in ROLES:
        raise ValueError(f"Unknown role {role!r}")
    if role in UNSCOPED_ROLES:
        if sep:
            raise ValueError(f"{role} takes no scope")
        return ActiveRole(user_id=user_id, role=role, scope_id=None)
    if not _SCOPE.fullmatch(scope):
        raise ValueError(f"{role} needs a scope id: {role}:<id>")
    return ActiveRole(user_id=user_id, role=role, scope_id=scope)


def format_active_role(role: ActiveRole) -> str:
    return f"{role.role}:{role.scope_id}" if role.scope_id else role.role
