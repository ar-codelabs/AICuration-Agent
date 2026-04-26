"""
FastAPI 서버 - 로컬 데모
GET  /          → 웹UI
GET  /health    → 상태 확인
GET  /arts      → 작품 목록
POST /viewing-history → 시청 이력 저장
POST /curate    → 개인화 추천 (Strands Agent)

실행: python3 art-curation-ai/backend/api/server.py
접속: http://localhost:8000
"""
import json, sys, os, base64
from pathlib import Path

ROOT = Path(__file__).parent.parent.parent
sys.path.insert(0, str(Path(__file__).parent.parent))

os.environ.setdefault("AWS_REGION",      "us-east-1")
os.environ.setdefault("DYNAMODB_TABLE",  "art-metadata")
os.environ.setdefault("HISTORY_TABLE",   "art-viewing-history")
os.environ.setdefault("AOSS_HOST",       "")
os.environ.setdefault("AGENT_ID",        "")
os.environ.setdefault("AGENT_ALIAS_ID",  "")

import boto3
from datetime import datetime
from fastapi import FastAPI, UploadFile, File
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel

app = FastAPI(title="Art Curation AI")
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)

dynamodb = boto3.resource("dynamodb", region_name="us-east-1")
session = boto3.Session(region_name="us-east-1")


# ── 요청 모델 ──────────────────────────────────────────────
class ViewingHistoryReq(BaseModel):
    user_id: str
    art_id: str
    title: str
    categories: list[str] = []
    duration: int
    wallpaper_set: bool = False
    favorited: bool = False


class CurationReq(BaseModel):
    user_id: str
    query: str = "추천해줘"


# ── 라우트 ─────────────────────────────────────────────────
app.mount("/images", StaticFiles(directory=str(ROOT / "sample_data" / "images")), name="images")

@app.get("/")
async def root():
    return FileResponse(str(ROOT / "frontend" / "index.html"))


@app.get("/app.js")
async def appjs():
    return FileResponse(str(ROOT / "frontend" / "app.js"))


@app.get("/health")
async def health():
    return {
        "status": "ok",
        "agent_id": os.environ["AGENT_ID"],
        "alias_id": os.environ["AGENT_ALIAS_ID"],
        "aoss_host": os.environ["AOSS_HOST"],
    }


@app.get("/arts")
async def list_arts():
    arts_path = ROOT / "sample_data" / "sample_arts.json"
    return JSONResponse(json.loads(arts_path.read_text(encoding="utf-8")))


@app.get("/images-list")
async def list_images():
    """images/ 폴더의 실제 이미지 파일 목록 반환 (F1 데모용 — jpg/png만, svg 제외)"""
    images_dir = ROOT / "sample_data" / "images"
    import time
    cache_bust = int(time.time())
    files = []
    for ext in ("*.jpg", "*.jpeg", "*.png"):
        for f in sorted(images_dir.glob(ext)):
            files.append({"id": f.stem, "filename": f.name, "url": f"/images/{f.name}?v={cache_bust}"})
    return JSONResponse(files)


VISION_MODELS = [
    {"id": "us.anthropic.claude-sonnet-4-20250514-v1:0", "name": "Claude Sonnet 4",   "provider": "Anthropic"},
    {"id": "us.amazon.nova-pro-v1:0",                    "name": "Amazon Nova Pro",    "provider": "Amazon"},
    {"id": "us.amazon.nova-lite-v1:0",                   "name": "Amazon Nova Lite",   "provider": "Amazon"},
]

