"""ApiStack: REST and WebSocket APIs with their handler Lambdas (api.md)."""

import json
from pathlib import Path

from aws_cdk import CfnOutput, Duration, SecretValue, Stack
from aws_cdk import aws_apigateway as apigw
from aws_cdk import aws_apigatewayv2 as apigwv2
from aws_cdk import aws_cloudwatch as cloudwatch
from aws_cdk import aws_events as events
from aws_cdk import aws_events_targets as targets
from aws_cdk import aws_iam as iam
from aws_cdk import aws_lambda as lambda_
from aws_cdk import aws_location as location
from aws_cdk import aws_scheduler as scheduler
from aws_cdk import aws_secretsmanager as secretsmanager
from aws_cdk import aws_sns as sns
from aws_cdk import aws_sqs as sqs
from aws_cdk.aws_apigatewayv2_authorizers import WebSocketLambdaAuthorizer
from aws_cdk.aws_apigatewayv2_integrations import WebSocketLambdaIntegration
from aws_cdk.aws_lambda_event_sources import SqsEventSource
from constructs import Construct

from annasetu_infra.grants import (
    grant_event_consumer,
    grant_media,
    grant_spend_meter,
    grant_state_changes,
)
from annasetu_infra.lambda_code import PythonHandler, backend_code, dependency_layer
from annasetu_infra.settings import Settings
from annasetu_infra.stacks.auth_stack import AuthStack
from annasetu_infra.stacks.data_stack import DataStack
from annasetu_infra.stacks.events_stack import EventsStack

INTAKE_AI_CONFIG = (
    Path(__file__).resolve().parents[3] / "backend/src/annasetu/config/intake_ai.json"
)


def intake_provider() -> str:
    """`gemini` (demo) or `bedrock`, from the backend's intake_ai config (D111)."""
    return json.loads(INTAKE_AI_CONFIG.read_text(encoding="utf-8"))["provider"]


API_STAGE = "v1"  # docs/api.md §1: path version


# Events the Notifier listens to: rows and close rules in `domain/notifications.py`.
NOTIFIER_EVENTS = [
    "ShareOffered",
    "OfferReminder",
    "ShareAccepted",
    "ShareRejected",
    "ShareTimedOut",
    "ShareCancelled",
    "ShareWithdrawn",
    "MatchingExhausted",
    "RemainderDiscarded",
    "ListingWithdrawn",
    "ListingClosed",
    "ListingReassessed",
    "ShareNeedsVolunteers",
    "JobAssigned",
    "JobReleased",
    "DecisionMade",
    "ClockAlert",
    "JobArrivalCaution",
    "JobPickedUp",
    "JobRejectedAtPickup",
    "SplitProofUploaded",
    "SplitProofSkipped",
    "JobHandedOver",
    "HandoverNotConfirmed",
    "JobDelivered",
    "JobDiscarded",
    "SiteOutcomeReminder",
    "HeadcountMissing",
    "SiteOutcomeRecorded",
]


# Events the impact aggregator counts (backend services/impact.py AGGREGATED_EVENTS).
IMPACT_EVENTS = [
    "ListingConfirmed",
    "JobDelivered",
    "SiteOutcomeRecorded",
    "JobDiscarded",
    "RemainderDiscarded",
    "DecisionMade",
]


