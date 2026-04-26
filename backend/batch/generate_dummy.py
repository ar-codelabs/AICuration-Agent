"""
더미 데이터 생성 스크립트
1. sample_arts.json → DynamoDB + OpenSearch 저장
2. dummy_viewing_logs.json → AgentCore Memory 이벤트 적재
3. 사용자별 학습된 선호도 출력
"""
import json
import boto3
import os
import sys
import time
from pathlib import Path
from datetime import datetime

# 환경 변수 (실행 전 설정 필요)
AWS_REGION = os.environ.get("AWS_REGION", "us-east-1")
DYNAMODB_TABLE = os.environ.get("DYNAMODB_TABLE", "art-metadata")
OPENSEARCH_ENDPOINT = os.environ.get("OPENSEARCH_ENDPOINT", "")
AGENTCORE_MEMORY_ID = os.environ.get("AGENTCORE_MEMORY_ID", "")
AGENT_ID = os.environ.get("AGENT_ID", "")
AGENT_ALIAS_ID = os.environ.get("AGENT_ALIAS_ID", "")

dynamodb = boto3.resource("dynamodb", region_name=AWS_REGION)
bedrock = boto3.client("bedrock-runtime", region_name=AWS_REGION)
bedrock_agent_runtime = boto3.client("bedrock-agent-runtime", region_name=AWS_REGION)

SAMPLE_DATA_DIR = Path(__file__).parent.parent.parent / "sample_data"


def get_opensearch_client():
    """OpenSearch 클라이언트 생성 (AOSS SigV4)"""
    from opensearchpy import OpenSearch, RequestsHttpConnection
    from requests_aws4auth import AWS4Auth

    session = boto3.Session()
    creds = session.get_credentials()
    awsauth = AWS4Auth(
        creds.access_key, creds.secret_key, AWS_REGION, "aoss",
        session_token=creds.token
    )
    return OpenSearch(
        hosts=[{"host": OPENSEARCH_ENDPOINT.replace("https://", ""), "port": 443}],
        http_auth=awsauth,
        use_ssl=True,
        verify_certs=True,
        connection_class=RequestsHttpConnection
    )


def generate_embedding(text: str) -> list:
    """Bedrock Titan Embedding으로 텍스트 벡터 생성"""
    response = bedrock.invoke_model(
        modelId="amazon.titan-embed-text-v2:0",
        body=json.dumps({"inputText": text})
    )
    return json.loads(response["body"].read())["embedding"]


def save_art_to_dynamodb(art: dict):
    """아트 작품 메타데이터를 DynamoDB에 저장"""
    table = dynamodb.Table(DYNAMODB_TABLE)
    item = {
        "art_id": art["art_id"],
        "title": art["title"],
        "category": art["category"],
        "metadata": art["metadata"],
        "extracted_at": datetime.utcnow().isoformat(),
        "status": "indexed"
    }
    table.put_item(Item=item)
    print(f"  ✓ DynamoDB 저장: {art['art_id']} - {art['title']}")


def index_art_to_opensearch(art: dict, os_client):
    """아트 작품을 OpenSearch에 인덱싱"""
    meta = art["metadata"]
    text_for_embedding = " ".join([
        art["title"],
        meta["description"]["detailed"],
        " ".join(meta["description"]["tags"]),
        meta["classification"]["style"],
        meta["classification"]["subject"],
        meta["mood"]["primary"],
        " ".join(art["category"])
    ])

    embedding = generate_embedding(text_for_embedding)

    doc = {
        "art_id": art["art_id"],
        "title": art["title"],
        "category": art["category"],
        "metadata": meta,
        "embedding": embedding,
        "indexed_at": datetime.utcnow().isoformat()
    }

    os_client.index(index="art-metadata", id=art["art_id"], body=doc)
    print(f"  ✓ OpenSearch 인덱싱: {art['art_id']} - {art['title']}")