EXTRACT_PROMPT = """이 아트/사진 이미지를 분석하여 아래 JSON 형식으로 메타데이터를 추출해주세요.
반드시 유효한 JSON만 응답하세요.

{
  "title_guess": "작품 제목 추정 (한국어)",
  "artist_guess": "작가 추정 또는 null",
  "visual": {
    "dominant_colors": ["#HEX1", "#HEX2", "#HEX3"],
    "color_tone": "warm|cool|neutral|bold|pastel|monochrome|neon",
    "brightness": "very_bright|bright|medium|low|very_low",
    "contrast": "very_high|high|medium|low|very_low",
    "composition": "rule_of_thirds|centered|symmetrical|diagonal|minimalist|dynamic|impressionist_blur"
  },
  "classification": {
    "style": "impressionism|post_impressionism|realism|abstract|pop_art|minimalism|photography|digital|expressionism",
    "subject": "landscape|portrait|abstract|cityscape|nature|family|fantasy|still_life|seascape",
    "technique": "oil_painting|watercolor|acrylic|photography|digital|mixed_media",
    "era": "19th_century|early_20th_century|mid_20th_century|contemporary",
    "movement": "impressionist|post_impressionist|expressionist|modernist|contemporary"
  },
  "mood": {
    "primary": "peaceful|energetic|romantic|mysterious|playful|melancholic|awe_inspiring|meditative|intense|joyful",
    "secondary": "nostalgic|bold|dreamy|adventurous|warm|intellectual|serene|turbulent",
    "energy": "very_high|high|medium_high|medium|medium_low|low|very_low"
  },
  "description": {
    "short": "30자 이내 한국어 설명",
    "detailed": "100자 이내 한국어 상세 설명",
    "tags": ["태그1", "태그2", "태그3", "태그4", "태그5"]
  }
}"""


def call_vision_model(model_id: str, img_b64: str) -> dict:
    """모델별 Vision API 호출"""
    bedrock_rt = boto3.client("bedrock-runtime", region_name="us-east-1")

    if "anthropic" in model_id:
        body = {
            "anthropic_version": "bedrock-2023-05-31",
            "max_tokens": 1500,
            "messages": [{"role": "user", "content": [
                {"type": "image", "source": {"type": "base64", "media_type": "image/jpeg", "data": img_b64}},
                {"type": "text", "text": EXTRACT_PROMPT}
            ]}]
        }
        resp = bedrock_rt.invoke_model(modelId=model_id, body=json.dumps(body))
        text = json.loads(resp["body"].read())["content"][0]["text"].strip()
    else:
        # Nova 계열
        body = {
            "messages": [{"role": "user", "content": [
                {"image": {"format": "jpeg", "source": {"bytes": img_b64}}},
                {"text": EXTRACT_PROMPT}
            ]}],
            "inferenceConfig": {"maxTokens": 1500}
        }
        resp = bedrock_rt.invoke_model(modelId=model_id, body=json.dumps(body))
        result = json.loads(resp["body"].read())
        text = result.get("output", {}).get("message", {}).get("content", [{}])[0].get("text", "").strip()

    # JSON 파싱
    if "```json" in text:
        text = text.split("```json")[1].split("```")[0].strip()
    elif "```" in text:
        text = text.split("```")[1].split("```")[0].strip()
    return json.loads(text)


@app.post("/upload-image")
async def upload_image(file: UploadFile = File(...)):
    """이미지 업로드 → images/ 폴더에 저장 → 갤러리에 즉시 반영"""
    allowed = {".jpg", ".jpeg", ".png", ".webp"}
    ext = Path(file.filename).suffix.lower()
    if ext not in allowed:
        return JSONResponse(status_code=400, content={"error": "jpg/png/webp만 지원합니다"})

    images_dir = ROOT / "sample_data" / "images"
    # 파일명 충돌 방지: upload-{stem}-{timestamp}
    from datetime import datetime
    stem = Path(file.filename).stem[:30].replace(" ", "_")
    art_id = f"upload-{stem}"
    save_path = images_dir / f"{art_id}{ext}"

    data = await file.read()
    save_path.write_bytes(data)

    return JSONResponse({
        "art_id":   art_id,
        "filename": save_path.name,
        "url":      f"/images/{save_path.name}",
        "size_kb":  len(data) // 1024,
    })


