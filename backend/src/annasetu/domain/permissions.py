"""Who may do what, as which role (personas.md §3, D27, D76, D91).

Pure rules. Every handler resolves the active role from `X-Active-Role`, then
asks `can(...)` with a small `Resource` view it loaded, then `suspension_check`
for new actions. The server is the only real protection; the UI just hides.
"""

from collections.abc import Callable, Iterable
from dataclasses import dataclass, field

from annasetu.domain.roles import ActiveRole, parse_active_role


@dataclass(frozen=True)
class Access:
    allowed: bool
    code: str | None = None  # 403 code when denied (api.md §1)


ALLOW = Access(True)


def _deny(code: str) -> Access:
    return Access(False, code)


@dataclass(frozen=True)
class Resource:
    """What a request touches, reduced to who owns it.

    `site_ids`: Sites it is offered / assigned to (or the Site itself).
    `org_ids`: Organizations of those Sites and Jobs. `volunteer_ids`: users on its Jobs.
    `user_id`: the person a self-service resource belongs to (e.g. Availability).
    """

    donor_id: str | None = None
    site_ids: frozenset[str] = field(default_factory=frozenset)
    org_ids: frozenset[str] = field(default_factory=frozenset)
    volunteer_ids: frozenset[str] = field(default_factory=frozenset)
    user_id: str | None = None

    def __post_init__(self) -> None:
        for name in ("site_ids", "org_ids", "volunteer_ids"):
            object.__setattr__(self, name, frozenset(getattr(self, name)))


_Rule = Callable[[ActiveRole, Resource], bool]


def _own_donor(v: ActiveRole, r: Resource) -> bool:
    return r.donor_id is not None and r.donor_id == v.scope_id


def _own_site(v: ActiveRole, r: Resource) -> bool:
    return v.scope_id in r.site_ids


def _own_org(v: ActiveRole, r: Resource) -> bool:
    return v.scope_id in r.org_ids


def _own_job(v: ActiveRole, r: Resource) -> bool:
    """A Volunteer acts on a Job only as a member of the Job's Organization."""
    return v.user_id in r.volunteer_ids and v.scope_id in r.org_ids


def _self(v: ActiveRole, r: Resource) -> bool:
    return r.user_id == v.user_id and v.scope_id in r.org_ids


def _all(v: ActiveRole, r: Resource) -> bool:
    return True


_LISTING_OWNER = {"DONOR": _own_donor}
_PEOPLE_ON_LISTING = {
    "DONOR": _own_donor,
    "SITE_INCHARGE": _own_site,
    "VOLUNTEER": _own_job,
    "ORG_ADMIN": _own_org,
    "PLATFORM_ADMIN": _all,
}

# One row per line of personas.md §3. A role missing from a row → WRONG_ROLE.
PERMISSIONS: dict[str, dict[str, _Rule]] = {
    "LISTING_CREATE": _LISTING_OWNER,
    "LISTING_CONFIRM": _LISTING_OWNER,
    "LISTING_WITHDRAW": _LISTING_OWNER,
    "LISTING_VIEW": _PEOPLE_ON_LISTING,
    # Org Admin on behalf of a Site is Designed (D78).
    "OFFER_RESPOND": {"SITE_INCHARGE": _own_site},
    "HEADCOUNT_UPDATE": {"SITE_INCHARGE": _own_site, "ORG_ADMIN": _own_org},
    # Site home / settings and "Pause Offers" (D92); fields per role in SITE_FIELDS.
    "SITE_VIEW": {"SITE_INCHARGE": _own_site, "ORG_ADMIN": _own_org},
    "SITE_PAUSE": {"SITE_INCHARGE": _own_site, "ORG_ADMIN": _own_org},
    "SITE_SETTINGS_EDIT": {"SITE_INCHARGE": _own_site, "ORG_ADMIN": _own_org},
    "ORG_OVERVIEW_VIEW": {"ORG_ADMIN": _own_org},
    # "When Available" is a claim rule (jobs-tracking), checked with the VolunteerProfile.
    "JOB_ACCEPT": {"VOLUNTEER": _own_org},
    "PICKUP_DECIDE": {"VOLUNTEER": _own_job},
    "HAND_OVER": {"VOLUNTEER": _own_job},
    # Drop out (D88) and Live Tracking (D89): only the Job's own Volunteer.
    "JOB_RELEASE": {"VOLUNTEER": _own_job},
    "TRIP_TRACK": {"VOLUNTEER": _own_job},
    "DELIVERY_CONFIRM": {"SITE_INCHARGE": _own_site},
    # Discard in transit (D75); the Site rejects on arrival via its Delivery Decision.
    "JOB_DISCARD": {"VOLUNTEER": _own_job},
    "AVAILABILITY_TOGGLE": {"VOLUNTEER": _self},
    # Org Admin active Jobs map with live positions (D27, D92, D93).
    "ORG_JOBS_VIEW": {"ORG_ADMIN": _own_org, "PLATFORM_ADMIN": _all},
    # Verify Organization: Stubbed as a status change by Platform Admin (D14, D91).
    "ORG_STATUS_CHANGE": {"PLATFORM_ADMIN": _all},
    "DONOR_STATUS_CHANGE": {"PLATFORM_ADMIN": _all},
    "AUDIT_VIEW": _PEOPLE_ON_LISTING,
    "IMPACT_VIEW": {
        "DONOR": _own_donor,
        "SITE_INCHARGE": _own_site,
        "VOLUNTEER": _own_job,  # own summary (impact-dashboard 06)
        "ORG_ADMIN": _own_org,
        "PLATFORM_ADMIN": _all,
    },
    "SAFETY_METRICS_VIEW": {"PLATFORM_ADMIN": _all},
    # Take a journey off the public dashboard (D93).
    "JOURNEY_HIDE": {"PLATFORM_ADMIN": _all},
}
ACTIONS = tuple(PERMISSIONS)