class ApiStack(Stack):
    def __init__(
        self,
        scope: Construct,
        construct_id: str,
        *,
        settings: Settings,
        data: DataStack,
        domain_events: EventsStack,
        auth: AuthStack,
        **kwargs,
    ):
        super().__init__(scope, construct_id, **kwargs)
        self.settings = settings
        self.data = data
        self.domain_events = domain_events
        self.auth = auth
        self.code = backend_code()
        self.layer = dependency_layer(self, "BackendDeps")

        self.rest = apigw.RestApi(
            self,
            "Rest",
            rest_api_name=f"annasetu-{settings.stage}",
            description="AnnaSetu REST API (docs/api.md)",
            deploy_options=apigw.StageOptions(
                stage_name=API_STAGE,
                throttling_rate_limit=50,
                throttling_burst_limit=100,
                tracing_enabled=True,
            ),
            endpoint_types=[apigw.EndpointType.REGIONAL],
            # Bearer tokens, no cookies: any origin is safe; tighten to Amplify domain later.
            default_cors_preflight_options=apigw.CorsOptions(
                allow_origins=apigw.Cors.ALL_ORIGINS,
                allow_methods=apigw.Cors.ALL_METHODS,
                allow_headers=["Authorization", "Content-Type", "Idempotency-Key", "X-Active-Role"],
            ),
        )
        self.authorizer = apigw.CognitoUserPoolsAuthorizer(
            self, "RestAuthorizer", cognito_user_pools=[auth.user_pool]
        )

        # GET /health: no auth, no data access; proves the stack is wired.
        health = self.handler("Health", "annasetu.handlers.rest.health.handler")
        self.rest.root.add_resource("health").add_method(
            "GET",
            apigw.LambdaIntegration(
                health, allow_test_invoke=False, scope_permission_to_method=False
            ),
        )

        # GET/PATCH /me: profile + RoleMemberships; creates the User on first sign-in.
        me = self.handler("Me", "annasetu.handlers.rest.me.handler")
        grant_state_changes(me, data, domain_events)
        self.route("me", ["GET", "PATCH"], me)
        self.route("me/notification-prefs", ["PUT"], me)

        CfnOutput(self, "RestUrl", value=self.rest.url)

        self._websocket()
        self._clock_alerts()
        self._listings()
        self._intake()
        self._donors()
        self._matching()
        self._jobs()
        self._sites()
        self._notifications()
        self._impact()

    def public_route(self, path: str, fn: lambda_.Function) -> apigw.Resource:
        """A GET route without sign-in (public impact dashboard, D50)."""
        resource = self.rest.root
        for part in path.split("/"):
            resource = resource.get_resource(part) or resource.add_resource(part)
        resource.add_method(
            "GET",
            apigw.LambdaIntegration(fn, allow_test_invoke=False, scope_permission_to_method=False),
        )
        return resource

    def _impact(self) -> None:
        """Impact dashboard (impact-dashboard spec, D46, D50, D93)."""
        # Aggregator: domain events -> Stats, exactly once per eventId (marker in stats).
        agg = self.handler("ImpactAggregator", "annasetu.handlers.events.impact_aggregator.handler")
        self.data.core.grant_read_data(agg)  # Listing, Job, Site lookups
        agg.add_environment("CORE_TABLE", self.data.core.table_name)
        self.data.stats.grant(agg, "dynamodb:PutItem", "dynamodb:UpdateItem")
        agg.add_environment("STATS_TABLE", self.data.stats.table_name)
        self.grant_routes(agg)  # trimmed road route for the journey replay
        self.domain_events.subscribe("ImpactAggregatorRule", agg, IMPACT_EVENTS)
        # Public reads: no sign-in, cached ~60 s (Cache-Control + per container).
        public = self.handler("PublicImpact", "annasetu.handlers.rest.public_impact.handler")
        self.public_impact_fn = public
        self.data.core.grant_read_data(public)
        public.add_environment("CORE_TABLE", self.data.core.table_name)
        self.data.stats.grant_read_data(public)
        public.add_environment("STATS_TABLE", self.data.stats.table_name)
        self.public_route("public/impact", public)
        self.public_route("public/impact/views/{view}", public)
        grant_media(public, self.data, read=True)  # presigned GET of the journey's food photo only
        # Signed-in: hide a journey, own impact, safety metrics (Platform Admin, D51).
        fn = self.handler("Impact", "annasetu.handlers.rest.impact.handler")
        self.impact_fn = fn
        grant_state_changes(fn, self.data, self.domain_events)
        self.data.stats.grant_read_data(fn)
        fn.add_environment("STATS_TABLE", self.data.stats.table_name)
        self.route("admin/journeys/{listingId}/hide", ["POST"], fn)
        self.route("impact/me", ["GET"], fn)
        self.route("admin/safety-metrics", ["GET"], fn)  # Platform Admin only (D51)

    def _notifications(self) -> None:
        """Notifier on the bus + in-app inbox (notifications spec, D34, D84, D90)."""
        notifier = self.handler("Notifier", "annasetu.handlers.events.notifier.handler")
        self.notifier_fn = notifier
        self.data.core.grant_read_write_data(notifier)  # notifications, role holders, Listing
        notifier.add_environment("CORE_TABLE", self.data.core.table_name)
        grant_event_consumer(notifier, self.data)
        self.grant_push(notifier)
        self.domain_events.subscribe("NotifierRule", notifier, NOTIFIER_EVENTS)
        # Live screens: ids-only `listing.changed` / `job.changed` to subscribers (D64).
        live = self.handler("LiveUpdates", "annasetu.handlers.events.live_updates.handler")
        self.grant_push(live)
        self.domain_events.subscribe("LiveUpdatesRule", live, NOTIFIER_EVENTS)
        # Deep links in email / push; the Amplify URL once hosting exists.
        notifier.add_environment(
            "APP_URL", self.node.try_get_context("appUrl") or "http://localhost:5173"
        )
        self._email(notifier)

        inbox = self.handler("Notifications", "annasetu.handlers.rest.notifications.handler")
        self.data.core.grant_read_write_data(inbox)
        inbox.add_environment("CORE_TABLE", self.data.core.table_name)
        self.route("notifications", ["GET"], inbox)
        self.route("notifications/{id}/read", ["POST"], inbox)
        self.route("notifications/read-all", ["POST"], inbox)
        self.route("me/push-subscriptions", ["POST"], inbox)
        self.route("me/push-subscriptions/{id}", ["DELETE"], inbox)

        # VAPID keys for Web Push (D90): set the value to
        # {"publicKey", "privateKey", "subject"} after deploy; push stays off until then.
        vapid = secretsmanager.Secret(
            self, "VapidKeys", description="Web Push VAPID key pair (JSON); set after deploy"
        )
        vapid.grant_read(notifier)
        notifier.add_environment("VAPID_SECRET_ARN", vapid.secret_arn)

    def _email(self, notifier: lambda_.Function) -> None:
        """Email for action-needed alerts (D81): Notifier → SQS outbox → sender → SNS.
        3 failed receives → dead-letter queue + alarm; in-app is never blocked."""
        dead = sqs.Queue(
            self,
            "EmailDeadLetters",
            retention_period=Duration.days(14),
            encryption=sqs.QueueEncryption.SQS_MANAGED,
            enforce_ssl=True,
        )
        outbox = sqs.Queue(
            self,
            "EmailOutbox",
            visibility_timeout=Duration.seconds(60),
            encryption=sqs.QueueEncryption.SQS_MANAGED,
            enforce_ssl=True,
            dead_letter_queue=sqs.DeadLetterQueue(queue=dead, max_receive_count=3),
        )
        self.email_dead_letter_alarm = cloudwatch.Alarm(
            self,
            "EmailDeadLettersAlarm",
            alarm_description="An action-needed email failed 3 times (notifications criterion 13).",
            metric=dead.metric_approximate_number_of_messages_visible(period=Duration.minutes(1)),
            threshold=1,
            evaluation_periods=1,
            comparison_operator=cloudwatch.ComparisonOperator.GREATER_THAN_OR_EQUAL_TO_THRESHOLD,
            treat_missing_data=cloudwatch.TreatMissingData.NOT_BREACHING,
        )
        # One topic; each user's email subscription filters on `userId` (demo, SES later).
        topic = sns.Topic(self, "NotificationEmail", display_name="AnnaSetu")
        outbox.grant_send_messages(notifier)
        notifier.add_environment("EMAIL_OUTBOX_URL", outbox.queue_url)

        sender = self.handler(
            "EmailSender",
            "annasetu.handlers.queue.email_sender.handler",
            EMAIL_TOPIC_ARN=topic.topic_arn,
        )
        topic.grant_publish(sender)
        sender.add_event_source(
            SqsEventSource(outbox, batch_size=10, report_batch_item_failures=True)
        )

    def _listings(self) -> None:
        """Draft create/edit/read, confirm, FSSAI Label (speak-to-list 02, food-safety)."""
        listings = self.handler("Listings", "annasetu.handlers.rest.listings.handler")
        self.listings_fn = listings
        grant_state_changes(listings, self.data, self.domain_events)
        grant_media(listings, self.data, read=True)
        self.grant_clock_scheduling(listings)
        self.route("listings", ["POST"], listings)
        self.route("listings/{id}", ["GET", "PATCH"], listings)
        self.route("listings/{id}/confirm", ["POST"], listings)
        self.route("listings/{id}/label", ["GET"], listings)

        uploads = self.handler("Uploads", "annasetu.handlers.rest.uploads.handler")
        self.data.core.grant_read_data(uploads)
        uploads.add_environment("CORE_TABLE", self.data.core.table_name)
        grant_media(uploads, self.data, put=True)
        self.route("uploads", ["POST"], uploads)

    def _intake(self) -> None:
        """Speak-to-List Turns (speak-to-list 03-05): routes on the Listings Lambda, a worker
        for extraction, Follow-ups and Transcribe results. Real AI only with INTAKE_AI=aws."""
        listings = self.listings_fn
        self.route("listings/{id}/voice-turns", ["POST"], listings)
        self.route("listings/{id}/voice-turns/skip", ["POST"], listings)
        listings.add_environment("INTAKE_AI", "aws")
        grant_spend_meter(listings, self.data)  # per-user Turn + Transcribe caps (D110)
        grant_media(listings, self.data, put=True)  # Transcribe reads audio, writes transcript
        bedrock = intake_provider() == "bedrock"  # D111: demo uses Gemini, no Transcribe
        if bedrock:
            listings.add_to_role_policy(
                iam.PolicyStatement(actions=["transcribe:StartTranscriptionJob"], resources=["*"])
            )
        # Gemini API key: placeholder; set the real key after deploy (infra README).
        self.gemini_secret = secretsmanager.Secret(
            self,
            "GeminiApiKey",
            description="Google Gemini API key for Speak-to-List (D111). Set after deploy.",
            secret_string_value=SecretValue.unsafe_plain_text("set-me-after-deploy"),
        )
        for fn in (listings,):
            self.gemini_secret.grant_read(fn)
            fn.add_environment("GEMINI_SECRET_ARN", self.gemini_secret.secret_arn)

        worker = self.handler(
            "IntakeWorker", "annasetu.handlers.events.intake_worker.handler", INTAKE_AI="aws"
        )
        grant_state_changes(worker, self.data, self.domain_events)
        grant_spend_meter(worker, self.data)  # Bedrock + Polly caps (D110)
        grant_media(worker, self.data, put=True, read=True)
        self.grant_push(worker)
        self.gemini_secret.grant_read(worker)
        worker.add_environment("GEMINI_SECRET_ARN", self.gemini_secret.secret_arn)
        if bedrock:
            worker.add_to_role_policy(
                iam.PolicyStatement(
                    actions=["bedrock:InvokeModel", "bedrock:Converse"],
                    resources=[
                        f"arn:aws:bedrock:*:{self.account}:inference-profile/in.anthropic.*",
                        "arn:aws:bedrock:*::foundation-model/anthropic.*",
                    ],
                )
            )
        worker.add_to_role_policy(
            iam.PolicyStatement(actions=["polly:SynthesizeSpeech"], resources=["*"])
        )
        self.domain_events.subscribe("IntakeTurnRule", worker, ["IntakeTurnSubmitted"])
        if not bedrock:
            return
        events.Rule(
            self,
            "TranscribeDoneRule",
            event_pattern=events.EventPattern(
                source=["aws.transcribe"],
                detail_type=["Transcribe Job State Change"],
                detail={"TranscriptionJobStatus": ["COMPLETED", "FAILED"]},
            ),
            targets=[targets.LambdaFunction(worker, retry_attempts=4)],
        )

    def _donors(self) -> None:
        """Donor sign-up, terms, address search (accounts-roles 03)."""
        donors = self.handler("Donors", "annasetu.handlers.rest.donors.handler")
        grant_state_changes(donors, self.data, self.domain_events)
        self.route("me/roles/donor", ["POST"], donors)
        self.route("me/terms", ["POST"], donors)
        self.route("terms/current", ["GET"], donors)

        # Invited-role onboarding + Volunteer settings (accounts-roles 04, 05).
        roles = self.handler("Roles", "annasetu.handlers.rest.roles.handler")
        grant_state_changes(roles, self.data, self.domain_events)
        self.route("me/roles/{role}/{scopeId}/onboard", ["POST"], roles)
        self.route("volunteers/me", ["GET", "PATCH"], roles)
        self.route("volunteers/me/training-complete", ["POST"], roles)

        # Platform Admin lists + status (accounts-roles 06). Scans PROFILE items (D98).
        admin = self.handler("Admin", "annasetu.handlers.rest.admin.handler")
        grant_state_changes(admin, self.data, self.domain_events)
        self.data.core.grant(admin, "dynamodb:Scan")
        for kind in ("donors", "orgs"):
            self.route(f"admin/{kind}", ["GET"], admin)
            self.route(f"admin/{kind}/{{id}}/status", ["POST"], admin)

        # India address search. "Storage": pickup addresses are kept (Location terms).
        index = location.CfnPlaceIndex(
            self,
            "PlaceIndex",
            index_name=f"annasetu-{self.settings.stage}-places",
            data_source="Esri",
            data_source_configuration=location.CfnPlaceIndex.DataSourceConfigurationProperty(
                intended_use="Storage"
            ),
        )
        places = self.handler(
            "Places", "annasetu.handlers.rest.places.handler", PLACE_INDEX=index.index_name
        )
        places.add_to_role_policy(
            iam.PolicyStatement(
                actions=["geo:SearchPlaceIndexForText", "geo:SearchPlaceIndexForPosition"],
                resources=[index.attr_arn],
            )
        )
        grant_spend_meter(places, self.data)  # Places cap (D110)
        self.route("places/search", ["GET"], places)
        self.route("places/reverse", ["GET"], places)

    def _matching(self) -> None:
        """Matching and Offers (matching-offers): planning on `ListingConfirmed`, Offer
        timers on EventBridge Scheduler (ADR 0004), Amazon Location Routes v2."""
        self.offer_group = scheduler.CfnScheduleGroup(
            self, "OfferTimerGroup", name=f"annasetu-offers-{self.settings.stage}"
        )
        self.offer_timer_fn = self.handler(
            "OfferTimer", "annasetu.handlers.scheduler.offer_timer.handler"
        )
        self.offer_scheduler_role = iam.Role(
            self,
            "OfferSchedulerRole",
            assumed_by=iam.ServicePrincipal(
                "scheduler.amazonaws.com",
                conditions={"StringEquals": {"aws:SourceAccount": self.account}},
            ),
            description="EventBridge Scheduler invokes the offer-timer Lambda",
        )
        self.offer_timer_fn.grant_invoke(self.offer_scheduler_role)

        consumer = self.handler("Matching", "annasetu.handlers.events.matching.handler")
        offers = self.handler("Offers", "annasetu.handlers.rest.offers.handler")
        for fn in (consumer, offers, self.offer_timer_fn):
            grant_state_changes(fn, self.data, self.domain_events)
            self.grant_offer_scheduling(fn)
            self.grant_routes(fn)
        grant_event_consumer(consumer, self.data)
        self.domain_events.subscribe("ListingConfirmedRule", consumer, ["ListingConfirmed"])
        self.route("sites/{siteId}/offers", ["GET"], offers)
        for action in ("accept", "reject", "cancel"):
            self.route(f"shares/{{id}}/{action}", ["POST"], offers)
        self.grant_clock_scheduling(offers)  # Closed / Withdrawn cancel clock alerts
        for action in ("remainder", "withdraw"):
            self.route(f"listings/{{id}}/{action}", ["POST"], offers)
        # PATCH /listings/{id} { plates } on a confirmed Listing shrinks Offers (D75).
        self.grant_offer_scheduling(self.listings_fn)

    def _jobs(self) -> None:
        """Jobs (jobs-tracking): open Shares, Claim, drop-out, Job view (D27, D88)."""
        self.job_group = scheduler.CfnScheduleGroup(
            self, "JobTimerGroup", name=f"annasetu-jobs-{self.settings.stage}"
        )
        self.job_timer_fn = self.handler(
            "JobTimer", "annasetu.handlers.scheduler.job_timer.handler"
        )
        self.job_scheduler_role = iam.Role(
            self,
            "JobSchedulerRole",
            assumed_by=iam.ServicePrincipal(
                "scheduler.amazonaws.com",
                conditions={"StringEquals": {"aws:SourceAccount": self.account}},
            ),
            description="EventBridge Scheduler invokes the job-timer Lambda",
        )
        self.job_timer_fn.grant_invoke(self.job_scheduler_role)

        jobs = self.handler("Jobs", "annasetu.handlers.rest.jobs.handler")
        self.jobs_fn = jobs
        # Volunteer alert loop (ADR 0005): starts on accept, restarts on drop-out.
        alerts = self.handler("JobAlerts", "annasetu.handlers.events.jobs.handler")
        for fn in (jobs, alerts, self.job_timer_fn):
            grant_state_changes(fn, self.data, self.domain_events)
            self.grant_job_scheduling(fn)
        grant_event_consumer(alerts, self.data)
        self.grant_push(jobs)  # position → `job.changed` to tracking screens
        self.domain_events.subscribe("JobAlertsRule", alerts, ["ShareAccepted", "JobReleased"])
        self.route("orgs/{orgId}/open-shares", ["GET"], jobs)
        self.route("shares/{id}/claim", ["POST"], jobs)
        self.route("jobs/{id}", ["GET"], jobs)
        self.route("jobs/{id}/release", ["POST"], jobs)
        self.route("volunteers/me/jobs", ["GET"], jobs)

        # Live Tracking (D89): Amazon Location Tracker, device `JOB#<jobId>`.
        self.job_tracker = location.CfnTracker(
            self,
            "JobTracker",
            tracker_name=f"annasetu-jobs-{self.settings.stage}",
            position_filtering="AccuracyBased",
            description="Volunteer positions per Job while a trip is active (D27, D89)",
        )
        jobs.add_to_role_policy(
            iam.PolicyStatement(
                actions=["geo:BatchUpdateDevicePosition"],
                resources=[self.job_tracker.attr_arn],
            )
        )
        jobs.add_environment("JOB_TRACKER_NAME", self.job_tracker.tracker_name)
        self.grant_routes(jobs)  # Expected Arrival recompute (D87)
        self.route("jobs/{id}/start-trip", ["POST"], jobs)
        self.route("jobs/{id}/positions", ["POST"], jobs)
        self.route("jobs/{id}/position", ["GET"], jobs)
        self.route("listings/{id}/jobs", ["GET"], jobs)
        self.route("sites/{siteId}/jobs", ["GET"], jobs)
        self.route("orgs/{orgId}/active-jobs", ["GET"], jobs)  # Org Admin map (D27)
        # Pickup: Reassessment reschedules Spoilage Clock alerts; matching ports (Closed →
        # cancel clock alerts) need the Offer timer env too.
        self.route("jobs/{id}/pickup", ["POST"], jobs)
        self.route("jobs/{id}/split-proof", ["POST"], jobs)
        for step in ("handover", "confirm-delivery", "discard", "site-outcome"):
            self.route(f"jobs/{{id}}/{step}", ["POST"], jobs)
        grant_media(jobs, self.data, read=True)  # Split Proof size check + presigned GET
        self.grant_clock_scheduling(jobs)
        self.grant_offer_scheduling(jobs)

    def _sites(self) -> None:
        """Site operations (site-ops): Site home, Headcount, Pause Offers, settings (D92)."""
        sites = self.handler("Sites", "annasetu.handlers.rest.sites.handler")
        self.sites_fn = sites
        grant_state_changes(sites, self.data, self.domain_events)
        self.route("sites/{siteId}", ["GET", "PATCH"], sites)
        self.route("sites/{siteId}/headcount/{date}/{mealServiceId}", ["PUT"], sites)
        self.route("sites/{siteId}/pause", ["POST"], sites)
        self.route("orgs/{orgId}/overview", ["GET"], sites)  # Org Admin overview (D92)
        # Delivery counter: confirmed Plates lower the Meal Service's Need (site-ops 03).
        counter = self.handler(
            "DeliveryCounter", "annasetu.handlers.events.delivery_counter.handler"
        )
        grant_state_changes(counter, self.data, self.domain_events)
        grant_event_consumer(counter, self.data)
        self.domain_events.subscribe("DeliveryCounterRule", counter, ["JobDelivered"])

        # Headcount reminders (site-ops 04): a daily schedule plans one-time timers 2 h
        # before each Meal Service; each re-checks Headcount (ADR 0004 pattern, D90).
        group = scheduler.CfnScheduleGroup(
            self, "SiteTimerGroup", name=f"annasetu-sites-{self.settings.stage}"
        )
        timer = self.handler("SiteTimer", "annasetu.handlers.scheduler.site_timer.handler")
        role = iam.Role(
            self,
            "SiteSchedulerRole",
            assumed_by=iam.ServicePrincipal(
                "scheduler.amazonaws.com",
                conditions={"StringEquals": {"aws:SourceAccount": self.account}},
            ),
            description="EventBridge Scheduler invokes the site-timer Lambda",
        )
        timer.grant_invoke(role)
        grant_state_changes(timer, self.data, self.domain_events)
        timer.add_to_role_policy(
            iam.PolicyStatement(
                actions=["scheduler:CreateSchedule", "scheduler:DeleteSchedule"],
                resources=[
                    self.format_arn(
                        service="scheduler",
                        resource="schedule",
                        resource_name=f"{group.name}/hc-*",
                    )
                ],
            )
        )
        role.grant_pass_role(timer)
        timer.add_environment("SITE_SCHEDULE_GROUP", str(group.name))
        timer.add_environment("SITE_SCHEDULER_ROLE_ARN", role.role_arn)
        scheduler.CfnSchedule(
            self,
            "HeadcountReminderPlan",
            group_name=group.name,
            schedule_expression="cron(5 0 * * ? *)",
            schedule_expression_timezone="Asia/Kolkata",
            flexible_time_window=scheduler.CfnSchedule.FlexibleTimeWindowProperty(mode="OFF"),
            target=scheduler.CfnSchedule.TargetProperty(
                arn=timer.function_arn,
                role_arn=role.role_arn,
                input='{"kind": "PLAN_HEADCOUNT_REMINDERS"}',
            ),
        ).add_dependency(group)

    def grant_job_scheduling(self, fn: lambda_.Function) -> None:
        """Let a Lambda create/delete Job timers (`wiring.job_scheduler()`)."""
        fn.add_to_role_policy(
            iam.PolicyStatement(
                actions=["scheduler:CreateSchedule", "scheduler:DeleteSchedule"],
                resources=[
                    self.format_arn(
                        service="scheduler",
                        resource="schedule",
                        resource_name=f"{self.job_group.name}/*",
                    )
                ],
            )
        )
        self.job_scheduler_role.grant_pass_role(fn)
        fn.add_environment("JOB_SCHEDULE_GROUP", self.job_group.name)
        if fn is not self.job_timer_fn:  # the timer reads its own ARN at run time (no cycle)
            fn.add_environment("JOB_TIMER_TARGET_ARN", self.job_timer_fn.function_arn)
        fn.add_environment("JOB_SCHEDULER_ROLE_ARN", self.job_scheduler_role.role_arn)

    def grant_offer_scheduling(self, fn: lambda_.Function) -> None:
        """Let a Lambda create/delete Offer timers (`wiring.offer_scheduler()`)."""
        fn.add_to_role_policy(
            iam.PolicyStatement(
                actions=["scheduler:CreateSchedule", "scheduler:DeleteSchedule"],
                resources=[
                    self.format_arn(
                        service="scheduler",
                        resource="schedule",
                        resource_name=f"{self.offer_group.name}/offer-*",
                    )
                ],
            )
        )
        self.offer_scheduler_role.grant_pass_role(fn)
        fn.add_environment("OFFER_SCHEDULE_GROUP", self.offer_group.name)
        if fn is not self.offer_timer_fn:  # the timer reads its own ARN at run time (no cycle)
            fn.add_environment("OFFER_TIMER_TARGET_ARN", self.offer_timer_fn.function_arn)
        fn.add_environment("OFFER_SCHEDULER_ROLE_ARN", self.offer_scheduler_role.role_arn)

    def grant_routes(self, fn: lambda_.Function) -> None:
        """Route matrix and road routes from Amazon Location Routes v2 (no resource, D64)."""
        fn.add_to_role_policy(
            iam.PolicyStatement(
                actions=["geo-routes:CalculateRouteMatrix", "geo-routes:CalculateRoutes"],
                resources=[f"arn:aws:geo-routes:{self.region}::provider/default"],
            )
        )
        fn.add_environment("ROUTES_ENABLED", "1")
        grant_spend_meter(fn, self.data)  # Routes caps (D110)

    def _websocket(self) -> None:
        """`wss://…/v1?token=&role=`: pushes only; commands stay REST (D83)."""
        data = self.data
        conns_env = {"CONNECTIONS_TABLE": data.connections.table_name}

        authorizer_fn = self.handler(
            "WsAuthorizer",
            "annasetu.handlers.websocket.authorizer.handler",
            CORE_TABLE=data.core.table_name,
            USER_POOL_ID=self.auth.user_pool.user_pool_id,
            USER_POOL_CLIENT_ID=self.auth.client.user_pool_client_id,
        )
        data.core.grant(authorizer_fn, "dynamodb:GetItem")  # RoleMembership lookup

        connect_fn = self.handler(
            "WsConnect", "annasetu.handlers.websocket.connect.handler", **conns_env
        )
        data.connections.grant(connect_fn, "dynamodb:PutItem")

        disconnect_fn = self.handler(
            "WsDisconnect", "annasetu.handlers.websocket.disconnect.handler", **conns_env
        )
        data.connections.grant(disconnect_fn, "dynamodb:Query", "dynamodb:BatchWriteItem")

        messages_fn = self.handler(
            "WsMessages",
            "annasetu.handlers.websocket.messages.handler",
            CORE_TABLE=data.core.table_name,
            **conns_env,
        )
        data.core.grant(messages_fn, "dynamodb:Query")  # Listing view + GSI7 job lookup
        data.connections.grant(messages_fn, "dynamodb:PutItem", "dynamodb:DeleteItem")

        self.websocket = apigwv2.WebSocketApi(
            self,
            "WebSocket",
            api_name=f"annasetu-ws-{self.settings.stage}",
            route_selection_expression="$request.body.action",
            connect_route_options=apigwv2.WebSocketRouteOptions(
                integration=WebSocketLambdaIntegration("Connect", connect_fn),
                authorizer=WebSocketLambdaAuthorizer(
                    "Authorizer",
                    authorizer_fn,
                    identity_source=[
                        "route.request.querystring.token",
                        "route.request.querystring.role",
                    ],
                ),
            ),
            disconnect_route_options=apigwv2.WebSocketRouteOptions(
                integration=WebSocketLambdaIntegration("Disconnect", disconnect_fn)
            ),
        )
        for action in ("subscribe", "unsubscribe", "ping"):
            self.websocket.add_route(
                action,
                integration=WebSocketLambdaIntegration(f"Msg-{action}", messages_fn),
                return_response=True,
            )
        self.websocket_stage = apigwv2.WebSocketStage(
            self,
            "WebSocketStage",
            web_socket_api=self.websocket,
            stage_name=API_STAGE,
            auto_deploy=True,
            throttle=apigwv2.ThrottleSettings(rate_limit=50, burst_limit=100),
        )
        CfnOutput(self, "WebSocketUrl", value=self.websocket_stage.url)

    def _clock_alerts(self) -> None:
        """Spoilage Clock alerts: one-time schedules in a group invoke one Lambda (D85)."""
        self.clock_group = scheduler.CfnScheduleGroup(
            self, "ClockAlertGroup", name=f"annasetu-clock-{self.settings.stage}"
        )
        self.clock_alert_fn = self.handler(
            "ClockAlert", "annasetu.handlers.scheduler.clock_alert.handler"
        )
        grant_state_changes(self.clock_alert_fn, self.data, self.domain_events)
        self.clock_scheduler_role = iam.Role(
            self,
            "ClockSchedulerRole",
            assumed_by=iam.ServicePrincipal(
                "scheduler.amazonaws.com",
                conditions={"StringEquals": {"aws:SourceAccount": self.account}},
            ),
            description="EventBridge Scheduler invokes the clock-alert Lambda",
        )
        self.clock_alert_fn.grant_invoke(self.clock_scheduler_role)

    def grant_clock_scheduling(self, fn: lambda_.Function) -> None:
        """Let a Lambda create/delete clock schedules (`wiring.clock_scheduler()`):
        Listing confirm, pickup Reassessment, withdraw/close."""
        fn.add_to_role_policy(
            iam.PolicyStatement(
                actions=["scheduler:CreateSchedule", "scheduler:DeleteSchedule"],
                resources=[
                    self.format_arn(
                        service="scheduler",
                        resource="schedule",
                        resource_name=f"{self.clock_group.name}/clock-*",
                    )
                ],
            )
        )
        self.clock_scheduler_role.grant_pass_role(fn)
        fn.add_environment("CLOCK_SCHEDULE_GROUP", self.clock_group.name)
        fn.add_environment("CLOCK_ALERT_TARGET_ARN", self.clock_alert_fn.function_arn)
        fn.add_environment("CLOCK_SCHEDULER_ROLE_ARN", self.clock_scheduler_role.role_arn)

    def grant_push(self, fn: lambda_.Function) -> None:
        """Let a Lambda push to subscribers (`annasetu.adapters.ws_push`)."""
        self.websocket_stage.grant_management_api_access(fn)
        self.data.connections.grant(fn, "dynamodb:Query", "dynamodb:BatchWriteItem")
        fn.add_environment("CONNECTIONS_TABLE", self.data.connections.table_name)
        fn.add_environment("WS_ENDPOINT", self.websocket_stage.callback_url)

    def route(self, path: str, methods: list[str], fn: lambda_.Function) -> apigw.Resource:
        """Signed-in routes: the Cognito authorizer checks the ID token first.
        `path` like `listings/{listingId}/confirm`; parents are created as needed."""
        resource = self.rest.root
        for part in path.split("/"):
            resource = resource.get_resource(part) or resource.add_resource(part)
        # One invoke permission per Lambda for the whole API, none for console test-invoke:
        # keeps the stack under CloudFormation's 500-resource cap (D108).
        integration = apigw.LambdaIntegration(
            fn, allow_test_invoke=False, scope_permission_to_method=False
        )
        for method in methods:
            resource.add_method(
                method,
                integration,
                authorizer=self.authorizer,
                authorization_type=apigw.AuthorizationType.COGNITO,
            )
        return resource

    def handler(self, construct_id: str, handler: str, **env: str) -> PythonHandler:
        """A new Lambda with its own role and no permissions beyond logs/X-Ray."""
        return PythonHandler(
            self,
            construct_id,
            handler=handler,
            code=self.code,
            layer=self.layer,
            environment={"STAGE": self.settings.stage, **env},
        )
