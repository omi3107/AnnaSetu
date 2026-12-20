"""Build adapters from the Lambda environment (names set by infra `grants.py`)."""

import functools
import os
from typing import Any

import boto3
from botocore.config import Config

from annasetu.adapters.event_publisher import EventBridgePublisher
from annasetu.adapters.idempotency import IdempotencyStore
from annasetu.adapters.unit_of_work import UnitOfWork


def env(name: str) -> str:
    value = os.environ.get(name)
    if not value:
        raise RuntimeError(f"Missing environment variable {name} (see infra grants.py)")
    return value


@functools.cache
def client(service: str) -> Any:
    """One boto3 client per service per Lambda container (reused across invocations)."""
    if service == "s3":
        return s3_client()
    return boto3.client(service)


def s3_client(region: str | None = None) -> Any:
    """S3 on the regional address with SigV4: the browser PUTs to presigned links,
    and the global address 307-redirects for new buckets, which fails CORS."""
    region = region or os.environ.get("AWS_REGION") or os.environ.get("AWS_DEFAULT_REGION")
    return boto3.client(
        "s3",
        region_name=region,
        endpoint_url=f"https://s3.{region}.amazonaws.com",
        config=Config(signature_version="s3v4", s3={"addressing_style": "virtual"}),
    )


def event_publisher() -> EventBridgePublisher:
    return EventBridgePublisher(
        client("events"),
        client("sqs"),
        bus_name=env("EVENT_BUS_NAME"),
        dead_letter_url=env("EVENT_DLQ_URL"),
    )


def unit_of_work() -> UnitOfWork:
    return UnitOfWork(
        client("dynamodb"),
        core_table=env("CORE_TABLE"),
        audit_table=env("AUDIT_TABLE"),
        publisher=event_publisher(),
    )


def idempotency_store() -> IdempotencyStore:
    return IdempotencyStore(client("dynamodb"), table=env("CORE_TABLE"))


def connection_store():
    from annasetu.adapters.connections import ConnectionStore

    return ConnectionStore(client("dynamodb"), table=env("CONNECTIONS_TABLE"))


def listing_access():
    from annasetu.adapters.listing_access import ListingAccessReader

    return ListingAccessReader(client("dynamodb"), table=env("CORE_TABLE"))


def account_store():
    from annasetu.adapters.accounts import AccountStore

    return AccountStore(client("dynamodb"), core_table=env("CORE_TABLE"))


def media_store():
    from annasetu.adapters.media import MediaStore

    return MediaStore(client("s3"), bucket=env("MEDIA_BUCKET"))


def role_memberships():
    from annasetu.adapters.role_memberships import RoleMemberships

    return RoleMemberships(client("dynamodb"), table=env("CORE_TABLE"))


def token_verifier():
    """None until a Cognito user pool is configured: callers must then deny."""
    from annasetu.adapters.cognito_tokens import CognitoTokenVerifier

    pool, app_client = os.environ.get("USER_POOL_ID"), os.environ.get("USER_POOL_CLIENT_ID")
    if not (pool and app_client):
        return None
    return CognitoTokenVerifier(region=env("AWS_REGION"), user_pool_id=pool, client_id=app_client)


@functools.cache
def ws_sender():
    """Sends to WebSocket clients via the stage's @connections endpoint (WS_ENDPOINT)."""
    from annasetu.adapters.ws_push import ApiGatewaySender

    return ApiGatewaySender(
        boto3.client("apigatewaymanagementapi", endpoint_url=env("WS_ENDPOINT"))
    )


def listing_store():
    from annasetu.adapters.listing_store import ListingStore

    return ListingStore(client("dynamodb"), core_table=env("CORE_TABLE"))


def clock_scheduler():
    """Clock-alert schedules; names set by infra `ApiStack.grant_clock_scheduling`."""
    from annasetu.adapters.clock_scheduler import EventBridgeClockScheduler

    return EventBridgeClockScheduler(
        client("scheduler"),
        group=env("CLOCK_SCHEDULE_GROUP"),
        target_arn=env("CLOCK_ALERT_TARGET_ARN"),
        role_arn=env("CLOCK_SCHEDULER_ROLE_ARN"),
    )


