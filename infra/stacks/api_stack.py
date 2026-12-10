"""The API: one Lambda running the FastAPI app (a "Lambdalith" via Mangum), behind an HTTP API.

HTTP API (not REST API) because it's cheaper and has a built-in JWT authorizer that validates Cognito
tokens directly — no custom Lambda authorizer needed. One Lambda for the whole app, not one per route,
to keep cold starts and IaC boilerplate down at this traffic scale (PDF's three outlets).

Packaging is split in two so a code-only deploy never runs Docker or pip:
- Dependencies live in a Lambda layer built from `app/layer/` — a folder holding ONLY requirements.txt.
  CDK re-bundles an asset only when its source hash changes, so the layer (Docker + pip install) is
  rebuilt only when that file changes. Never put anything else in that folder.
- The function code is the plain `app/` source zipped as-is (no bundling, no Docker).
"""

from pathlib import Path

from aws_cdk import Duration, Stack
from aws_cdk import aws_apigatewayv2 as apigwv2
from aws_cdk import aws_apigatewayv2_authorizers as authorizers
from aws_cdk import aws_apigatewayv2_integrations as integrations
from aws_cdk import aws_cognito as cognito
from aws_cdk import aws_dynamodb as dynamodb
from aws_cdk import aws_lambda as _lambda
from aws_cdk.aws_lambda_python_alpha import PythonLayerVersion
from constructs import Construct

from environments import Environment

APP_DIR = Path(__file__).resolve().parents[2] / "app"
LAYER_DIR = APP_DIR / "layer"

# Kept out of the function zip: local-dev/test artifacts (they'd bloat the package and, for .venv,
# churn the asset hash for no reason) and the layer's folder (shipped separately as the layer).
FUNCTION_CODE_EXCLUDES = [
    "layer",
    ".venv",
    ".vscode",
    ".pytest_cache",
    "__pycache__",
    "tests",
    "conftest.py",
    "requirements*.txt",
    "*.md",
]


class ApiStack(Stack):
    def __init__(
        self,
        scope: Construct,
        construct_id: str,
        *,
        deploy_env: Environment,
        tables: dict[str, dynamodb.Table],
        user_pool: cognito.UserPool,
        user_pool_client: cognito.UserPoolClient,
        **kwargs,
    ) -> None:
        super().__init__(scope, construct_id, **kwargs)

        table_name_env = {
            f"TABLE_{key.upper()}": table.table_name for key, table in tables.items()
        }

        deps_layer = PythonLayerVersion(
            self,
            "DepsLayer",
            layer_version_name=deploy_env.resource_name("api-deps"),
            entry=str(LAYER_DIR),
            compatible_runtimes=[_lambda.Runtime.PYTHON_3_13],
        )

        fn = _lambda.Function(
            self,
            "ApiFunction",
            function_name=deploy_env.resource_name("api"),
            runtime=_lambda.Runtime.PYTHON_3_13,
            handler="lambda_handler.handler",
            code=_lambda.Code.from_asset(str(APP_DIR), exclude=FUNCTION_CODE_EXCLUDES),
            layers=[deps_layer],
            timeout=Duration.seconds(29),  # HTTP API's own integration timeout caps at 30s
            memory_size=512,
            environment={
                "STAGE": deploy_env.name,
                **table_name_env,
            },
        )

        for table in tables.values():
            table.grant_read_write_data(fn)

        authorizer = authorizers.HttpUserPoolAuthorizer(
            "CognitoAuthorizer",
            user_pool,
            user_pool_clients=[user_pool_client],
        )

        http_api = apigwv2.HttpApi(
            self,
            "HttpApi",
            api_name=deploy_env.resource_name("api"),
            cors_preflight=apigwv2.CorsPreflightOptions(
                allow_origins=["*"],  # tighten to the real bsm-web origin once it's deployed
                allow_methods=[apigwv2.CorsHttpMethod.ANY],
                allow_headers=["Authorization", "Content-Type"],
            ),
        )

        integration = integrations.HttpLambdaIntegration("ApiIntegration", fn)

        http_api.add_routes(
            path="/{proxy+}",
            methods=[apigwv2.HttpMethod.ANY],
            integration=integration,
            authorizer=authorizer,
        )

        self.http_api = http_api
        self.fn = fn
