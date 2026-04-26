"""
1단계: OpenSearch 인덱스 생성
2단계: 아트 작품 DynamoDB + OpenSearch 적재
3단계: 시청 이력 AgentCore Memory 적재
4단계: 선호도 검증
"""
import json, boto3, time, sys, os
from pathlib import Path
from datetime import datetime
from requests_aws4auth import AWS4Auth
from opensearchpy import OpenSearch, RequestsHttpConnection

REGION = "us-east-1"
ACCOUNT = os.environ.get("AWS_ACCOUNT_ID", "")
AOSS_HOST = os.environ.get("AOSS_HOST", "")
DYNAMODB_TABLE = "art-metadata"
HISTORY_TABLE = "art-viewing-history"
AGENT_ID = os.environ.get("AGENT_ID", "")
AGENT_ALIAS_ID = os.environ.get("AGENT_ALIAS_ID", "")
INDEX_NAME = "art-metadata"
SAMPLE_DIR = Path(__file__).parent.parent.parent / "sample_data"

session = boto3.Session(region_name=REGION)
dynamodb = boto3.resource("dynamodb", region_name=REGION)
bedrock = boto3.client("bedrock-runtime", region_name=REGION)
bedrock_agent_rt = boto3.client("bedrock-agent-runtime", region_name=REGION)


def get_os_client():
    creds = session.get_credentials().get_frozen_credentials()
    auth = AWS4Auth(creds.access_key, creds.secret_key, REGION, "aoss", session_token=creds.token)
    return OpenSearch(
        hosts=[{"host": AOSS_HOST, "port": 443}],
        http_auth=auth,
        use_ssl=True,
        verify_certs=True,
        connection_class=RequestsHttpConnection,
        timeout=30,
    )


def step1_create_index():
    print("\n[STEP 1] OpenSearch 인덱스 생성")
    os_client = get_os_client()
    if os_client.indices.exists(index=INDEX_NAME):
        print(f"  ✓ 인덱스 '{INDEX_NAME}' 이미 존재")
        return os_client

    mapping = {
        "settings": {"index": {"knn": True}},
        "mappings": {
            "properties": {
                "art_id":  {"type": "keyword"},
                "title":   {"type": "text"},
                "category":{"type": "keyword"},
                "embedding": {
                    "type": "knn_vector",
                    "dimension": 1024,
                    "method": {"name": "hnsw", "space_type": "cosinesimil", "engine": "faiss"}
                },
                "metadata": {
                    "properties": {
                        "description": {
                            "properties": {
                                "short":    {"type": "text"},
                                "detailed": {"type": "text"},
                                "tags":     {"type": "keyword"}
                            }
                        },
                        "classification": {
                            "properties": {
                                "style":     {"type": "keyword"},
                                "subject":   {"type": "keyword"},
                                "technique": {"type": "keyword"},
                                "era":       {"type": "keyword"},
                                "movement":  {"type": "keyword"}
                            }
                        },
                        "mood": {
                            "properties": {
                                "primary":   {"type": "keyword"},
                                "secondary": {"type": "keyword"},
                                "energy":    {"type": "keyword"}
                            }
                        },
                        "visual": {
                            "properties": {
                                "color_tone": {"type": "keyword"},
                                "brightness": {"type": "keyword"},
                                "contrast":   {"type": "keyword"}
                            }
                        }
                    }
                }
            }
        }
    }
    resp = os_client.indices.create(index=INDEX_NAME, body=mapping)
    print(f"  ✓ 인덱스 생성 완료: {resp}")
    return os_client


def generate_embedding(text: str) -> list:
    resp = bedrock.invoke_model(
        modelId="amazon.titan-embed-text-v2:0",
        body=json.dumps({"inputText": text[:8000]})
    )
    return json.loads(resp["body"].read())["embedding"]


def step2_load_artworks(os_client):
    print("\n[STEP 2] 아트 작품 DynamoDB + OpenSearch 적재")
    arts = json.loads((SAMPLE_DIR / "sample_arts.json").read_text(encoding="utf-8"))
    table = dynamodb.Table(DYNAMODB_TABLE)

    for art in arts:
        meta = art["metadata"]
        # DynamoDB
        table.put_item(Item={
            "art_id": art["art_id"],
            "title": art["title"],
            "category": art["category"],
            "metadata": meta,
            "extracted_at": datetime.utcnow().isoformat(),
            "status": "indexed"
        })

        # 임베딩 텍스트
        embed_text = " ".join([
            art["title"],
            meta["description"]["detailed"],
            " ".join(meta["description"]["tags"]),
            meta["classification"]["style"],
            meta["classification"]["subject"],
            meta["mood"]["primary"],
            " ".join(art["category"])
        ])
        embedding = generate_embedding(embed_text)

        # OpenSearch (AOSS는 id 지정 불가 → art_id 필드로 식별)
        os_client.index(index=INDEX_NAME, body={
            "art_id": art["art_id"],
            "title": art["title"],
            "category": art["category"],
            "metadata": meta,
            "embedding": embedding,
            "indexed_at": datetime.utcnow().isoformat()
        })
        print(f"  ✓ {art['art_id']} - {art['title']}")
        time.sleep(0.3)

    print(f"  → {len(arts)}개 작품 적재 완료")