@app.post("/delete-image")
async def delete_image(request: dict):
    """이미지 삭제 → 파일 + DynamoDB + OpenSearch에서 제거"""
    image_id = request.get("image_id", "")
    if not image_id:
        return JSONResponse(status_code=400, content={"error": "image_id 필요"})

    images_dir = ROOT / "sample_data" / "images"
    deleted = []

    # 1. 이미지 파일 삭제
    for ext in (".jpg", ".jpeg", ".png", ".svg", ".webp"):
        p = images_dir / f"{image_id}{ext}"
        if p.exists():
            p.unlink()
            deleted.append(f"파일: {p.name}")

    # 2. DynamoDB 삭제
    try:
        table = dynamodb.Table("art-metadata")
        table.delete_item(Key={"art_id": image_id})
        deleted.append("DynamoDB")
    except Exception:
        pass

    # 3. OpenSearch 삭제
    try:
        from requests_aws4auth import AWS4Auth
        from opensearchpy import OpenSearch, RequestsHttpConnection
        creds = session.get_credentials().get_frozen_credentials()
        auth = AWS4Auth(creds.access_key, creds.secret_key, "us-east-1", "aoss",
                        session_token=creds.token)
        os_client = OpenSearch(
            hosts=[{"host": os.environ["AOSS_HOST"], "port": 443}],
            http_auth=auth, use_ssl=True, verify_certs=True,
            connection_class=RequestsHttpConnection, timeout=20,
        )
        # AOSS는 id로 직접 삭제 불가 → delete_by_query
        os_client.delete_by_query(index="art-metadata", body={
            "query": {"term": {"art_id": image_id}}
        })
        deleted.append("OpenSearch")
    except Exception:
        pass

    return JSONResponse({
        "image_id": image_id,
        "deleted": deleted,
        "message": f"{', '.join(deleted)} 에서 삭제됨" if deleted else "삭제할 항목 없음"
    })


@app.post("/extract-metadata")
async def extract_metadata(request: dict):
    """F1 데모: 이미지 → 3개 모델 메타데이터 추출"""
    image_id = request.get("image_id", "")
    images_dir = ROOT / "sample_data" / "images"

    # 파일 찾기
    img_path = None
    for ext in (".jpg", ".jpeg", ".png"):
        p = images_dir / f"{image_id}{ext}"
        if p.exists():
            img_path = p
            break
    if not img_path:
        return JSONResponse(status_code=404, content={"error": f"{image_id} 이미지 없음"})

    img_b64 = base64.standard_b64encode(img_path.read_bytes()).decode()
    results = []

    for model in VISION_MODELS:
        try:
            metadata = call_vision_model(model["id"], img_b64)
            results.append({
                "model_id":   model["id"],
                "model_name": model["name"],
                "provider":   model["provider"],
                "metadata":   metadata,
                "status":     "success"
            })
        except Exception as e:
            results.append({
                "model_id":   model["id"],
                "model_name": model["name"],
                "provider":   model["provider"],
                "error":      str(e),
                "status":     "error"
            })

    # 첫 번째 성공 모델의 메타데이터를 DynamoDB + OpenSearch에 저장
    first_success = next((r for r in results if r["status"] == "success"), None)
    if first_success:
        meta = first_success["metadata"]
        # DynamoDB 저장
        try:
            table = dynamodb.Table("art-metadata")
            table.put_item(Item={
                "art_id":       image_id,
                "title":        meta.get("title_guess", image_id),
                "artist":       meta.get("artist_guess"),
                "image_file":   img_path.name,
                "metadata":     meta,
                "category":     meta.get("description", {}).get("tags", []),
                "source":       "claude_vision_extracted",
                "extracted_at": datetime.now().isoformat(),
                "status":       "indexed",
            })
        except Exception as e:
            print(f"DynamoDB 저장 실패: {e}")

        # OpenSearch 저장 (임베딩 생성 + 인덱싱)
        try:
            bedrock_rt = boto3.client("bedrock-runtime", region_name="us-east-1")
            embed_text = " ".join(filter(None, [
                meta.get("title_guess", ""),
                meta.get("description", {}).get("detailed", ""),
                " ".join(meta.get("description", {}).get("tags", [])),
                meta.get("classification", {}).get("style", ""),
                meta.get("mood", {}).get("primary", ""),
            ]))
            embed_resp = bedrock_rt.invoke_model(
                modelId="amazon.titan-embed-text-v2:0",
                body=json.dumps({"inputText": embed_text[:8000]})
            )
            embedding = json.loads(embed_resp["body"].read())["embedding"]

            from requests_aws4auth import AWS4Auth
            from opensearchpy import OpenSearch, RequestsHttpConnection
            creds = session.get_credentials().get_frozen_credentials()
            auth = AWS4Auth(creds.access_key, creds.secret_key, "us-east-1", "aoss",
                            session_token=creds.token)
            os_client = OpenSearch(
                hosts=[{"host": os.environ["AOSS_HOST"], "port": 443}],
                http_auth=auth, use_ssl=True, verify_certs=True,
                connection_class=RequestsHttpConnection, timeout=20,
            )
            os_client.index(index="art-metadata", body={
                "art_id":     image_id,
                "title":      meta.get("title_guess", image_id),
                "artist":     meta.get("artist_guess"),
                "category":   meta.get("description", {}).get("tags", []),
                "metadata":   meta,
                "embedding":  embedding,
                "source":     "claude_vision_extracted",
                "indexed_at": datetime.now().isoformat(),
            })
        except Exception as e:
            print(f"OpenSearch 저장 실패: {e}")

    return JSONResponse({"image_id": image_id, "results": results})


