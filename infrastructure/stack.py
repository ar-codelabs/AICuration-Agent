"""
AWS CDK 인프라 스택
DynamoDB + OpenSearch Serverless + Lambda + API Gateway + S3
"""
import aws_cdk as cdk
from aws_cdk import (
    aws_dynamodb as dynamodb,
    aws_lambda as lambda_,
    aws_s3 as s3,
    aws_s3_notifications as s3n,
    aws_apigateway as apigw,
    aws_iam as iam,
    aws_opensearchserverless as aoss,
    Duration, RemovalPolicy
)
from constructs import Construct


class ArtCurationStack(cdk.Stack):
    def __init__(self, scope: Construct, id: str, **kwargs):
        super().__init__(scope, id, **kwargs)

        # ── S3: 아트 이미지 버킷 ──────────────────────────────
        art_bucket = s3.Bucket(self, "ArtImageBucket",
            bucket_name=f"art-images-{self.account}",
            removal_policy=RemovalPolicy.DESTROY,
            cors=[s3.CorsRule(
                allowed_methods=[s3.HttpMethods.GET, s3.HttpMethods.PUT],
                allowed_origins=["*"],
                allowed_headers=["*"]
            )]
        )

        # ── DynamoDB: 메타데이터 테이블 ───────────────────────
        metadata_table = dynamodb.Table(self, "ArtMetadataTable",
            table_name="art-metadata",
            partition_key=dynamodb.Attribute(name="art_id", type=dynamodb.AttributeType.STRING),
            billing_mode=dynamodb.BillingMode.PAY_PER_REQUEST,
            removal_policy=RemovalPolicy.DESTROY
        )

        history_table = dynamodb.Table(self, "ViewingHistoryTable",
            table_name="art-viewing-history",
            partition_key=dynamodb.Attribute(name="user_id", type=dynamodb.AttributeType.STRING),
            sort_key=dynamodb.Attribute(name="timestamp", type=dynamodb.AttributeType.STRING),
            billing_mode=dynamodb.BillingMode.PAY_PER_REQUEST,
            removal_policy=RemovalPolicy.DESTROY
        )

        # ── OpenSearch Serverless ─────────────────────────────
        cfn_collection = aoss.CfnCollection(self, "ArtMetadataCollection",
            name="art-metadata",
            type="VECTORSEARCH",
            description="Art metadata vector search collection"
        )

        # 암호화 정책
        aoss.CfnSecurityPolicy(self, "EncryptionPolicy",
            name="art-metadata-enc",
            type="encryption",
            policy=cdk.Fn.to_json({
                "Rules": [{"ResourceType": "collection", "Resource": ["collection/art-metadata"]}],
                "AWSOwnedKey": True
            })
        )

        # 네트워크 정책 (퍼블릭 접근)
        aoss.CfnSecurityPolicy(self, "NetworkPolicy",
            name="art-metadata-net",
            type="network",
            policy=cdk.Fn.to_json([{
                "Rules": [
                    {"ResourceType": "collection", "Resource": ["collection/art-metadata"]},
                    {"ResourceType": "dashboard", "Resource": ["collection/art-metadata"]}
                ],
                "AllowFromPublic": True
            }])
        )

        # ── Lambda 공통 레이어 ────────────────────────────────
        lambda_layer = lambda_.LayerVersion(self, "ArtCurationLayer",
            code=lambda_.Code.from_asset("backend/lambda/layer"),
            compatible_runtimes=[lambda_.Runtime.PYTHON_3_12],
            description="opensearch-py, requests-aws4auth, strands-agents"
        )

        common_env = {
            "DYNAMODB_TABLE": metadata_table.table_name,
            "OPENSEARCH_ENDPOINT": cfn_collection.attr_collection_endpoint,
            "AWS_REGION": self.region,
        }

        # ── Lambda: 메타데이터 추출기 ─────────────────────────
        extractor_fn = lambda_.Function(self, "MetadataExtractor",
            function_name="art-metadata-extractor",
            runtime=lambda_.Runtime.PYTHON_3_12,
            handler="handler.lambda_handler",
            code=lambda_.Code.from_asset("backend/lambda/metadata_extractor"),
            timeout=Duration.minutes(5),
            memory_size=1024,
            layers=[lambda_layer],
            environment=common_env
        )
        art_bucket.grant_read(extractor_fn)
        metadata_table.grant_write_data(extractor_fn)
        extractor_fn.add_to_role_policy(iam.PolicyStatement(
            actions=["bedrock:InvokeModel", "aoss:APIAccessAll"],
            resources=["*"]
        ))

        # S3 트리거
        art_bucket.add_event_notification(
            s3.EventType.OBJECT_CREATED,
            s3n.LambdaDestination(extractor_fn),
            s3.NotificationKeyFilter(prefix="arts/", suffix=".jpg")
        )

        # ── Lambda: 시청 이력 API ─────────────────────────────
        history_fn = lambda_.Function(self, "ViewingHistoryFn",
            function_name="art-viewing-history",
            runtime=lambda_.Runtime.PYTHON_3_12,
            handler="handler.lambda_handler",
            code=lambda_.Code.from_asset("backend/lambda/viewing_history"),
            timeout=Duration.seconds(30),
            layers=[lambda_layer],
            environment={
                **common_env,
                "HISTORY_TABLE": history_table.table_name,
                "AGENTCORE_MEMORY_ID": cdk.CfnParameter(self, "MemoryId", type="String").value_as_string,
                "AGENT_ID": cdk.CfnParameter(self, "AgentId", type="String").value_as_string,
                "AGENT_ALIAS_ID": cdk.CfnParameter(self, "AgentAliasId", type="String").value_as_string,
            }
        )
        history_table.grant_write_data(history_fn)
        history_fn.add_to_role_policy(iam.PolicyStatement(
            actions=["bedrock:InvokeAgent"],
            resources=["*"]
        ))

        # ── Lambda: 큐레이션 에이전트 API ────────────────────
        curation_fn = lambda_.Function(self, "CurationAgentFn",
            function_name="art-curation-agent",
            runtime=lambda_.Runtime.PYTHON_3_12,
            handler="handler.lambda_handler",
            code=lambda_.Code.from_asset("backend/lambda/curation_agent"),
            timeout=Duration.minutes(2),
            memory_size=512,
            layers=[lambda_layer],
            environment={
                **common_env,
                "AGENTCORE_MEMORY_ID": history_fn.environment["AGENTCORE_MEMORY_ID"],
                "AGENT_ID": history_fn.environment["AGENT_ID"],
                "AGENT_ALIAS_ID": history_fn.environment["AGENT_ALIAS_ID"],
            }
        )
        curation_fn.add_to_role_policy(iam.PolicyStatement(
            actions=["bedrock:InvokeAgent", "bedrock:InvokeModel", "aoss:APIAccessAll"],
            resources=["*"]
        ))

        # ── API Gateway ───────────────────────────────────────
        api = apigw.RestApi(self, "ArtCurationApi",
            rest_api_name="art-curation-api",
            default_cors_preflight_options=apigw.CorsOptions(
                allow_origins=apigw.Cors.ALL_ORIGINS,
                allow_methods=apigw.Cors.ALL_METHODS
            )
        )

        history_resource = api.root.add_resource("viewing-history")
        history_resource.add_method("POST", apigw.LambdaIntegration(history_fn))

        curate_resource = api.root.add_resource("curate")
        curate_resource.add_method("POST", apigw.LambdaIntegration(curation_fn))

        # ── Outputs ───────────────────────────────────────────
        cdk.CfnOutput(self, "ApiEndpoint", value=api.url)
        cdk.CfnOutput(self, "ArtBucketName", value=art_bucket.bucket_name)
        cdk.CfnOutput(self, "OpenSearchEndpoint", value=cfn_collection.attr_collection_endpoint)


app = cdk.App()
ArtCurationStack(app, "ArtCurationStack", env=cdk.Environment(
    account=app.node.try_get_context("account"),
    region=app.node.try_get_context("region") or "us-east-1"
))
app.synth()
