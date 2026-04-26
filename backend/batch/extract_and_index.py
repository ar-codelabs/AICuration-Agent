"""
실제 이미지 파일 → Claude Vision 메타데이터 추출 → DynamoDB + OpenSearch 저장
고객 요구사항 F1: 메타데이터 추출 파이프라인 (로컬 이미지 버전)

Usage:
  # 특정 이미지 파일 처리
  python3 art-curation-ai/backend/batch/extract_and_index.py --file sample_data/images/vangogh-001.jpg

  # images/ 폴더 전체 처리
  python3 art-curation-ai/backend/batch/extract_and_index.py --all

  # 반 고흐 5개만
  python3 art-curation-ai/backend/batch/extract_and_index.py --vangogh
"""
import json, boto3, base64, time, argparse, os
from pathlib import Path
from datetime import datetime, timezone
from requests_aws4auth import AWS4Auth
from opensearchpy import OpenSearch, RequestsHttpConnection

REGION        = "us-east-1"
AOSS_HOST     = os.environ.get("AOSS_HOST", "")
DDB_TABLE     = "art-metadata"
INDEX_NAME    = "art-metadata"
VISION_MODEL  = "us.anthropic.claude-sonnet-4-20250514-v1:0"
EMBED_MODEL   = "amazon.titan-embed-text-v2:0"
IMAGES_DIR    = Path(__file__).parent.parent.parent / "sample_data" / "images"

session   = boto3.Session(region_name=REGION)
bedrock   = boto3.client("bedrock-runtime", region_name=REGION)
dynamodb  = boto3.resource("dynamodb", region_name=REGION)

EXTRACTION_PROMPT = """이 아트/사진 이미지를 분석하여 아래 JSON 형식으로 메타데이터를 추출해주세요.
반드시 유효한 JSON만 응답하세요. 설명 텍스트 없이 JSON만.

{
  "title_guess": "작품 제목 추정 (알 수 없으면 이미지 내용 기반으로 한국어로)",
  "artist_guess": "작가 추정 (알 수 없으면 null)",
  "visual": {
    "dominant_colors": ["#HEX1", "#HEX2", "#HEX3"],
    "color_tone": "warm|cool|neutral|bold|pastel|monochrome|neon",
    "brightness": "very_bright|bright|medium|low|very_low",
    "contrast": "very_high|high|medium|low|very_low",
    "composition": "rule_of_thirds|centered|symmetrical|diagonal|minimalist|dynamic|impressionist_blur"
  },
  "classification": {
    "style": "impressionism|realism|abstract|pop_art|minimalism|photography|digital|illustration|expressionism",
    "subject": "landscape|portrait|abstract|cityscape|nature|family|fantasy|still_life|seascape",
    "technique": "oil_painting|watercolor|acrylic|photography|digital|mixed_media|pastel",
    "era": "19th_century|early_20th_century|mid_20th_century|contemporary",
    "movement": "impressionist|post_impressionist|expressionist|modernist|contemporary|documentary"
  },
  "mood": {
    "primary": "peaceful|energetic|romantic|mysterious|playful|melancholic|awe_inspiring|meditative|intense|joyful",
    "secondary": "nostalgic|bold|dreamy|adventurous|warm|intellectual|serene|turbulent",
    "energy": "very_high|high|medium_high|medium|medium_low|low|very_low"
  },
  "description": {
    "short": "30자 이내 한국어 설명",
    "detailed": "100자 이내 한국어 상세 설명",
    "tags": ["태그1", "태그2", "태그3", "태그4", "태그5", "태그6", "태그7"]
  }
}"""


def extract_metadata(image_path: Path) -> dict:
    """Claude Vision으로 이미지 메타데이터 추출"""
    img_bytes = image_path.read_bytes()
    img_b64   = base64.standard_b64encode(img_bytes).decode()

    # 확장자로 미디어 타입 결정
    ext = image_path.suffix.lower()
    media_type = {"jpg": "image/jpeg", ".jpg": "image/jpeg",
                  ".jpeg": "image/jpeg", ".png": "image/png",
                  ".webp": "image/webp"}.get(ext, "image/jpeg")

    resp = bedrock.invoke_model(
        modelId=VISION_MODEL,
        body=json.dumps({
            "anthropic_version": "bedrock-2023-05-31",
            "max_tokens": 1500,
            "messages": [{
                "role": "user",
                "content": [
                    {
                        "type": "image",
                        "source": {"type": "base64", "media_type": media_type, "data": img_b64}
                    },
                    {"type": "text", "text": EXTRACTION_PROMPT}
                ]
            }]
        })
    )

    result = json.loads(resp["body"].read())
    text   = result["content"][0]["text"].strip()

    # 마크다운 코드블록 제거
    if "```json" in text:
        text = text.split("```json")[1].split("```")[0].strip()
    elif "```" in text:
        text = text.split("```")[1].split("```")[0].strip()

    return json.loads(text)


def generate_embedding(metadata: dict) -> list:
    """Titan Embed로 벡터 생성"""
    text = " ".join(filter(None, [
        metadata.get("description", {}).get("detailed", ""),
        " ".join(metadata.get("description", {}).get("tags", [])),
        metadata.get("classification", {}).get("style", ""),
        metadata.get("classification", {}).get("subject", ""),
        metadata.get("mood", {}).get("primary", ""),
        metadata.get("title_guess", ""),
    ]))
    resp = bedrock.invoke_model(
        modelId=EMBED_MODEL,
        body=json.dumps({"inputText": text[:8000]})
    )
    return json.loads(resp["body"].read())["embedding"]


