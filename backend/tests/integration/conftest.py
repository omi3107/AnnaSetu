from dataclasses import replace
from datetime import datetime, timedelta, timezone

import pytest
from moto import mock_aws

REGION = "ap-south-1"  # all data stays in India


@pytest.fixture(autouse=True)
def aws(monkeypatch):
    """Mock every AWS call with moto; fake credentials so nothing reaches real AWS."""
    for key in ("AWS_PROFILE", "AWS_SESSION_TOKEN", "AWS_SECURITY_TOKEN"):
        monkeypatch.delenv(key, raising=False)
    monkeypatch.setenv("AWS_ACCESS_KEY_ID", "testing")
    monkeypatch.setenv("AWS_SECRET_ACCESS_KEY", "testing")
    monkeypatch.setenv("AWS_DEFAULT_REGION", REGION)
    with mock_aws():
        yield REGION


def pytest_collection_modifyitems(items):
    for item in items:
        if "integration" in item.path.parts:
            item.add_marker(pytest.mark.integration)


def _create_table(client, name, gsis=()):
    attrs = {"pk", "sk"}
    indexes = []
    for index, hash_key, range_key in gsis:
        attrs |= {hash_key, range_key}
        indexes.append(
            {
                "IndexName": index,
                "KeySchema": [
                    {"AttributeName": hash_key, "KeyType": "HASH"},
                    {"AttributeName": range_key, "KeyType": "RANGE"},
                ],
                "Projection": {"ProjectionType": "ALL"},
            }
        )
    params = dict(
        TableName=name,
        KeySchema=[
            {"AttributeName": "pk", "KeyType": "HASH"},
            {"AttributeName": "sk", "KeyType": "RANGE"},
        ],
        AttributeDefinitions=[{"AttributeName": a, "AttributeType": "S"} for a in sorted(attrs)],
        BillingMode="PAY_PER_REQUEST",
    )
    if indexes:
        params["GlobalSecondaryIndexes"] = indexes
    client.create_table(**params)
    return name


@pytest.fixture
def ddb(aws):
    import boto3

    return boto3.client("dynamodb", region_name=aws)


@pytest.fixture
def core_table(ddb):
    """Same keys and GSIs as infra DataStack."""
    gsis = [(f"GSI{n}", f"gsi{n}pk", f"gsi{n}sk") for n in range(1, 9)]
    return _create_table(ddb, "core", gsis)


@pytest.fixture
def audit_table(ddb):
    return _create_table(ddb, "audit", [("byActor", "byActorPk", "byActorSk")])


@pytest.fixture
def connections_table(ddb):
    return _create_table(
        ddb,
        "connections",
        [("byConnection", "connectionId", "pk"), ("byUser", "userId", "connectionId")],
    )


@pytest.fixture
def events_client(aws):
    import boto3

    return boto3.client("events", region_name=aws)


@pytest.fixture
def sqs_client(aws):
    import boto3

    return boto3.client("sqs", region_name=aws)


@pytest.fixture
def domain_bus(events_client, sqs_client):
    """Bus plus a rule that copies every event to a capture queue we can read."""
    bus = "annasetu-domain-test"
    events_client.create_event_bus(Name=bus)
    url = sqs_client.create_queue(QueueName="capture")["QueueUrl"]
    arn = sqs_client.get_queue_attributes(QueueUrl=url, AttributeNames=["QueueArn"])["Attributes"][
        "QueueArn"
    ]
    events_client.put_rule(
        Name="capture-all", EventBusName=bus, EventPattern='{"source": ["annasetu"]}'
    )
    events_client.put_targets(
        Rule="capture-all", EventBusName=bus, Targets=[{"Id": "q", "Arn": arn}]
    )
    return {"name": bus, "capture_url": url}


@pytest.fixture
def dead_letter_url(sqs_client):
    return sqs_client.create_queue(QueueName="domain-dlq")["QueueUrl"]


@pytest.fixture
def drain(sqs_client):
    """drain(url) -> all message bodies currently in that queue (and removes them)."""
    import json

    def _drain(url):
        bodies = []
        while True:
            msgs = sqs_client.receive_message(QueueUrl=url, MaxNumberOfMessages=10)
            if not msgs.get("Messages"):
                return bodies
            for m in msgs["Messages"]:
                bodies.append(json.loads(m["Body"]))
                sqs_client.delete_message(QueueUrl=url, ReceiptHandle=m["ReceiptHandle"])

    return _drain