# Site settings a role may change (D92). Sensitive flag and address stay with the
# Org Admin so a shared phone can't expose a women's shelter (D27).
SITE_FIELDS: dict[str, frozenset[str]] = {
    "SITE_INCHARGE": frozenset({"storagePlates"}),
    "ORG_ADMIN": frozenset(
        {
            "storagePlates",
            "mealServices",
            "diets",
            "canReheat",
            "sensitive",
            "exactAddress",
            "location",
        }
    ),
}


def site_fields_denied(role: str, fields: Iterable[str]) -> list[str]:
    """Fields of a Site settings change the role may not make (sorted)."""
    allowed = SITE_FIELDS.get(role, frozenset())
    return sorted(f for f in fields if f not in allowed)


def can(active_role: ActiveRole, action: str, resource: Resource) -> Access:
    rules = PERMISSIONS.get(action)
    if rules is None:
        raise ValueError(f"Unknown action {action!r}")
    rule = rules.get(active_role.role)
    if rule is None:
        return _deny("WRONG_ROLE")
    return ALLOW if rule(active_role, resource) else _deny("NOT_YOURS")


# --- Active role ---


@dataclass(frozen=True)
class Membership:
    """A RoleMembership (data-model §2.1)."""

    role: str
    scope_id: str | None
    status: str  # INVITED | ACTIVE | SUSPENDED | REMOVED
    onboarded_at: str | None = None

    def as_active_role(self, user_id: str) -> ActiveRole:
        return ActiveRole(user_id=user_id, role=self.role, scope_id=self.scope_id)


ROLE_NOT_HELD = _deny("ROLE_NOT_HELD")


def resolve_active_role(
    memberships: Iterable[Membership], header: str | None
) -> Membership | Access:
    """The membership `X-Active-Role` names, or `ROLE_NOT_HELD`.

    INVITED and SUSPENDED memberships resolve: the caller asks for onboarding
    or applies `suspension_check`. REMOVED counts as not held.
    """
    try:
        wanted = parse_active_role(header or "", user_id="")
    except ValueError:
        return ROLE_NOT_HELD
    for m in memberships:
        if m.role == wanted.role and m.scope_id == wanted.scope_id and m.status != "REMOVED":
            return m
    return ROLE_NOT_HELD


# --- Suspension ---

# Actions that start something new. Anything else (view, withdraw, finishing a
# running Job) stays allowed so food already moving still arrives.
NEW_ACTIONS = frozenset(
    {"LISTING_CREATE", "LISTING_CONFIRM", "OFFER_RESPOND", "JOB_ACCEPT", "HEADCOUNT_UPDATE"}
)


def suspension_check(
    action: str,
    *,
    donor_status: str | None = None,
    org_status: str | None = None,
    membership_status: str | None = None,
) -> Access:
    """`403 SUSPENDED` / `ORG_NOT_VERIFIED` for new actions; running Jobs may finish."""
    if action not in NEW_ACTIONS:
        return ALLOW
    if "SUSPENDED" in (donor_status, org_status, membership_status):
        return _deny("SUSPENDED")
    if org_status is not None and org_status != "VERIFIED":
        return _deny("ORG_NOT_VERIFIED")
    return ALLOW