@functools.cache
def safety_rules():
    """The current Safety Rules (SAFETY_RULES env, default safety_rules_v1)."""
    from annasetu.config.loader import load_config
    from annasetu.domain.safety import SafetyRules

    cfg = load_config(os.environ.get("SAFETY_RULES", "safety_rules_v1"))
    return SafetyRules.from_data(cfg.version, cfg.data)


@functools.cache
def intake_rules():
    from annasetu.config.loader import load_config
    from annasetu.domain.intake import IntakeRules

    return IntakeRules.from_config(load_config("intake"))


@functools.cache
def donor_types():
    from annasetu.config.loader import load_config
    from annasetu.domain.onboarding import DonorTypes

    return DonorTypes.from_config(load_config("donor_types"))


@functools.cache
def terms():
    from annasetu.config.loader import load_config

    return load_config("terms")


@functools.cache
def spend_meter():
    """Credit guard (D110): DynamoDB counters when deployed; in-memory locally."""
    from annasetu.adapters.spend_guard import DynamoSpendMeter, MemorySpendMeter
    from annasetu.config.loader import load_config
    from annasetu.domain.spend import SpendLimits
    from annasetu.domain.timefmt import utc_now

    limits = SpendLimits.from_config(load_config(os.environ.get("SPEND_LIMITS", "spend_limits_v1")))
    if not os.environ.get("CORE_TABLE"):
        return MemorySpendMeter(limits, utc_now)
    return DynamoSpendMeter(client("dynamodb"), table=env("CORE_TABLE"), limits=limits, now=utc_now)


@functools.cache
def places():
    """Amazon Location when `PLACE_INDEX` is set (deployed); else the fake (local)."""
    from annasetu.adapters.places import FakePlaces, LocationPlaces

    index = os.environ.get("PLACE_INDEX")
    if not index:
        return FakePlaces()
    from annasetu.adapters.spend_guard import GuardedPlaces

    return GuardedPlaces(LocationPlaces(client("location"), index=index), spend_meter())


@functools.cache
def vehicles():
    """Usual Plates per vehicle (`config/vehicles.json`, D88)."""
    from annasetu.config.loader import load_config

    return dict(load_config("vehicles").data["capacityPlates"])


@functools.cache
def intake_ai_config():
    """Model ids, prompt, Polly voices, Follow-up wording (`config/intake_ai.json`)."""
    from annasetu.config.loader import load_config

    data = dict(load_config("intake_ai").data)
    data.update(data["models"][data["provider"]])  # mainModel / fallbackModel / questionModel
    return data


def _real_ai() -> bool:
    """Real AI services only when deployed (infra sets INTAKE_AI=aws); else local fakes."""
    return os.environ.get("INTAKE_AI") == "aws"


@functools.cache
def gemini_key() -> str:
    """Gemini API key from Secrets Manager (GEMINI_SECRET_ARN), read once per container."""
    return (
        client("secretsmanager")
        .get_secret_value(SecretId=env("GEMINI_SECRET_ARN"))["SecretString"]
        .strip()
    )


@functools.cache
def intake_model():
    """The extraction / question model chosen by `intake_ai.json` `provider` (D111)."""
    from annasetu.adapters.intake_ai import BedrockModel, FakeModel, FixtureFallback, GeminiModel
    from annasetu.adapters.spend_guard import GuardedModel

    if not _real_ai():
        return FakeModel()
    cfg = intake_ai_config()
    if cfg["provider"] == "gemini":
        real = GeminiModel(gemini_key, client("s3"), bucket=env("MEDIA_BUCKET"))
        guarded = GuardedModel(
            real,
            spend_meter(),
            fallback_model=cfg["fallbackModel"],
            main_meter="gemini",
            fallback_meter="gemini",
        )
        return FixtureFallback(guarded)
    real = BedrockModel(client("bedrock-runtime"), client("s3"), bucket=env("MEDIA_BUCKET"))
    return GuardedModel(real, spend_meter(), fallback_model=cfg["fallbackModel"])


@functools.cache
def intake_voice():
    from annasetu.adapters.intake_ai import FakeVoice, PollyVoice

    if not _real_ai():
        return FakeVoice()
    from annasetu.adapters.spend_guard import GuardedVoice

    return GuardedVoice(PollyVoice(client("polly")), spend_meter())