@app.post("/viewing-history")
async def save_viewing_history(req: ViewingHistoryReq):
    if req.wallpaper_set or req.favorited:
        pref = "강한 선호"
    elif req.duration >= 120:
        pref = "선호"
    elif req.duration <= 15:
        pref = "비선호"
    else:
        pref = "중립"

    table = dynamodb.Table("art-viewing-history")
    table.put_item(Item={
        "user_id": req.user_id,
        "timestamp": datetime.now().isoformat() + f"-{req.art_id}",
        "art_id": req.art_id,
        "duration": req.duration,
        "wallpaper_set": req.wallpaper_set,
        "favorited": req.favorited,
    })
    return {"message": "저장 완료", "preference": pref}


@app.post("/curate")
async def curate(req: CurationReq):
    from agent.curation_agent import curate as agent_curate
    try:
        result = agent_curate(req.user_id, req.query)
        return {
            "user_id": req.user_id,
            "query": req.query,
            "recommendation": result,
            "timestamp": datetime.now().isoformat(),
        }
    except Exception as e:
        return JSONResponse(status_code=500, content={"error": str(e), "user_id": req.user_id})


# ── 아트 스토어 카테고리 매핑 ──────────────────────────────
ART_STORE_CATEGORIES = [
    "풍경", "추상적인", "역동적인", "현대적인", "팝아트", "인물화",
    "차분한", "자연친화적인", "클래식한", "봄에 어울리는", "여름을 담은",
    "겨울 분위기의", "사진 예술", "디지털 아트", "유화", "여행",
    "가족", "사랑을 다룬", "아이들을 위한", "내셔널 지오그래픽",
]