@pytest.fixture
def rest_env(monkeypatch, core_table, audit_table, domain_bus, dead_letter_url):
    """Env vars `wiring` reads, pointing at the moto tables, bus and DLQ."""
    from annasetu.adapters import wiring

    wiring.client.cache_clear()
    wiring.spend_meter.cache_clear()
    for name, value in {
        "CORE_TABLE": core_table,
        "AUDIT_TABLE": audit_table,
        "EVENT_BUS_NAME": domain_bus["name"],
        "EVENT_DLQ_URL": dead_letter_url,
    }.items():
        monkeypatch.setenv(name, value)
    yield
    wiring.client.cache_clear()
    wiring.spend_meter.cache_clear()


@pytest.fixture
def media_bucket(aws, monkeypatch):
    """A moto S3 bucket, set as MEDIA_BUCKET for `wiring`."""
    import boto3

    boto3.client("s3", region_name=aws).create_bucket(
        Bucket="media-test", CreateBucketConfiguration={"LocationConstraint": aws}
    )
    monkeypatch.setenv("MEDIA_BUCKET", "media-test")
    return "media-test"


@pytest.fixture
def put_membership(ddb, core_table):
    """put_membership(user, role, scope, status='ACTIVE') writes a RoleMembership."""

    def _put(user_id, role, scope_id=None, status="ACTIVE"):
        sk = f"ROLE#{role}#{scope_id}" if scope_id else f"ROLE#{role}"
        ddb.put_item(
            TableName=core_table,
            Item={
                "pk": {"S": f"USER#{user_id}"},
                "sk": {"S": sk},
                "status": {"S": status},
                "version": {"N": "1"},
            },
        )

    return _put


def _api_event(
    method,
    *,
    sub="u1",
    email="a@x.in",
    body=None,
    headers=None,
    path_params=None,
    resource=None,
):
    """An API Gateway REST proxy event as the Cognito authorizer passes it on."""
    import json

    return {
        "httpMethod": method,
        "resource": resource,
        "headers": headers or {},
        "pathParameters": path_params,
        "body": None if body is None else json.dumps(body),
        "requestContext": {"authorizer": {"claims": {"sub": sub, "email": email}} if sub else {}},
    }


@pytest.fixture
def uow(ddb, core_table, audit_table, events_client, sqs_client, domain_bus, dead_letter_url):
    from annasetu.adapters.event_publisher import EventBridgePublisher
    from annasetu.adapters.unit_of_work import UnitOfWork

    publisher = EventBridgePublisher(
        events_client,
        sqs_client,
        bus_name=domain_bus["name"],
        dead_letter_url=dead_letter_url,
        sleep=lambda _s: None,
    )
    return UnitOfWork(ddb, core_table=core_table, audit_table=audit_table, publisher=publisher)


@pytest.fixture
def api_event():
    """api_event(method, sub=, email=, body=, headers=, path_params=) -> REST proxy event."""
    return _api_event


class FakeOfferScheduler:
    """Records Offer timers (ADR 0004) instead of calling EventBridge Scheduler."""

    def __init__(self):
        self.active: dict[str, dict] = {}
        self.cancelled: list[str] = []

    def schedule(self, share_id, listing_id, *, remind_at, reply_by):
        self.active[share_id] = {
            "listingId": listing_id,
            "remindAt": remind_at,
            "replyBy": reply_by,
        }
        return [f"offer-{share_id}-REMIND", f"offer-{share_id}-TIMEOUT"]

    def cancel(self, share_id):
        self.cancelled.append(share_id)
        self.active.pop(share_id, None)


