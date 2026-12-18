"""AuthStack: Cognito user pool for email one-time code sign-in (D91).

Essentials tier passwordless: email is the username, the first sign-in factor
is an emailed code (password stays enabled only because Cognito requires it;
the app never sets one). Sessions last 30 days via the refresh token. One
group per role mirrors RoleMembership; the server checks DynamoDB, not groups.
"""

from aws_cdk import CfnOutput, Duration, Stack
from aws_cdk import aws_cognito as cognito
from constructs import Construct

from annasetu_infra.settings import Settings

ROLES = ("DONOR", "SITE_INCHARGE", "VOLUNTEER", "ORG_ADMIN", "PLATFORM_ADMIN")


class AuthStack(Stack):
    def __init__(self, scope: Construct, construct_id: str, *, settings: Settings, **kwargs):
        super().__init__(scope, construct_id, **kwargs)

        self.user_pool = cognito.UserPool(
            self,
            "Users",
            user_pool_name=f"annasetu-{settings.stage}",
            feature_plan=cognito.FeaturePlan.ESSENTIALS,
            self_sign_up_enabled=True,  # a new email creates the account (D91)
            sign_in_aliases=cognito.SignInAliases(email=True),
            auto_verify=cognito.AutoVerifiedAttrs(email=True),
            sign_in_policy=cognito.SignInPolicy(
                allowed_first_auth_factors=cognito.AllowedFirstAuthFactors(
                    password=True, email_otp=True
                )
            ),
            standard_attributes=cognito.StandardAttributes(
                email=cognito.StandardAttribute(required=True, mutable=False)
            ),
            account_recovery=cognito.AccountRecovery.EMAIL_ONLY,
            mfa=cognito.Mfa.OFF,
            deletion_protection=settings.keep_data,
            removal_policy=settings.removal_policy,
        )

        self.client = self.user_pool.add_client(
            "Pwa",
            user_pool_client_name=f"annasetu-pwa-{settings.stage}",
            generate_secret=False,  # public browser client
            auth_flows=cognito.AuthFlow(user=True),  # USER_AUTH: email code
            refresh_token_validity=Duration.days(30),
            id_token_validity=Duration.hours(1),
            access_token_validity=Duration.hours(1),
            prevent_user_existence_errors=True,
            enable_token_revocation=True,
        )

        for role in ROLES:
            cognito.CfnUserPoolGroup(
                self, f"Group{role}", user_pool_id=self.user_pool.user_pool_id, group_name=role
            )

        CfnOutput(self, "UserPoolId", value=self.user_pool.user_pool_id)
        CfnOutput(self, "UserPoolClientId", value=self.client.user_pool_client_id)