def ensure_opensearch_index(os_client):
    """OpenSearch 인덱스 생성 (없으면)"""
    index_name = "art-metadata"
    if os_client.indices.exists(index=index_name):
        return

    mapping = {
        "mappings": {
            "properties": {
                "art_id": {"type": "keyword"},
                "title": {"type": "text", "analyzer": "standard"},
                "category": {"type": "keyword"},
                "embedding": {"type": "knn_vector", "dimension": 1024,
                               "method": {"name": "hnsw", "engine": "faiss"}},
                "metadata": {
                    "properties": {
                        "description": {
                            "properties": {
                                "short": {"type": "text"},
                                "detailed": {"type": "text"},
                                "tags": {"type": "keyword"}
                            }
                        },
                        "classification": {
                            "properties": {
                                "style": {"type": "keyword"},
                                "subject": {"type": "keyword"},
                                "technique": {"type": "keyword"},
                                "era": {"type": "keyword"},
                                "movement": {"type": "keyword"}
                            }
                        },
                        "mood": {
                            "properties": {
                                "primary": {"type": "keyword"},
                                "secondary": {"type": "keyword"},
                                "energy": {"type": "keyword"}
                            }
                        },
                        "visual": {
                            "properties": {
                                "color_tone": {"type": "keyword"},
                                "brightness": {"type": "keyword"},
                                "contrast": {"type": "keyword"}
                            }
                        }
                    }
                }
            }
        },
        "settings": {"index": {"knn": True}}
    }
    os_client.indices.create(index=index_name, body=mapping)
    print(f"  ✓ OpenSearch 인덱스 생성: {index_name}")


def save_viewing_event_to_memory(user_id: str, log: dict):
    """AgentCore Memory에 시청 이벤트 저장"""
    duration = log["duration"]
    wallpaper = log["wallpaper_set"]
    favorited = log["favorited"]
    title = log["title"]
    categories = log["categories"]

    if wallpaper or favorited:
        preference = "강한 선호"
    elif duration >= 120:
        preference = "선호"
    elif duration <= 15:
        preference = "비선호"
    else:
        preference = "중립"

    event_text = (
        f"{user_id}가 '{title}'({', '.join(categories)}) 작품을 {duration}초 시청. "
        f"배경화면설정: {wallpaper}. 즐겨찾기: {favorited}. "
        f"선호도: {preference}"
    )

    bedrock_agent_runtime.invoke_agent(
        agentId=AGENT_ID,
        agentAliasId=AGENT_ALIAS_ID,
        sessionId=f"history-load-{user_id}",
        memoryId=AGENTCORE_MEMORY_ID,
        inputText=event_text,
        enableTrace=False
    )
    print(f"  ✓ Memory 이벤트: {user_id} → {title} ({duration}초, {preference})")


def query_user_preference(user_id: str) -> str:
    """Memory에서 사용자 선호도 조회"""
    response = bedrock_agent_runtime.invoke_agent(
        agentId=AGENT_ID,
        agentAliasId=AGENT_ALIAS_ID,
        sessionId=f"pref-query-{user_id}-{int(time.time())}",
        memoryId=AGENTCORE_MEMORY_ID,
        inputText=f"{user_id}의 아트 작품 시청 이력을 바탕으로 선호도를 한 문장으로 요약해주세요.",
        enableTrace=False
    )

    result = ""
    for event in response.get("completion", []):
        if "chunk" in event and "bytes" in event["chunk"]:
            result += event["chunk"]["bytes"].decode("utf-8")
    return result.strip() or "선호도 정보 없음"


