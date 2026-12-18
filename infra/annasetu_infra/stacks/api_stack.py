"""ApiStack: REST API (and, from ticket 05, the WebSocket API) with handler Lambdas."""

from aws_cdk import CfnOutput, Stack
from aws_cdk import aws_apigateway as apigw
from constructs import Construct

from annasetu_infra.lambda_code import PythonHandler, backend_code, dependency_layer
from annasetu_infra.settings import Settings
from annasetu_infra.stacks.data_stack import DataStack
from annasetu_infra.stacks.events_stack import EventsStack

API_STAGE = "v1"  # docs/api.md §1: path version


class ApiStack(Stack):
    def __init__(
        self,
        scope: Construct,
        construct_id: str,
        *,
        settings: Settings,
        data: DataStack,
        domain_events: EventsStack,
        **kwargs,
    ):
        super().__init__(scope, construct_id, **kwargs)
        self.settings = settings
        self.data = data
        self.domain_events = domain_events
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
        )

        # GET /health: no auth, no data access; proves the stack is wired.
        health = self.handler("Health", "annasetu.handlers.rest.health.handler")
        self.rest.root.add_resource("health").add_method("GET", apigw.LambdaIntegration(health))

        CfnOutput(self, "RestUrl", value=self.rest.url)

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