def get_os_client():
    creds = session.get_credentials().get_frozen_credentials()
    auth  = AWS4Auth(creds.access_key, creds.secret_key, REGION, "aoss",
                     session_token=creds.token)
    return OpenSearch(
        hosts=[{"host": AOSS_HOST, "port": 443}],
        http_auth=auth, use_ssl=True, verify_certs=True,
        connection_class=RequestsHttpConnection, timeout=20,
    )


def save_to_dynamodb(art_id: str, image_path: Path, metadata: dict):
    table = dynamodb.Table(DDB_TABLE)
    table.put_item(Item={
        "art_id":       art_id,
        "title":        metadata.get("title_guess", art_id),
        "artist":       metadata.get("artist_guess"),
        "image_file":   image_path.name,
        "metadata":     metadata,
        "source":       "claude_vision_extracted",
        "extracted_at": datetime.now(timezone.utc).isoformat(),
        "status":       "indexed",
    })


def index_to_opensearch(art_id: str, metadata: dict, embedding: list, os_client):
    os_client.index(index=INDEX_NAME, body={
        "art_id":     art_id,
        "title":      metadata.get("title_guess", art_id),
        "artist":     metadata.get("artist_guess"),
        "category":   metadata.get("description", {}).get("tags", []),
        "metadata":   metadata,
        "embedding":  embedding,
        "source":     "claude_vision_extracted",
        "indexed_at": datetime.now(timezone.utc).isoformat(),
    })


def process_image(image_path: Path, art_id: str = None):
    """이미지 1개 처리: Vision 추출 → DynamoDB → OpenSearch"""
    if art_id is None:
        art_id = image_path.stem  # 파일명을 art_id로 사용

    print(f"\n{'='*55}")
    print(f"처리 중: {image_path.name} → {art_id}")
    print(f"{'='*55}")

    # 1. Claude Vision 메타데이터 추출
    print("  [1/3] Claude Vision 분석 중...")
    metadata = extract_metadata(image_path)
    print(f"  ✓ 제목 추정: {metadata.get('title_guess')}")
    print(f"  ✓ 작가 추정: {metadata.get('artist_guess')}")
    print(f"  ✓ 스타일: {metadata.get('classification', {}).get('style')}")
    print(f"  ✓ 분위기: {metadata.get('mood', {}).get('primary')}")
    print(f"  ✓ 태그: {', '.join(metadata.get('description', {}).get('tags', []))}")
    print(f"  ✓ 설명: {metadata.get('description', {}).get('short')}")

    # 2. Titan Embed 벡터 생성
    print("  [2/3] Titan Embed 벡터 생성 중...")
    embedding = generate_embedding(metadata)
    print(f"  ✓ 벡터 차원: {len(embedding)}")

    # 3. DynamoDB + OpenSearch 저장
    print("  [3/3] DynamoDB + OpenSearch 저장 중...")
    save_to_dynamodb(art_id, image_path, metadata)
    os_client = get_os_client()
    index_to_opensearch(art_id, metadata, embedding, os_client)
    print(f"  ✓ 저장 완료: {art_id}")

    return metadata


VANGOGH_FILES = [
    ("vangogh-001", "별이 빛나는 밤"),
    ("vangogh-002", "해바라기"),
    ("vangogh-003", "아를의 침실"),
    ("vangogh-004", "자화상"),
    ("vangogh-005", "까마귀가 있는 밀밭"),
]


def main():
    parser = argparse.ArgumentParser(description="이미지 → Claude Vision → DynamoDB + OpenSearch")
    parser.add_argument("--file",    help="처리할 이미지 파일 경로")
    parser.add_argument("--art-id",  help="art_id 지정 (--file과 함께 사용)")
    parser.add_argument("--all",     action="store_true", help="images/ 폴더 전체 처리")
    parser.add_argument("--vangogh", action="store_true", help="반 고흐 5개만 처리")
    args = parser.parse_args()

    if args.file:
        path = Path(args.file)
        process_image(path, args.art_id or path.stem)

    elif args.vangogh:
        print("🎨 반 고흐 5개 작품 메타데이터 추출 시작")
        results = []
        for art_id, title_hint in VANGOGH_FILES:
            img_path = IMAGES_DIR / f"{art_id}.jpg"
            if not img_path.exists():
                print(f"  ✗ {img_path} 없음 — 건너뜀")
                continue
            meta = process_image(img_path, art_id)
            results.append({"art_id": art_id, "title_hint": title_hint, "extracted": meta})
            time.sleep(1)

        print(f"\n{'='*55}")
        print(f"✅ 반 고흐 {len(results)}개 추출 완료")
        print(f"{'='*55}")

        # 결과 요약 출력
        print("\n[추출 결과 요약]")
        for r in results:
            m = r["extracted"]
            print(f"  {r['art_id']}: {m.get('title_guess')} | "
                  f"{m.get('classification',{}).get('style')} | "
                  f"{m.get('mood',{}).get('primary')} | "
                  f"태그: {', '.join(m.get('description',{}).get('tags',[])[:4])}")

    elif args.all:
        images = list(IMAGES_DIR.glob("*.jpg")) + list(IMAGES_DIR.glob("*.png"))
        print(f"🎨 {len(images)}개 이미지 전체 처리 시작")
        for img_path in sorted(images):
            process_image(img_path)
            time.sleep(1)
    else:
        parser.print_help()


if __name__ == "__main__":
    main()
