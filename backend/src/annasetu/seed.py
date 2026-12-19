"""Demo seed loader (accounts-roles 07; D62, D76).

Builds the demo world from `data/seed/world.json` plus a local, git-ignored
`emails.local.json` (user key → email): Cognito users in their role groups, and
DynamoDB Users, RoleMemberships, Organizations (VERIFIED), Sites, Donors and
VolunteerProfiles. Safe to re-run: existing users are reused and records are
written with fixed ids (a re-run overwrites them with the same data).

Run with `scripts/seed.py`; `--dry-run` prints the plan and touches nothing.
"""

import json
from collections.abc import Callable, Mapping
from dataclasses import dataclass, field
from datetime import date, timedelta
from pathlib import Path
from typing import Any

from annasetu.adapters.dynamo_codec import to_item
from annasetu.adapters.notification_store import member_index

VEHICLE_PLATES = {"SCOOTER": 40, "CAR": 150}  # config/vehicles.json (D88)
SEED_AT = "2026-12-18T00:00:00Z"


@dataclass
class Plan:
    users: dict[str, list[tuple[str, str | None]]] = field(default_factory=dict)  # key → roles
    items: list[dict[str, Any]] = field(default_factory=list)

    def role(self, user: str, role: str, scope: str | None) -> None:
        self.users.setdefault(user, []).append((role, scope))

    def put(self, pk: str, sk: str, **fields: Any) -> None:
        self.items.append({"pk": pk, "sk": sk, "version": 1, **fields})


def plan(world: Mapping[str, Any], demo_date: date | None = None) -> Plan:
    """What the demo world needs, before any user exists (pure).

    `demo_date` (IST) gets each Site's `demoHeadcount` for its Meal Services; the day
    before gets `yesterdayHeadcount` where set (site-ops 06). None → no Headcounts."""
    p = Plan()
    city = world["city"]
    templates = world.get("mealServiceTemplates") or {}
    for admin in world["platformAdmins"]:
        p.role(admin, "PLATFORM_ADMIN", None)
    for org in world["orgs"]:
        org_id = org["orgId"]
        p.put(
            f"ORG#{org_id}",
            "PROFILE",
            orgId=org_id,
            name=org["name"],
            orgType=org["orgType"],
            verificationStatus="VERIFIED",  # criterion 14 (D13, D14)
            city=city,
        )
        p.role(org["admin"], "ORG_ADMIN", org_id)
        suffix = org_id[-2:]
        vehicles = world["volunteers"]["vehicles"]
        for n in range(world["volunteers"]["perOrg"]):
            user = f"vol-{suffix}-{n + 1}"
            p.role(user, "VOLUNTEER", org_id)
            vehicle = vehicles[n % len(vehicles)]
            p.put(
                f"ORG#{org_id}",
                f"VOL#{{user:{user}}}",
                orgId=org_id,
                vehicle=vehicle,
                capacityPlates=VEHICLE_PLATES[vehicle],
                available=False,
                trainingCompletedAt=SEED_AT,
            )
    for site in world["sites"]:
        p.put(
            f"ORG#{site['orgId']}",
            f"SITE#{site['siteId']}",
            siteId=site["siteId"],
            orgId=site["orgId"],
            name=site["name"],
            area=site["area"],
            city=city,
            location=site["location"],
            sensitive=site["sensitive"],
            purpose=site["purpose"],
            capacity=site["capacity"],
            diets=["VEG", "NON_VEG"],
            canReheat=False,  # unknown: worst case (CLAUDE.md)
            storagePlates=0,
            mealServices=[dict(m) for m in templates.get(site.get("kind", ""), [])],
            source=f"DUSIB occupancy report, NS {site['nsCode']}, 18 Dec 2026",
            gsi6pk=f"CITY#{city}#SITES",
            gsi6sk=f"SITE#{site['siteId']}",
            gsi7pk=f"ENTITY#{site['siteId']}",
            gsi7sk="META",
        )
        p.role(site["incharge"], "SITE_INCHARGE", site["siteId"])
        if demo_date is not None:
            _headcounts(p, site, templates.get(site.get("kind", ""), []), demo_date)
    for donor in world["donors"]:
        fields = {k: v for k, v in donor.items() if k != "user"}
        p.put(
            f"DONOR#{donor['donorId']}",
            "PROFILE",
            **fields,
            status="ACTIVE",
            termsVersion="terms_v1",
            termsAcceptedAt=SEED_AT,
            createdBy=f"{{user:{donor['user']}}}",
        )
        p.role(donor["user"], "DONOR", donor["donorId"])
    return p


