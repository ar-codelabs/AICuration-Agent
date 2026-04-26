"""
Strands SDK 기반 큐레이션 에이전트
Tools: search_artworks, get_user_preferences, get_popular_artworks, get_artwork_detail
"""
import json, boto3, os
from strands import Agent, tool
from strands.models import BedrockModel

REGION        = os.environ.get("AWS_REGION", "us-east-1")
AOSS_HOST     = os.environ.get("AOSS_HOST", "")
DDB_TABLE     = os.environ.get("DYNAMODB_TABLE", "art-metadata")
HISTORY_TABLE = os.environ.get("HISTORY_TABLE", "art-viewing-history")
AGENT_ID      = os.environ.get("AGENT_ID", "")
AGENT_ALIAS   = os.environ.get("AGENT_ALIAS_ID", "")

_session          = boto3.Session(region_name=REGION)
_dynamodb         = boto3.resource("dynamodb", region_name=REGION)
_bedrock          = boto3.client("bedrock-runtime", region_name=REGION)
_bedrock_agent_rt = boto3.client("bedrock-agent-runtime", region_name=REGION)


def _os_client():
    from requests_aws4auth import AWS4Auth
    from opensearchpy import OpenSearch, RequestsHttpConnection
    creds = _session.get_credentials().get_frozen_credentials()
    auth = AWS4Auth(creds.access_key, creds.secret_key, REGION, "aoss", session_token=creds.token)
    return OpenSearch(
        hosts=[{"host": AOSS_HOST, "port": 443}],
        http_auth=auth, use_ssl=True, verify_certs=True,
        connection_class=RequestsHttpConnection, timeout=20,
    )


@tool
def search_artworks(query: str, limit: int = 5) -> str:
    """
    OpenSearch에서 아트 작품을 키워드/의미 기반으로 검색합니다.

    Args:
        query: 검색어 (예: "차분한 풍경화", "현대적 추상", "여름 여행")
        limit: 반환할 최대 작품 수 (기본 5)

    Returns:
        검색된 작품 목록 JSON 문자열
    """
    try:
        client = _os_client()
        body = {
            "size": limit,
            "query": {
                "multi_match": {
                    "query": query,
                    "fields": [
                        "title^3",
                        "category^2",
                        "artist^2",
                        "metadata.description.tags^2",
                        "metadata.description.detailed",
                        "metadata.description.short",
                        "metadata.classification.style",
                        "metadata.classification.subject",
                        "metadata.mood.primary"
                    ]
                }
            }
        }
        resp = client.search(index="art-metadata", body=body)
        results = []
        for hit in resp["hits"]["hits"]:
            src = hit["_source"]
            results.append({
                "art_id": src.get("art_id"),
                "title": src.get("title"),
                "category": src.get("category", []),
                "score": round(hit["_score"], 3),
                "short_desc": src.get("metadata", {}).get("description", {}).get("short", ""),
                "mood": src.get("metadata", {}).get("mood", {}).get("primary", ""),
                "style": src.get("metadata", {}).get("classification", {}).get("style", ""),
                "tags": src.get("metadata", {}).get("description", {}).get("tags", [])
            })
        return json.dumps(results, ensure_ascii=False)
    except Exception as e:
        return json.dumps({"error": str(e)})


@tool
def get_artwork_detail(art_id: str) -> str:
    """
    특정 아트 작품의 상세 메타데이터를 DynamoDB에서 조회합니다.

    Args:
        art_id: 작품 ID (예: "art-001")

    Returns:
        작품 상세 정보 JSON 문자열
    """
    try:
        table = _dynamodb.Table(DDB_TABLE)
        resp = table.get_item(Key={"art_id": art_id})
        item = resp.get("Item")
        if not item:
            return json.dumps({"error": f"{art_id} 없음"})
        return json.dumps(item, ensure_ascii=False, default=str)
    except Exception as e:
        return json.dumps({"error": str(e)})


