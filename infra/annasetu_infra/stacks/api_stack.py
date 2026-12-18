"""ApiStack: REST and WebSocket APIs with their handler Lambdas (api.md)."""

from aws_cdk import CfnOutput, Stack
from aws_cdk import aws_apigateway as apigw
from aws_cdk import aws_apigatewayv2 as apigwv2
from aws_cdk import aws_lambda as lambda_
from aws_cdk.aws_apigatewayv2_authorizers import WebSocketLambdaAuthorizer
from aws_cdk.aws_apigatewayv2_integrations import WebSocketLambdaIntegration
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

        self._websocket()

    def _websocket(self) -> None:
        """`wss://…/v1?token=&role=`: pushes only; commands stay REST (D83)."""
        data = self.data
        conns_env = {"CONNECTIONS_TABLE": data.connections.table_name}

        # Until AuthStack exists the pool comes from context; empty = deny all.
        authorizer_fn = self.handler(
            "WsAuthorizer",
            "annasetu.handlers.websocket.authorizer.handler",
            CORE_TABLE=data.core.table_name,
            USER_POOL_ID=self.node.try_get_context("userPoolId") or "",
            USER_POOL_CLIENT_ID=self.node.try_get_context("userPoolClientId") or "",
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

    def grant_push(self, fn: lambda_.Function) -> None:
        """Let a Lambda push to subscribers (`annasetu.adapters.ws_push`)."""
        self.websocket_stage.grant_management_api_access(fn)
        self.data.connections.grant(fn, "dynamodb:Query", "dynamodb:BatchWriteItem")
        fn.add_environment("CONNECTIONS_TABLE", self.data.connections.table_name)
        fn.add_environment("WS_ENDPOINT", self.websocket_stage.callback_url)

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
