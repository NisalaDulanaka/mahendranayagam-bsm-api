"""The API: one Lambda running the FastAPI app (a "Lambdalith" via Mangum), behind an HTTP API.

HTTP API (not REST API) because it's cheaper and has a built-in JWT authorizer that validates Cognito
tokens directly — no custom Lambda authorizer needed. One Lambda for the whole app, not one per route,
to keep cold starts and IaC boilerplate down at this traffic scale (PDF's three outlets).
"""

from pathlib import Path

from aws_cdk import Duration, Stack
from aws_cdk import aws_apigatewayv2 as apigwv2
from aws_cdk import aws_apigatewayv2_authorizers as authorizers
from aws_cdk import aws_apigatewayv2_integrations as integrations
from aws_cdk import aws_cognito as cognito
from aws_cdk import aws_dynamodb as dynamodb
from aws_cdk import aws_lambda as _lambda
from aws_cdk.aws_lambda_python_alpha import PythonFunction
from constructs import Construct

APP_DIR = Path(__file__).resolve().parents[2] / "app"


class ApiStack(Stack):
    def __init__(
        self,
        scope: Construct,
        construct_id: str,
        *,
        stage: str,
        tables: dict[str, dynamodb.Table],
        user_pool: cognito.UserPool,
        user_pool_client: cognito.UserPoolClient,
        **kwargs,
    ) -> None:
        super().__init__(scope, construct_id, **kwargs)

        table_name_env = {
            f"TABLE_{key.upper()}": table.table_name for key, table in tables.items()
        }

        fn = PythonFunction(
            self,
            "ApiFunction",
            entry=str(APP_DIR),
            runtime=_lambda.Runtime.PYTHON_3_13,
            index="lambda_handler.py",
            handler="handler",
            timeout=Duration.seconds(29),  # HTTP API's own integration timeout caps at 30s
            memory_size=512,
            environment={
                "STAGE": stage,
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
            api_name=f"bsm-{stage}-api",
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
