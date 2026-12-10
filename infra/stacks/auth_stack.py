"""Cognito User Pool for authentication.

Role (admin | employee | data_entry) and outlet_id live as custom attributes rather than Cognito
Groups — the API is the single source of truth for authorization either way (PDF §12.6), and a plain
attribute is simpler to keep in sync than Groups membership. See CLAUDE.md for the three-role model.
"""

from aws_cdk import RemovalPolicy, Stack
from aws_cdk import aws_cognito as cognito
from constructs import Construct

from environments import Environment


class AuthStack(Stack):
    def __init__(
        self, scope: Construct, construct_id: str, *, deploy_env: Environment, **kwargs
    ) -> None:
        super().__init__(scope, construct_id, **kwargs)

        self.user_pool = cognito.UserPool(
            self,
            "UserPool",
            user_pool_name=deploy_env.resource_name("users"),
            self_sign_up_enabled=False,  # accounts are created by an administrator, not self-service
            sign_in_aliases=cognito.SignInAliases(email=True, username=False),
            standard_attributes=cognito.StandardAttributes(
                email=cognito.StandardAttribute(required=True, mutable=True),
                fullname=cognito.StandardAttribute(required=True, mutable=True),
            ),
            custom_attributes={
                "role": cognito.StringAttribute(mutable=True),
                "outlet_id": cognito.StringAttribute(mutable=True),
            },
            password_policy=cognito.PasswordPolicy(
                min_length=10,
                require_lowercase=True,
                require_uppercase=True,
                require_digits=True,
                require_symbols=False,
            ),
            account_recovery=cognito.AccountRecovery.EMAIL_ONLY,
            removal_policy=(
                RemovalPolicy.RETAIN if deploy_env.retain_data else RemovalPolicy.DESTROY
            ),
        )

        self.user_pool_client = self.user_pool.add_client(
            "WebClient",
            user_pool_client_name=deploy_env.resource_name("web"),
            auth_flows=cognito.AuthFlow(
                user_srp=True,  # used by the frontend SDK
                user_password=True,  # convenient for CLI/test scripts (Phase 2's verification step)
                admin_user_password=True,
            ),
            generate_secret=False,  # public client (SPA) — no client secret
        )
