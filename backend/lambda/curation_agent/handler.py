"""
F2. 큐레이션 에이전트 API
POST /curate → Bedrock Agent + Strands SDK → 개인화 추천
"""
import json
import boto3
import os
from datetime import datetime

bedrock_agent_runtime = boto3.client(
    "bedrock-agent-runtime",
    region_name=os.environ.get("AWS_REGION", "us-east-1")
)

AGENT_ID = os.environ["AGENT_ID"]
AGENT_ALIAS_ID = os.environ["AGENT_ALIAS_ID"]
MEMORY_ID = os.environ["AGENTCORE_MEMORY_ID"]


def invoke_curation_agent(user_id: str, query: str) -> str:
    """Bedrock Agent 호출 - Memory 기반 개인화 추천"""
    session_id = f"curate-{user_id}-{datetime.utcnow().strftime('%Y%m%d%H')}"

    personalized_query = (
        f"사용자 ID: {user_id}\n"
        f"요청: {query}\n\n"
        f"이 사용자의 시청 이력과 선호도를 Memory에서 조회하여 "
        f"개인화된 아트 작품을 추천해주세요. "
        f"시청 이력이 없는 신규 사용자라면 인기 작품을 추천해주세요."
    )

    response_text = ""
    response = bedrock_agent_runtime.invoke_agent(
        agentId=AGENT_ID,
        agentAliasId=AGENT_ALIAS_ID,
        sessionId=session_id,
        memoryId=MEMORY_ID,
        inputText=personalized_query,
        enableTrace=False
    )

    for event in response.get("completion", []):
        if "chunk" in event:
            chunk = event["chunk"]
            if "bytes" in chunk:
                response_text += chunk["bytes"].decode("utf-8")

    return response_text


def lambda_handler(event, context):
    """API Gateway 핸들러"""
    headers = {
        "Content-Type": "application/json",
        "Access-Control-Allow-Origin": "*",
        "Access-Control-Allow-Headers": "Content-Type,Authorization",
        "Access-Control-Allow-Methods": "POST,OPTIONS"
    }

    if event.get("httpMethod") == "OPTIONS":
        return {"statusCode": 200, "headers": headers, "body": ""}

    try:
        body = json.loads(event.get("body", "{}"))
        user_id = body.get("user_id", "anonymous")
        query = body.get("query", "추천해줘")

        recommendation = invoke_curation_agent(user_id, query)

        return {
            "statusCode": 200,
            "headers": headers,
            "body": json.dumps({
                "user_id": user_id,
                "query": query,
                "recommendation": recommendation,
                "timestamp": datetime.utcnow().isoformat()
            }, ensure_ascii=False)
        }

    except Exception as e:
        print(f"Error: {e}")
        return {
            "statusCode": 500,
            "headers": headers,
            "body": json.dumps({"error": str(e)})
        }