@functools.cache
def transcriber():
    from annasetu.adapters.intake_ai import FakeTranscriber, TranscribeJobs

    # Transcribe only with the Bedrock provider; the demo transcribes in the browser (D111).
    if not _real_ai() or intake_ai_config()["provider"] != "bedrock":
        return FakeTranscriber()
    return TranscribeJobs(client("transcribe"), bucket=env("MEDIA_BUCKET"))


def listing_push():
    """Push `listing.*` messages to the Listing's subscribers (no-op without WebSocket env)."""
    from annasetu.adapters.connections import subject_key
    from annasetu.adapters.ws_push import message, push_to_subscribers

    if not os.environ.get("WS_ENDPOINT"):
        return lambda type_, listing_id, data: None

    def notify(type_, listing_id, data):
        push_to_subscribers(
            connection_store(),
            ws_sender(),
            subject_key(listing_id=listing_id),
            message(type_, data, listing_id=listing_id),
        )

    return notify


def subject_push():
    """push(subject kwargs, type, data) to a Listing's or Job's subscribers (no-op without
    WebSocket env)."""
    from annasetu.adapters.connections import subject_key
    from annasetu.adapters.ws_push import message, push_to_subscribers

    if not os.environ.get("WS_ENDPOINT"):
        return lambda subject, type_, data: None

    def push(subject, type_, data):
        push_to_subscribers(
            connection_store(), ws_sender(), subject_key(**subject), message(type_, data, **subject)
        )

    return push


@functools.cache
def match_rules():
    """The current Match Rules (MATCH_RULES env, default match_rules_v1)."""
    from annasetu.config.loader import load_config
    from annasetu.domain.matching import MatchRules

    return MatchRules.from_config(load_config(os.environ.get("MATCH_RULES", "match_rules_v1")))


@functools.cache
def travel():
    """Amazon Location Routes v2 when `ROUTES_ENABLED` is set (deployed); else the fake."""
    from datetime import timedelta

    from annasetu.adapters.travel import FakeTravel, Fallback, LocationTravel
    from annasetu.config.loader import load_config

    data = load_config(os.environ.get("MATCH_RULES", "match_rules_v1")).data
    fallback = Fallback.from_rules_data(data)
    if not os.environ.get("ROUTES_ENABLED"):
        return FakeTravel(fallback)
    from annasetu.adapters.spend_guard import GuardedTravel

    ttl = timedelta(minutes=int(data["travelCacheMinutes"]))
    real = LocationTravel(client("geo-routes"), fallback, cache_ttl=ttl)
    return GuardedTravel(real, FakeTravel(fallback), spend_meter())


def matching_store():
    from annasetu.adapters.matching_store import MatchingStore

    return MatchingStore(client("dynamodb"), core_table=env("CORE_TABLE"))


def offer_scheduler():
    """Offer timers (ADR 0004); names set by infra `ApiStack.grant_offer_scheduling`."""
    from annasetu.adapters.offer_scheduler import EventBridgeOfferScheduler, NoOfferScheduler

    group = os.environ.get("OFFER_SCHEDULE_GROUP")
    if not group:
        return NoOfferScheduler()
    return EventBridgeOfferScheduler(
        client("scheduler"),
        group=group,
        target_arn=env("OFFER_TIMER_TARGET_ARN"),
        role_arn=env("OFFER_SCHEDULER_ROLE_ARN"),
    )


@functools.cache
def job_rules():
    """The current Job Rules (JOB_RULES env, default job_rules_v1)."""
    from annasetu.config.loader import load_config
    from annasetu.domain.jobs import JobRules

    return JobRules.from_config(load_config(os.environ.get("JOB_RULES", "job_rules_v1")))


def job_store():
    from annasetu.adapters.job_store import JobStore

    return JobStore(client("dynamodb"), core_table=env("CORE_TABLE"))


def site_scheduler():
    """Headcount reminder timers (site-ops 04, ADR 0004 pattern); set by infra `ApiStack._sites`."""
    from annasetu.adapters.job_scheduler import EventBridgeJobScheduler, NoJobScheduler

    group = os.environ.get("SITE_SCHEDULE_GROUP")
    if not group:
        return NoJobScheduler()
    return EventBridgeJobScheduler(
        client("scheduler"),
        group=group,
        target_arn=env("SITE_TIMER_TARGET_ARN"),
        role_arn=env("SITE_SCHEDULER_ROLE_ARN"),
    )