@app.post("/category-mapping")
async def category_mapping(request: dict):
    """Claude Vision 추출 메타데이터 → 아트 스토어 카테고리 자동 매핑"""
    metadata = request.get("metadata", {})
    if not metadata:
        return JSONResponse(status_code=400, content={"error": "metadata 필요"})

    bedrock_rt = boto3.client("bedrock-runtime", region_name="us-east-1")
    prompt = f"""아래 아트 작품 메타데이터를 분석하여, 다음 아트 스토어 카테고리 중 해당하는 것을 모두 선택해주세요.
반드시 JSON 배열만 응답하세요.

아트 스토어 카테고리 목록:
{json.dumps(ART_STORE_CATEGORIES, ensure_ascii=False)}

작품 메타데이터:
{json.dumps(metadata, ensure_ascii=False)}

응답 형식 (JSON 배열만):
["카테고리1", "카테고리2", ...]"""

    resp = bedrock_rt.invoke_model(
        modelId="us.anthropic.claude-sonnet-4-20250514-v1:0",
        body=json.dumps({
            "anthropic_version": "bedrock-2023-05-31",
            "max_tokens": 300,
            "messages": [{"role": "user", "content": prompt}]
        })
    )
    text = json.loads(resp["body"].read())["content"][0]["text"].strip()
    if "```" in text:
        text = text.split("```json")[-1].split("```")[0].strip() if "```json" in text else text.split("```")[1].split("```")[0].strip()
    categories = json.loads(text)
    return JSONResponse({"categories": categories, "all_categories": ART_STORE_CATEGORIES})


# ── Before/After 검색 비교 ─────────────────────────────────
@app.post("/search-compare")
async def search_compare(request: dict):
    """Before(제목만) vs After(메타데이터 포함) 검색 비교"""
    query = request.get("query", "")
    if not query:
        return JSONResponse(status_code=400, content={"error": "query 필요"})

    from requests_aws4auth import AWS4Auth
    from opensearchpy import OpenSearch, RequestsHttpConnection

    creds = session.get_credentials().get_frozen_credentials()
    auth = AWS4Auth(creds.access_key, creds.secret_key, "us-east-1", "aoss",
                    session_token=creds.token)
    os_client = OpenSearch(
        hosts=[{"host": os.environ["AOSS_HOST"], "port": 443}],
        http_auth=auth, use_ssl=True, verify_certs=True,
        connection_class=RequestsHttpConnection, timeout=20,
    )

    # Before: 제목만 검색 (기존 방식 — 한국어 부분 매칭 포함)
    before_resp = os_client.search(index="art-metadata", body={
        "size": 5,
        "query": {"query_string": {"query": f"*{query}*", "fields": ["title"], "default_operator": "AND"}}
    })
    before_results = []
    for hit in before_resp["hits"]["hits"]:
        src = hit["_source"]
        before_results.append({
            "art_id": src.get("art_id"),
            "title": src.get("title", src.get("art_id")),
            "score": round(hit["_score"], 3),
        })

    # After: 메타데이터 전체 검색 (AI 추출 후)
    after_resp = os_client.search(index="art-metadata", body={
        "size": 5,
        "query": {
            "multi_match": {
                "query": query,
                "fields": [
                    "title^3", "category^2", "artist^2",
                    "metadata.description.tags^2",
                    "metadata.description.detailed",
                    "metadata.description.short",
                    "metadata.classification.style",
                    "metadata.classification.subject",
                    "metadata.mood.primary"
                ]
            }
        }
    })
    after_results = []
    for hit in after_resp["hits"]["hits"]:
        src = hit["_source"]
        after_results.append({
            "art_id": src.get("art_id"),
            "title": src.get("title", src.get("art_id")),
            "score": round(hit["_score"], 3),
            "matched_fields": {
                "mood": src.get("metadata", {}).get("mood", {}).get("primary", ""),
                "style": src.get("metadata", {}).get("classification", {}).get("style", ""),
                "tags": src.get("metadata", {}).get("description", {}).get("tags", [])[:4],
            }
        })

    return JSONResponse({
        "query": query,
        "before": {"method": "제목만 검색 (기존)", "results": before_results},
        "after": {"method": "메타데이터 전체 검색 (AI 추출 후)", "results": after_results},
    })


if __name__ == "__main__":
    import uvicorn
    print("🎨 Art Curation AI 서버 시작")
    print("   http://localhost:8000")
    print("   http://localhost:8000/health")
    uvicorn.run(app, host="0.0.0.0", port=8000)
