"""DataStack: DynamoDB tables and the S3 media bucket (docs/data-model.md §3, §5)."""

from aws_cdk import Duration, Stack
from aws_cdk import aws_dynamodb as dynamodb
from aws_cdk import aws_s3 as s3
from constructs import Construct

from annasetu_infra.settings import Settings

_S = dynamodb.AttributeType.STRING

# core table GSIs (data-model §3.1). Attribute names: gsiNpk / gsiNsk.
CORE_GSIS = [f"GSI{n}" for n in range(1, 8)]

# Media prefixes deleted after 30 days (D33): voice, Polly audio, Transcribe output.
EXPIRING_PREFIXES = ("audio/", "tts/", "transcribe/")


class DataStack(Stack):
    def __init__(self, scope: Construct, construct_id: str, *, settings: Settings, **kwargs):
        super().__init__(scope, construct_id, **kwargs)
        removal = settings.removal_policy
        pitr = dynamodb.PointInTimeRecoverySpecification(
            point_in_time_recovery_enabled=settings.keep_data
        )

        def table(cid: str, **extra) -> dynamodb.TableV2:
            return dynamodb.TableV2(
                self,
                cid,
                partition_key=dynamodb.Attribute(name="pk", type=_S),
                sort_key=dynamodb.Attribute(name="sk", type=_S),
                billing=dynamodb.Billing.on_demand(),
                # Encrypted at rest with a DynamoDB-owned key: no KMS request costs.
                encryption=dynamodb.TableEncryptionV2.dynamo_owned_key(),
                point_in_time_recovery_specification=pitr,
                removal_policy=removal,
                **extra,
            )

        # Single table; Streams feed the Impact aggregator (D46).
        self.core = table(
            "Core",
            dynamo_stream=dynamodb.StreamViewType.NEW_AND_OLD_IMAGES,
            time_to_live_attribute="ttl",
            global_secondary_indexes=[
                dynamodb.GlobalSecondaryIndexPropsV2(
                    index_name=name,
                    partition_key=dynamodb.Attribute(name=f"{name.lower()}pk", type=_S),
                    sort_key=dynamodb.Attribute(name=f"{name.lower()}sk", type=_S),
                )
                for name in CORE_GSIS
            ],
        )

        # Append-only Audit Log (D80): handlers get PutItem only (see grants.py).
        self.audit = table(
            "Audit",
            deletion_protection=settings.keep_data,
            global_secondary_indexes=[
                dynamodb.GlobalSecondaryIndexPropsV2(
                    index_name="byActor",
                    partition_key=dynamodb.Attribute(name="byActorPk", type=_S),
                    sort_key=dynamodb.Attribute(name="byActorSk", type=_S),
                )
            ],
        )

        self.stats = table("Stats")

        # WebSocket connections + subscriptions, short-lived (ADR 0002).
        self.connections = table(
            "Connections",
            time_to_live_attribute="ttl",
            global_secondary_indexes=[
                dynamodb.GlobalSecondaryIndexPropsV2(
                    index_name="byConnection",
                    partition_key=dynamodb.Attribute(name="connectionId", type=_S),
                    sort_key=dynamodb.Attribute(name="pk", type=_S),
                    projection_type=dynamodb.ProjectionType.KEYS_ONLY,
                ),
                dynamodb.GlobalSecondaryIndexPropsV2(
                    index_name="byUser",
                    partition_key=dynamodb.Attribute(name="userId", type=_S),
                    sort_key=dynamodb.Attribute(name="connectionId", type=_S),
                    projection_type=dynamodb.ProjectionType.KEYS_ONLY,
                ),
            ],
        )

        self.media = s3.Bucket(
            self,
            "Media",
            block_public_access=s3.BlockPublicAccess.BLOCK_ALL,
            encryption=s3.BucketEncryption.S3_MANAGED,
            enforce_ssl=True,
            object_ownership=s3.ObjectOwnership.BUCKET_OWNER_ENFORCED,
            removal_policy=removal,
            # The PWA PUTs photos/audio straight to presigned URLs (api.md /uploads).
            # Same any-origin stance as the REST API; tighten to the Amplify domain later.
            cors=[
                s3.CorsRule(
                    allowed_methods=[s3.HttpMethods.PUT],
                    allowed_origins=["*"],
                    allowed_headers=["Content-Type"],
                    max_age=3000,
                )
            ],
            lifecycle_rules=[
                s3.LifecycleRule(
                    id=f"expire-{prefix.rstrip('/')}-30d",
                    prefix=prefix,
                    expiration=Duration.days(30),
                )
                for prefix in EXPIRING_PREFIXES
            ]
            + [
                s3.LifecycleRule(
                    id="abort-incomplete-uploads",
                    abort_incomplete_multipart_upload_after=Duration.days(1),
                )
            ],
        )