def invoke_agent_fire_and_forget(session_id: str, text: str):
    """에이전트 호출 후 스트림 소비 (Memory 저장용)"""
    resp = bedrock_agent_rt.invoke_agent(
        agentId=AGENT_ID,
        agentAliasId=AGENT_ALIAS_ID,
        sessionId=session_id,
        memoryId=f"mem-{session_id[:20]}",
        inputText=text,
        enableTrace=False,
    )
    # 스트림 완전 소비해야 Memory에 저장됨
    result = ""
    for event in resp.get("completion", []):
        if "chunk" in event:
            chunk = event["chunk"].get("bytes", b"")
            result += chunk.decode("utf-8") if isinstance(chunk, bytes) else ""
    return result


def step3_load_viewing_logs():
    print("\n[STEP 3] 시청 이력 → AgentCore Memory 적재")
    data = json.loads((SAMPLE_DIR / "dummy_viewing_logs.json").read_text(encoding="utf-8"))
    history_table = dynamodb.Table(HISTORY_TABLE)

    for user in data["users"]:
        uid = user["user_id"]
        logs = user["viewing_logs"]
        if not logs:
            print(f"  [{uid}] 시청 기록 없음 (cold start)")
            continue

        print(f"\n  [{uid}] {len(logs)}개 이벤트 적재 중...")
        for log in logs:
            duration = log["duration"]
            wallpaper = log["wallpaper_set"]
            favorited = log["favorited"]

            if wallpaper or favorited:
                pref = "강한 선호"
            elif duration >= 120:
                pref = "선호"
            elif duration <= 15:
                pref = "비선호"
            else:
                pref = "중립"

            event_text = (
                f"{uid}가 '{log['title']}'({', '.join(log['categories'])}) 작품을 "
                f"{duration}초 시청. 배경화면설정: {wallpaper}. 즐겨찾기: {favorited}. 선호도: {pref}"
            )

            # DynamoDB 이력 저장
            history_table.put_item(Item={
                "user_id": uid,
                "timestamp": datetime.utcnow().isoformat() + f"-{log['art_id']}",
                "art_id": log["art_id"],
                "duration": duration,
                "wallpaper_set": wallpaper,
                "favorited": favorited,
            })

            # Memory 이벤트 저장
            try:
                invoke_agent_fire_and_forget(f"history-{uid}", event_text)
                print(f"    ✓ {log['art_id']} ({pref})")
            except Exception as e:
                print(f"    ✗ {log['art_id']} 실패: {e}")
            time.sleep(1.0)

    print("\n  → 시청 이력 적재 완료")


def step4_verify():
    print("\n[STEP 4] 사용자별 선호도 검증")
    data = json.loads((SAMPLE_DIR / "dummy_viewing_logs.json").read_text(encoding="utf-8"))

    for user in data["users"]:
        uid = user["user_id"]
        expected = user["expected_preference"]
        print(f"\n  [{uid}]")
        print(f"    예상: {expected}")

        if not user["viewing_logs"]:
            print(f"    학습: 시청 기록 없음 (cold start → 인기 작품 추천 예정)")
            continue

        try:
            result = invoke_agent_fire_and_forget(
                f"verify-{uid}-{int(time.time())}",
                f"{uid}의 아트 작품 시청 이력을 바탕으로 선호도를 한 문장으로 요약해주세요."
            )
            print(f"    학습: {result[:200] if result else '(응답 없음)'}")
        except Exception as e:
            print(f"    학습: 조회 실패 - {e}")
        time.sleep(2)


if __name__ == "__main__":
    print("=" * 60)
    print("🎨 아트 큐레이션 AI - 데이터 적재 시작")
    print(f"   Agent: {AGENT_ID} / Alias: {AGENT_ALIAS_ID}")
    print(f"   AOSS:  {AOSS_HOST}")
    print("=" * 60)

    os_client = step1_create_index()
    step2_load_artworks(os_client)
    step3_load_viewing_logs()
    step4_verify()

    print("\n" + "=" * 60)
    print("✅ 완료! 이제 API 서버를 실행하세요:")
    print("   cd art-curation-ai/backend/api && python3 server.py")
    print("=" * 60)
