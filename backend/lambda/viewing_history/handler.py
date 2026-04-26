"""
F2. 시청 이력 수집 API
POST /viewing-history → AgentCore Memory에 event 저장
"""
import json
import boto3
import os
from datetime import datetime

# AgentCore Memory 클라이언트
bedrock_agent = boto3.client("bedrock-agent-runtime", region_name=os.environ.get("AWS_REGION", "us-east-1"))
dynamodb = boto3.resource("dynamodb")

MEMORY_ID = os.environ["AGENTCORE_MEMORY_ID"]
HISTORY_TABLE = os.environ.get("HISTORY_TABLE", "art-viewing-history")


def save_viewing_event_to_memory(user_id: str, art_id: str, title: str,
                                  categories: list, duration: int,
                                  wallpaper_set: bool, favorited: bool):
    """AgentCore Memory에 시청 이벤트 저장"""

    # 선호도 판단
    if wallpaper_set or favorited:
        preference = "강한 선호"
    elif duration >= 120:
        preference = "선호"
    elif duration <= 15:
        preference = "비선호"
    else:
        preference = "중립"

    event_text = (
        f"{user_id}가 '{title}'({', '.join(categories)}) 작품을 {duration}초 시청. "
        f"배경화면설정: {wallpaper_set}. 즐겨찾기: {favorited}. "
        f"선호도: {preference}"
    )

    bedrock_agent.invoke_agent(
        agentId=os.environ.get("AGENT_ID", ""),
        agentAliasId=os.environ.get("AGENT_ALIAS_ID", ""),
        sessionId=f"history-{user_id}",
        memoryId=MEMORY_ID,
        inputText=event_text,
        enableTrace=False
    )


def save_to_dynamodb(user_id: str, art_id: str, duration: int,
                      wallpaper_set: bool, favorited: bool):
    """DynamoDB에 시청 이력 저장 (분석용)"""
    table = dynamodb.Table(HISTORY_TABLE)
    table.put_item(Item={
        "user_id": user_id,
        "timestamp": datetime.utcnow().isoformat(),
        "art_id": art_id,
        "duration": duration,
        "wallpaper_set": wallpaper_set,
        "favorited": favorited
    })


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

        user_id = body["user_id"]
        art_id = body["art_id"]
        title = body["title"]
        categories = body.get("categories", [])
        duration = int(body["duration"])
        wallpaper_set = bool(body.get("wallpaper_set", False))
        favorited = bool(body.get("favorited", False))

        # DynamoDB 저장
        save_to_dynamodb(user_id, art_id, duration, wallpaper_set, favorited)

        # Memory 이벤트 저장
        save_viewing_event_to_memory(
            user_id, art_id, title, categories,
            duration, wallpaper_set, favorited
        )

        return {
            "statusCode": 200,
            "headers": headers,
            "body": json.dumps({"message": "시청 이력이 저장되었습니다.", "art_id": art_id})
        }

    except KeyError as e:
        return {
            "statusCode": 400,
            "headers": headers,
            "body": json.dumps({"error": f"필수 필드 누락: {str(e)}"})
        }
    except Exception as e:
        print(f"Error: {e}")
        return {
            "statusCode": 500,
            "headers": headers,
            "body": json.dumps({"error": str(e)})
        }
