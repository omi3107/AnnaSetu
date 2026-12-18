"""Demo seed loader against moto Cognito + DynamoDB (accounts-roles 07; criterion 14)."""

import json
from pathlib import Path

import pytest

from annasetu import seed
from annasetu.adapters.accounts import AccountStore
from annasetu.adapters.dynamo_codec import from_item

SEED_DIR = Path(__file__).resolve().parents[3] / "data" / "seed"
ROLES = ("DONOR", "SITE_INCHARGE", "VOLUNTEER", "ORG_ADMIN", "PLATFORM_ADMIN")


@pytest.fixture
def world():
    return json.loads((SEED_DIR / "world.json").read_text(encoding="utf-8"))


class FakeCognito:
    """The few Cognito admin calls the loader uses (moto's Cognito needs an extra package)."""

    class exceptions:  # noqa: N801 - mirrors boto3's client.exceptions
        class UserNotFoundException(Exception):
            pass

    def __init__(self):
        self.users: dict[str, str] = {}
        self.groups: dict[str, set[str]] = {r: set() for r in ROLES}

    def admin_get_user(self, *, UserPoolId, Username):  # noqa: N803
        if Username not in self.users:
            raise self.exceptions.UserNotFoundException(Username)
        return {"UserAttributes": [{"Name": "sub", "Value": self.users[Username]}]}

    def admin_create_user(self, *, UserPoolId, Username, UserAttributes, MessageAction):  # noqa: N803
        assert MessageAction == "SUPPRESS"
        self.users[Username] = f"sub-{len(self.users) + 1}"
        return {"User": {"Attributes": [{"Name": "sub", "Value": self.users[Username]}]}}

    def admin_add_user_to_group(self, *, UserPoolId, Username, GroupName):  # noqa: N803
        self.groups[GroupName].add(Username)


@pytest.fixture
def pool(aws):
    return FakeCognito(), "pool-1"


def emails_for(p):
    return {k: f"{k}@example.test" for k in p.users}


def test_plan_matches_d62_sizes_and_privacy(world):
    p = seed.plan(world)
    roles = [r for rs in p.users.values() for r, _ in rs]
    assert roles.count("VOLUNTEER") == 15 and roles.count("DONOR") == 3
    assert roles.count("SITE_INCHARGE") == 6 and roles.count("ORG_ADMIN") == 3
    sites = [i for i in p.items if i["sk"].startswith("SITE#")]
    assert len(sites) == 6 and sum(s["sensitive"] for s in sites) == 3
    for s in sites:
        assert s["capacity"] > 0 and s["purpose"] and s["source"].startswith("DUSIB")
        assert not {"phone", "staff", "contact", "exactAddress"} & set(s)
    orgs = [i for i in p.items if i["pk"].startswith("ORG#") and i["sk"] == "PROFILE"]
    assert {o["verificationStatus"] for o in orgs} == {"VERIFIED"}


def test_missing_emails_block_apply(world, pool, ddb, core_table):
    cognito, pool_id = pool
    p = seed.plan(world)
    with pytest.raises(ValueError, match="No email for"):
        seed.apply(p, {}, cognito=cognito, pool_id=pool_id, dynamodb=ddb, core_table=core_table)


def test_apply_creates_signable_users_and_is_idempotent(world, pool, ddb, core_table):
    cognito, pool_id = pool
    p = seed.plan(world)
    emails = emails_for(p)
    subs = seed.apply(
        p,
        emails,
        cognito=cognito,
        pool_id=pool_id,
        dynamodb=ddb,
        core_table=core_table,
        log=lambda _: None,
    )
    count = ddb.scan(TableName=core_table)["Count"]
    again = seed.apply(
        p,
        emails,
        cognito=cognito,
        pool_id=pool_id,
        dynamodb=ddb,
        core_table=core_table,
        log=lambda _: None,
    )
    assert again == subs and ddb.scan(TableName=core_table)["Count"] == count
    assert len(cognito.users) == len(p.users)

    store = AccountStore(ddb, core_table=core_table)
    held = {m.role for sub in subs.values() for m in store.memberships(sub)}
    assert held == set(ROLES)  # every demo role exists and is ACTIVE
    donor = store.donor("01KSEED0D0N0R0000000000001")
    assert donor["createdBy"] == subs["donor1"] and donor["termsVersion"] == "terms_v1"
    assert len(cognito.groups["VOLUNTEER"]) == 15
    vol = ddb.get_item(
        TableName=core_table,
        Key={"pk": {"S": "ORG#01KSEED0RG00000000000000A1"}, "sk": {"S": f"VOL#{subs['vol-A1-1']}"}},
    )["Item"]
    assert from_item(vol)["capacityPlates"] == 40


def test_describe_lists_users_and_records(world):
    lines = seed.describe(seed.plan(world))
    assert "user admin1: PLATFORM_ADMIN" in lines
    assert any(line.startswith("put ORG#") for line in lines)