class MatchingWorld:
    """A small Delhi: one verified Organization, Sites with Dinner 19:00–01:00, one Listing."""

    IST = timezone(timedelta(hours=5, minutes=30))
    NOW = datetime(2026, 12, 18, 17, 0, tzinfo=IST)
    LISTING = "01JLISTINGMATCH00000000000"
    PICKUP = {"lat": 28.6315, "lng": 77.2167, "area": "Connaught Place", "city": "delhi"}

    def __init__(self, ddb, core_table, uow):
        self.ddb, self.table, self.uow = ddb, core_table, uow
        self.offers = FakeOfferScheduler()

    def put(self, item):
        from annasetu.adapters.dynamo_codec import to_item

        self.ddb.put_item(TableName=self.table, Item=to_item(item))

    def org(self, org_id="O1", status="VERIFIED"):
        self.put(
            {
                "pk": f"ORG#{org_id}",
                "sk": "PROFILE",
                "orgId": org_id,
                "verificationStatus": status,
                "version": 1,
            }
        )

    def site(
        self,
        site_id,
        need=None,
        *,
        org_id="O1",
        headcount="auto",
        received=0,
        km=2.0,
        diets=("VEG", "NON_VEG"),
        capacity=100,
        **extra,
    ):
        lat = self.PICKUP["lat"] + km / 111.0
        self.put(
            {
                "pk": f"ORG#{org_id}",
                "sk": f"SITE#{site_id}",
                "siteId": site_id,
                "orgId": org_id,
                "area": f"Area {site_id}",
                "city": "delhi",
                "location": {"lat": lat, "lng": self.PICKUP["lng"]},
                "capacity": capacity,
                "diets": list(diets),
                "canReheat": True,
                "mealServices": [
                    {
                        "mealServiceId": "ms-dinner",
                        "name": "Dinner",
                        "start": "19:00",
                        "end": "01:00",
                    }
                ],
                "gsi6pk": "CITY#delhi#SITES",
                "gsi6sk": f"SITE#{site_id}",
                "gsi7pk": f"ENTITY#{site_id}",
                "gsi7sk": "META",
                "version": 1,
                **extra,
            }
        )
        hc = need if headcount == "auto" else headcount
        if hc is not None or received:
            self.put(
                {
                    "pk": f"SITE#{site_id}",
                    "sk": "HC#2026-12-18#ms-dinner",
                    "headcount": hc,
                    "platesReceived": received,
                    "version": 1,
                }
            )

    def listing(self, plates=300, dishes=(("rice", "VEG"), ("dal", "VEG")), **meta):
        safe_until = self.NOW + timedelta(hours=5)
        self.put(
            {
                "pk": f"LST#{self.LISTING}",
                "sk": "META",
                "listingId": self.LISTING,
                "donorId": "d1",
                "state": "OPEN",
                "plates": plates,
                "verdict": "SAFE",
                "reasons": [],
                "safeUntil": safe_until.isoformat(),
                "expired": False,
                "rulesVersion": "safety_rules_v1",
                "pickupAddress": self.PICKUP,
                "holdingState": "HOT",
                "photoKeys": ["p1"],
                "gsi1pk": "DONOR#d1",
                "gsi1sk": "LST#OPEN#2026-12-18T11:00:00.000Z",
                "version": 1,
                **meta,
            }
        )
        for dish_id, diet, *rest in dishes:
            self.put(
                {
                    "pk": f"LST#{self.LISTING}",
                    "sk": f"DISH#{dish_id}",
                    "dishId": dish_id,
                    "name": dish_id.title(),
                    "diet": diet,
                    "indivisible": bool(rest and rest[0]),
                }
            )

    def ports(self, rules=None):
        from annasetu.adapters.listing_store import ListingStore
        from annasetu.adapters.matching_store import MatchingStore
        from annasetu.adapters.travel import FakeTravel, Fallback
        from annasetu.config.loader import load_config
        from annasetu.domain.matching import MatchRules
        from annasetu.services.matching import MatchingPorts

        cfg = load_config("match_rules_v1")
        return MatchingPorts(
            uow=self.uow,
            listings=ListingStore(self.ddb, core_table=self.table),
            store=MatchingStore(self.ddb, core_table=self.table),
            travel=FakeTravel(Fallback.from_rules_data(cfg.data)),
            offers=self.offers,
            rules=rules or MatchRules.from_config(cfg),
        )

    def shares(self):
        return sorted(self.ports().store.shares(self.LISTING), key=lambda s: s["siteId"])

    def meta(self):
        return self.ports().listings.load(self.LISTING).meta


@pytest.fixture
def world(ddb, core_table, uow):
    w = MatchingWorld(ddb, core_table, uow)
    w.org()
    return w


@pytest.fixture
def audit_log(ddb, audit_table):
    """Every Audit entry (scan: tests only)."""
    from annasetu.adapters.dynamo_codec import from_item

    return lambda: [from_item(i) for i in ddb.scan(TableName=audit_table)["Items"]]


@pytest.fixture
def events(drain, domain_bus):
    return lambda: [b["detail"] for b in drain(domain_bus["capture_url"])]


class FakeJobScheduler:
    """Records Job timers (ADR 0005) instead of calling EventBridge Scheduler."""

    def __init__(self):
        self.active: dict[str, dict] = {}
        self.cancelled: list[str] = []

    def schedule(self, name, at, payload):
        self.active[name] = {"at": at, **payload}

    def cancel(self, name):
        self.cancelled.append(name)
        self.active.pop(name, None)


class FakeClockScheduler:
    def __init__(self):
        self.cancelled, self.scheduled = [], []

    def schedule(self, listing_id, alerts, safe_until):
        self.scheduled.append((listing_id, safe_until))
        return []

    def cancel(self, listing_id):
        self.cancelled.append(listing_id)


class FakeMedia:
    def __init__(self):
        self.uploaded: set[str] = set()

    def presign_put(self, key, content_type):
        return f"https://put/{key}"

    def presign_get(self, key, expires_s=3600):
        return f"https://get/{key}"

    def size(self, key):
        return 1000 if key in self.uploaded else None