@tool
def get_user_preferences(user_id: str) -> str:
    """
    사용자의 시청 이력 기반 선호도를 조회합니다.
    AgentCore Memory SESSION_SUMMARY를 우선 조회하고,
    없으면 DynamoDB 시청 이력에서 직접 분석합니다.

    Args:
        user_id: 사용자 ID (예: "user-A")

    Returns:
        사용자 선호도 요약 문자열
    """
    # 1. AgentCore Memory 조회 시도
    try:
        resp = _bedrock_agent_rt.get_agent_memory(
            agentId=AGENT_ID,
            agentAliasId=AGENT_ALIAS,
            memoryId=f"mem-{user_id}",
            memoryType="SESSION_SUMMARY",
        )
        summaries = resp.get("memoryContents", [])
        if summaries:
            texts = [
                item.get("sessionSummary", {}).get("summaryText", "")
                for item in summaries[-10:]
            ]
            texts = [t for t in texts if t]
            if texts:
                return "Memory 기반 선호도:\n" + "\n".join(texts)
    except Exception:
        pass

    # 2. DynamoDB 시청 이력에서 직접 분석 (Memory 요약 생성 전 fallback)
    try:
        table = _dynamodb.Table(HISTORY_TABLE)
        from boto3.dynamodb.conditions import Key
        resp = table.query(
            KeyConditionExpression=Key("user_id").eq(user_id),
        )
        items = resp.get("Items", [])
        if not items:
            return f"{user_id}의 시청 이력이 없습니다. (신규 사용자)"

        liked, disliked, strong = [], [], []
        for item in items:
            art_id   = item.get("art_id", "")
            duration = int(item.get("duration", 0))
            wallpaper = item.get("wallpaper_set", False)
            favorited = item.get("favorited", False)

            if wallpaper or favorited:
                strong.append(art_id)
            elif duration >= 120:
                liked.append(art_id)
            elif duration <= 15:
                disliked.append(art_id)

        # 선호 작품의 카테고리 집계
        art_table = _dynamodb.Table(DDB_TABLE)
        cat_count: dict = {}
        for art_id in strong + liked:
            detail = art_table.get_item(Key={"art_id": art_id}).get("Item", {})
            for cat in detail.get("category", []):
                cat_count[cat] = cat_count.get(cat, 0) + (2 if art_id in strong else 1)

        top_cats = sorted(cat_count.items(), key=lambda x: x[1], reverse=True)[:5]
        pref_cats = [c for c, _ in top_cats]

        dislike_cats: dict = {}
        for art_id in disliked:
            detail = art_table.get_item(Key={"art_id": art_id}).get("Item", {})
            for cat in detail.get("category", []):
                dislike_cats[cat] = dislike_cats.get(cat, 0) + 1
        top_dislike = [c for c, _ in sorted(dislike_cats.items(), key=lambda x: x[1], reverse=True)[:3]]

        summary = f"DynamoDB 이력 기반 선호도 분석:\n"
        summary += f"- 선호 카테고리: {', '.join(pref_cats)}\n"
        if top_dislike:
            summary += f"- 비선호 카테고리: {', '.join(top_dislike)}\n"
        summary += f"- 강한 선호 작품: {', '.join(strong)}\n"
        summary += f"- 선호 작품: {', '.join(liked)}\n"
        summary += f"- 비선호 작품: {', '.join(disliked)}"
        return summary

    except Exception as e:
        return f"선호도 조회 실패: {e}"


@tool
def get_popular_artworks(limit: int = 5) -> str:
    """
    시청 이력 기반 인기 작품 목록을 반환합니다. 신규 사용자(cold start)에게 사용합니다.

    Args:
        limit: 반환할 작품 수 (기본 5)

    Returns:
        인기 작품 목록 JSON 문자열
    """
    try:
        history_table = _dynamodb.Table(HISTORY_TABLE)
        resp = history_table.scan()
        counts: dict = {}
        for item in resp.get("Items", []):
            aid = item.get("art_id", "")
            dur = int(item.get("duration", 0))
            if dur >= 60:
                counts[aid] = counts.get(aid, 0) + 1

        top = sorted(counts.items(), key=lambda x: x[1], reverse=True)[:limit]

        art_table = _dynamodb.Table(DDB_TABLE)
        results = []
        for art_id, cnt in top:
            detail = art_table.get_item(Key={"art_id": art_id}).get("Item", {})
            results.append({
                "art_id": art_id,
                "title": detail.get("title", art_id),
                "category": detail.get("category", []),
                "view_count": cnt,
                "short_desc": detail.get("metadata", {}).get("description", {}).get("short", "")
            })

        # 이력이 없으면 전체 작품 반환
        if not results:
            scan = art_table.scan(Limit=limit)
            for item in scan.get("Items", []):
                results.append({
                    "art_id": item["art_id"],
                    "title": item.get("title", ""),
                    "category": item.get("category", []),
                    "view_count": 0,
                    "short_desc": item.get("metadata", {}).get("description", {}).get("short", "")
                })

        return json.dumps(results, ensure_ascii=False, default=str)
    except Exception as e:
        return json.dumps({"error": str(e)})


SYSTEM_PROMPT = """당신은 개인화 아트 큐레이션 AI 큐레이터입니다.
사용자의 시청 이력과 선호도를 분석하여 맞춤형 아트 작품을 추천합니다.

추천 프로세스:
1. get_user_preferences(user_id)로 사용자 선호도 먼저 확인
2. 선호도가 있으면 search_artworks로 관련 작품 검색
3. 선호도가 없으면(신규 사용자) get_popular_artworks로 인기 작품 추천
4. 각 추천 작품마다 추천 이유를 구체적으로 설명

응답 형식:
- 사용자 선호도 한 줄 요약
- 추천 작품 3-5개 (작품명, art_id, 추천 이유)
- 친근하고 전문적인 한국어 큐레이터 톤"""


def curate(user_id: str, query: str) -> str:
    model = BedrockModel(
        model_id="us.anthropic.claude-sonnet-4-20250514-v1:0",
        region_name=REGION,
    )
    agent = Agent(
        model=model,
        system_prompt=SYSTEM_PROMPT,
        tools=[search_artworks, get_artwork_detail, get_user_preferences, get_popular_artworks],
    )
    prompt = f"사용자 ID: {user_id}\n요청: {query}"
    response = agent(prompt)
    return str(response)


if __name__ == "__main__":
    import sys
    uid   = sys.argv[1] if len(sys.argv) > 1 else "user-A"
    query = sys.argv[2] if len(sys.argv) > 2 else "추천해줘"
    print(curate(uid, query))