def _headcounts(
    p: Plan, site: Mapping[str, Any], services: list[Mapping[str, Any]], demo_date: date
) -> None:
    """Demo-evening Headcounts (D92): a re-run resets Plates received to 0."""
    for day, value in (
        (demo_date, site.get("demoHeadcount")),
        (demo_date - timedelta(days=1), site.get("yesterdayHeadcount")),
    ):
        if value is None:
            continue  # left empty: matching uses the estimate (capacity × 0.7)
        for ms in services:
            p.put(
                f"SITE#{site['siteId']}",
                f"HC#{day.isoformat()}#{ms['mealServiceId']}",
                siteId=site["siteId"],
                date=day.isoformat(),
                mealServiceId=ms["mealServiceId"],
                headcount=int(value),
                platesReceived=0,
                estimated=False,
                updatedAt=SEED_AT,
            )


def missing_emails(p: Plan, emails: Mapping[str, str]) -> list[str]:
    return sorted(k for k in p.users if not emails.get(k))


def _resolve(value: Any, subs: Mapping[str, str]) -> Any:
    """Replace `{user:<key>}` placeholders with Cognito `sub`s."""
    if isinstance(value, str):
        for key, sub in subs.items():
            value = value.replace(f"{{user:{key}}}", sub)
        return value
    if isinstance(value, dict):
        return {k: _resolve(v, subs) for k, v in value.items()}
    if isinstance(value, list):
        return [_resolve(v, subs) for v in value]
    return value


def ensure_user(cognito: Any, pool_id: str, email: str) -> str:
    """The Cognito `sub` for `email`, creating the user (no invite email) if needed."""
    try:
        user = cognito.admin_get_user(UserPoolId=pool_id, Username=email)
    except cognito.exceptions.UserNotFoundException:
        user = cognito.admin_create_user(
            UserPoolId=pool_id,
            Username=email,
            UserAttributes=[
                {"Name": "email", "Value": email},
                {"Name": "email_verified", "Value": "true"},
            ],
            MessageAction="SUPPRESS",
        )["User"]
    attrs = user.get("UserAttributes") or user.get("Attributes") or []
    return next(a["Value"] for a in attrs if a["Name"] == "sub")


def apply(
    p: Plan,
    emails: Mapping[str, str],
    *,
    cognito: Any,
    pool_id: str,
    dynamodb: Any,
    core_table: str,
    log: Callable[[str], None] = print,
) -> dict[str, str]:
    """Create users, groups and records. Returns user key → sub."""
    missing = missing_emails(p, emails)
    if missing:
        raise ValueError(f"No email for: {', '.join(missing)} (add them to emails.local.json)")
    subs: dict[str, str] = {}
    for key, roles in p.users.items():
        sub = ensure_user(cognito, pool_id, emails[key])
        subs[key] = sub
        for role, _ in roles:
            cognito.admin_add_user_to_group(
                UserPoolId=pool_id, Username=emails[key], GroupName=role
            )
        dynamodb.put_item(
            TableName=core_table,
            Item=to_item(
                {
                    "pk": f"USER#{sub}",
                    "sk": "PROFILE",
                    "version": 1,
                    "userId": sub,
                    "email": emails[key],
                    "name": key,
                    "preferredLanguage": "en",
                    "notificationPrefs": {"email": True, "push": True},
                    "createdAt": SEED_AT,
                }
            ),
        )
        for role, scope in roles:
            dynamodb.put_item(
                TableName=core_table,
                Item=to_item(
                    {
                        "pk": f"USER#{sub}",
                        "sk": f"ROLE#{role}#{scope}" if scope else f"ROLE#{role}",
                        "version": 1,
                        "status": "ACTIVE",
                        "onboardedAt": SEED_AT,
                        **member_index(role, scope or None, sub),
                    }
                ),
            )
        log(f"user {key}: {', '.join(r for r, _ in roles)}")
    for item in p.items:
        dynamodb.put_item(TableName=core_table, Item=to_item(_resolve(item, subs)))
    log(f"{len(p.items)} records written")
    return subs


def describe(p: Plan) -> list[str]:
    """Dry-run lines: users with roles, then record keys."""
    lines = [
        f"user {k}: {', '.join(f'{r}:{s}' if s else r for r, s in v)}" for k, v in p.users.items()
    ]
    return lines + [f"put {i['pk']} {i['sk']}" for i in p.items]


def load_world(seed_dir: Path) -> tuple[dict[str, Any], dict[str, str]]:
    world = json.loads((seed_dir / "world.json").read_text(encoding="utf-8"))
    local = seed_dir / "emails.local.json"
    emails = json.loads(local.read_text(encoding="utf-8")) if local.exists() else {}
    return world, {k: v for k, v in emails.items() if not k.startswith("_")}