class JobsWorld:
    """A MatchingWorld with one accepted Share at S1 (Org O1) and trained Volunteers."""

    def __init__(self, world):
        self.w = world
        self.timers = FakeJobScheduler()
        self.clock = FakeClockScheduler()
        self.media = FakeMedia()
        from annasetu.adapters.tracker import FakeTracker

        self.tracker = FakeTracker()
        self.NOW = world.NOW
        self.LISTING = world.LISTING

    def volunteer(self, user_id, *, org_id="O1", available=True, trained=True, plates=40):
        item = {
            "pk": f"ORG#{org_id}",
            "sk": f"VOL#{user_id}",
            "userId": user_id,
            "orgId": org_id,
            "vehicle": "SCOOTER",
            "capacityPlates": plates,
            "available": available,
            "version": 1,
        }
        if trained:
            item["trainingCompletedAt"] = "2026-12-01T00:00:00.000Z"
        if available:
            item["gsi5pk"], item["gsi5sk"] = f"ORG#{org_id}#AVAILABLE", f"VOL#{user_id}"
        self.w.put(item)
        return self.who(user_id, org_id)

    @staticmethod
    def who(user_id, org_id="O1"):
        from annasetu.domain.audit import Actor
        from annasetu.domain.permissions import Membership

        return {
            "user_id": user_id,
            "membership": Membership("VOLUNTEER", org_id, "ACTIVE"),
            "actor": Actor(user_id, f"VOLUNTEER:{org_id}"),
        }

    def accept(self, site_id="S1", plates=None):
        from annasetu.domain.audit import Actor
        from annasetu.domain.permissions import Membership
        from annasetu.services.matching import accept_share, start_matching

        if not self.w.shares():
            start_matching(self.w.ports(), self.LISTING, now=self.NOW)
        share = next(s for s in self.w.shares() if s["siteId"] == site_id)
        accept_share(
            self.w.ports(),
            share["shareId"],
            user_id=f"u-{site_id}",
            membership=Membership("SITE_INCHARGE", site_id, "ACTIVE"),
            actor=Actor(f"u-{site_id}", f"SITE_INCHARGE:{site_id}"),
            decision=None,
            reason=None,
            plates=plates,
            now=self.NOW + timedelta(minutes=1),
        )
        return share["shareId"]

    def share(self, share_id):
        return self.ports().store.entity(share_id)

    def ports(self):
        from annasetu.adapters.job_store import JobStore
        from annasetu.config.loader import load_config
        from annasetu.domain.jobs import JobRules
        from annasetu.services.jobs import JobsPorts

        base = self.w.ports()
        return JobsPorts(
            uow=base.uow,
            listings=base.listings,
            store=JobStore(self.w.ddb, core_table=self.w.table),
            rules=JobRules.from_config(load_config("job_rules_v1")),
            timers=self.timers,
            tracker=self.tracker,
            travel=base.travel,
            serve_buffer=base.rules.serve_buffer,
            safety_rules=self.safety_rules(),
            matching=replace(base, clock=self.clock),
            media=self.media,
        )

    @staticmethod
    def safety_rules():
        from annasetu.config.loader import load_config
        from annasetu.domain.safety import SafetyRules

        cfg = load_config("safety_rules_v1")
        return SafetyRules.from_data(cfg.version, cfg.data)

    def assess(self, cooked_minutes_ago=60, holding="HOT"):
        """Give the Listing a real Assessment (cooked N minutes before NOW)."""
        from annasetu.services.food_safety import _assess_record, _verdict_fields

        cooked = self.NOW - timedelta(minutes=cooked_minutes_ago)
        self.w.put(
            {
                **self.w.meta(),
                "pk": f"LST#{self.LISTING}",
                "sk": "META",
                "cookedAt": cooked.isoformat(),
                "holdingState": holding,
            }
        )
        record = self.w.ports().listings.load(self.LISTING)
        a = _assess_record(record, self.NOW, self.safety_rules())
        self.w.put({**record.meta, "pk": f"LST#{self.LISTING}", "sk": "META", **_verdict_fields(a)})
        return a


@pytest.fixture
def jobs(world):
    """One Site S1 (Sensitive, need 150) and a 150-Plate Listing, matched and accepted."""
    world.site("S1", 150, sensitive=True, name="Women's shelter Sector 3")
    world.listing(150)
    jw = JobsWorld(world)
    jw.share_id = jw.accept("S1")
    return jw


@pytest.fixture
def jobs_world(world):
    """A bare JobsWorld: the test adds its own Sites, Listing and Shares."""
    return JobsWorld(world)
