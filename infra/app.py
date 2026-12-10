#!/usr/bin/env python3
import aws_cdk as cdk
from aws_cdk import CfnOutput

from environments import get_environment
from stacks.api_stack import ApiStack
from stacks.auth_stack import AuthStack
from stacks.data_stack import DataStack
from stacks.email_stack import EmailStack

app = cdk.App()
deploy_env = get_environment(app.node.try_get_context("stage") or "dev")

data_stack = DataStack(app, deploy_env.resource_name("data"), deploy_env=deploy_env)
auth_stack = AuthStack(app, deploy_env.resource_name("auth"), deploy_env=deploy_env)
email_stack = EmailStack(app, deploy_env.resource_name("email"), deploy_env=deploy_env)
api_stack = ApiStack(
    app,
    deploy_env.resource_name("api"),
    deploy_env=deploy_env,
    tables=data_stack.tables,
    user_pool=auth_stack.user_pool,
    user_pool_client=auth_stack.user_pool_client,
)

# Consumed by bsm-web's per-stage env file (see that repo's CLAUDE.md) — one source of truth for
# frontend config, no hand-copying IDs between consoles.
CfnOutput(api_stack, "ApiUrl", value=api_stack.http_api.api_endpoint)
CfnOutput(api_stack, "UserPoolId", value=auth_stack.user_pool.user_pool_id)
CfnOutput(api_stack, "UserPoolClientId", value=auth_stack.user_pool_client.user_pool_client_id)

app.synth()