def step1_load_artworks():
    """Step 1: 아트 작품 데이터 DynamoDB + OpenSearch 저장"""
    print("\n" + "="*60)
    print("STEP 1: 아트 작품 메타데이터 적재")
    print("="*60)

    arts_path = SAMPLE_DATA_DIR / "sample_arts.json"
    with open(arts_path, "r", encoding="utf-8") as f:
        arts = json.load(f)

    # DynamoDB 저장
    print(f"\n[DynamoDB] {DYNAMODB_TABLE} 테이블에 {len(arts)}개 작품 저장 중...")
    for art in arts:
        save_art_to_dynamodb(art)

    # OpenSearch 인덱싱
    if OPENSEARCH_ENDPOINT:
        print(f"\n[OpenSearch] art-metadata 인덱스에 {len(arts)}개 작품 인덱싱 중...")
        os_client = get_opensearch_client()
        ensure_opensearch_index(os_client)
        for art in arts:
            index_art_to_opensearch(art, os_client)
            time.sleep(0.2)  # rate limit 방지
    else:
        print("\n[OpenSearch] OPENSEARCH_ENDPOINT 미설정 - 스킵")

    print(f"\n✅ Step 1 완료: {len(arts)}개 작품 적재")
    return arts


def step2_load_viewing_logs():
    """Step 2: 시청 이력 AgentCore Memory에 적재"""
    print("\n" + "="*60)
    print("STEP 2: 시청 이력 Memory 적재")
    print("="*60)

    logs_path = SAMPLE_DATA_DIR / "dummy_viewing_logs.json"
    with open(logs_path, "r", encoding="utf-8") as f:
        data = json.load(f)

    if not AGENT_ID or not AGENTCORE_MEMORY_ID:
        print("\n⚠️  AGENT_ID 또는 AGENTCORE_MEMORY_ID 미설정 - Memory 적재 스킵")
        print("   환경 변수를 설정한 후 다시 실행하세요.")
        return data["users"]

    total_events = 0
    for user in data["users"]:
        user_id = user["user_id"]
        logs = user["viewing_logs"]

        if not logs:
            print(f"\n[{user_id}] 시청 기록 없음 (cold start 사용자)")
            continue

        print(f"\n[{user_id}] {len(logs)}개 시청 이벤트 적재 중...")
        for log in logs:
            save_viewing_event_to_memory(user_id, log)
            time.sleep(0.5)  # Memory API rate limit
            total_events += 1

    print(f"\n✅ Step 2 완료: 총 {total_events}개 이벤트 적재")
    return data["users"]


def step3_verify_preferences(users: list):
    """Step 3: 사용자별 학습된 선호도 출력"""
    print("\n" + "="*60)
    print("STEP 3: 사용자별 학습된 선호도 확인")
    print("="*60)

    if not AGENT_ID or not AGENTCORE_MEMORY_ID:
        print("\n⚠️  AGENT_ID 미설정 - 선호도 조회 스킵")
        print("\n[예상 선호도]")
        for user in users:
            print(f"  {user['user_id']}: {user['expected_preference']}")
        return

    for user in users:
        user_id = user["user_id"]
        expected = user["expected_preference"]
        print(f"\n[{user_id}]")
        print(f"  예상: {expected}")

        if user["viewing_logs"]:
            time.sleep(1)
            learned = query_user_preference(user_id)
            print(f"  학습: {learned}")
        else:
            print(f"  학습: 시청 기록 없음 (cold start)")


def main():
    print("🎨 아트 큐레이션 AI - 더미 데이터 생성")
    print(f"   Region: {AWS_REGION}")
    print(f"   DynamoDB: {DYNAMODB_TABLE}")
    print(f"   OpenSearch: {OPENSEARCH_ENDPOINT or '미설정'}")
    print(f"   Memory ID: {AGENTCORE_MEMORY_ID or '미설정'}")

    arts = step1_load_artworks()
    users = step2_load_viewing_logs()
    step3_verify_preferences(users)

    print("\n" + "="*60)
    print("✅ 더미 데이터 생성 완료!")
    print("="*60)
    print("\n다음 데모 시나리오를 실행하세요:")
    print("  python demo.py user-A '추천해줘'")
    print("  python demo.py user-B '추천해줘'")
    print("  python demo.py user-E '추천해줘'  # cold start")
    print("  python demo.py user-A '여름에 어울리는 작품 추천해줘'")


if __name__ == "__main__":
    main()