def job_scheduler():
    """Job timers (ADR 0005); names set by infra `ApiStack.grant_job_scheduling`."""
    from annasetu.adapters.job_scheduler import EventBridgeJobScheduler, NoJobScheduler

    group = os.environ.get("JOB_SCHEDULE_GROUP")
    if not group:
        return NoJobScheduler()
    return EventBridgeJobScheduler(
        client("scheduler"),
        group=group,
        target_arn=env("JOB_TIMER_TARGET_ARN"),
        role_arn=env("JOB_SCHEDULER_ROLE_ARN"),
    )


@functools.cache
def tracker():
    """Amazon Location Tracker when `JOB_TRACKER_NAME` is set (deployed); else the fake."""
    from annasetu.adapters.tracker import FakeTracker, LocationTracker

    name = os.environ.get("JOB_TRACKER_NAME")
    if not name:
        return FakeTracker()
    return LocationTracker(client("location"), tracker_name=name)


def notification_store():
    from annasetu.adapters.notification_store import NotificationStore

    return NotificationStore(client("dynamodb"), core_table=env("CORE_TABLE"))


def user_push():
    """`(user_id, message)` → that user's WebSocket connections; no-op without WS_ENDPOINT."""
    from annasetu.adapters.ws_push import push_to_user

    if not os.environ.get("WS_ENDPOINT"):
        return lambda _user_id, _msg: None
    store, sender = connection_store(), ws_sender()
    return lambda user_id, msg: push_to_user(store, sender, user_id, msg)


def notification_templates():
    from annasetu.config.loader import load_config
    from annasetu.domain.notification_templates import Templates

    name = os.environ.get("NOTIFICATION_TEMPLATES", "notification_templates_v1")
    return Templates.from_config(load_config(name))


def email_sender():
    from annasetu.adapters.email import SnsEmailSender

    return SnsEmailSender(client("sns"), topic_arn=env("EMAIL_TOPIC_ARN"))


def notification_channels() -> dict:
    """Email / Web Push for action-needed alerts; a channel without its env is off."""
    channels: dict = {}
    if os.environ.get("EMAIL_OUTBOX_URL"):
        from annasetu.adapters.email import SqsEmailOutbox
        from annasetu.services.notification_channels import EmailChannel

        outbox = SqsEmailOutbox(client("sqs"), queue_url=env("EMAIL_OUTBOX_URL"))
        channels["email"] = EmailChannel(outbox, notification_templates(), app_url=env("APP_URL"))
    push = _push_channel()
    if push:
        channels["push"] = push
    return channels


@functools.cache
def _push_channel():
    """Web Push when the VAPID secret is set and holds keys, and `pywebpush` is installed.
    Otherwise push is off (logged) and in-app + email still work."""
    import importlib.util
    import logging

    secret = os.environ.get("VAPID_SECRET_ARN")
    if not secret:
        return None
    if importlib.util.find_spec("pywebpush") is None:
        logging.getLogger(__name__).warning("Web Push off: pywebpush is not installed")
        return None
    from annasetu.adapters.web_push import VapidPushSender, vapid_from_secret
    from annasetu.services.notification_channels import PushChannel

    try:
        vapid = vapid_from_secret(client("secretsmanager"), secret)
    except Exception:
        logging.getLogger(__name__).exception("Web Push off: VAPID secret has no keys yet")
        return None
    sender = VapidPushSender(private_key=vapid["privateKey"], subject=vapid["subject"])
    return PushChannel(sender, notification_store(), notification_templates())


def stats_store():
    from annasetu.adapters.stats_store import StatsStore

    return StatsStore(client("dynamodb"), table=env("STATS_TABLE"))


def impact_rules():
    """The current Impact Rules (IMPACT_RULES env, default impact_rules_v1)."""
    from annasetu.config.loader import load_config
    from annasetu.domain.impact import ImpactRules

    name = os.environ.get("IMPACT_RULES") or "impact_rules_v1"
    return ImpactRules.from_config(
        load_config(name), intake_rules(), match_rules().estimated_need_factor
    )
