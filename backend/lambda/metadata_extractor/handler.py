"""
F1. 메타데이터 추출 파이프라인
S3 업로드 트리거 → Bedrock Claude Vision → DynamoDB + OpenSearch
"""
import json
import boto3
import base64
import os
import urllib.parse
from datetime import datetime

bedrock = boto3.client("bedrock-runtime", region_name=os.environ.get("AWS_REGION", "us-east-1"))
dynamodb = boto3.resource("dynamodb")
s3 = boto3.client("s3")

TABLE_NAME = os.environ["DYNAMODB_TABLE"]
OPENSEARCH_ENDPOINT = os.environ["OPENSEARCH_ENDPOINT"]
EMBEDDING_MODEL_ID = "amazon.titan-embed-image-v1"
VISION_MODEL_ID = "anthropic.claude-3-5-sonnet-20241022-v2:0"

EXTRACTION_PROMPT = """이 아트 이미지를 분석하여 다음 JSON 형식으로 메타데이터를 추출해주세요.
반드시 유효한 JSON만 응답하세요.

{
  "visual": {
    "dominant_colors": ["#HEX1", "#HEX2", "#HEX3"],
    "color_tone": "warm|cool|neutral|bold|pastel|monochrome",
    "brightness": "very_bright|bright|medium|low|very_low",
    "contrast": "very_high|high|medium|low|very_low",
    "composition": "rule_of_thirds|centered|symmetrical|diagonal|minimalist|dynamic"
  },
  "classification": {
    "style": "impressionism|realism|abstract|pop_art|minimalism|photography|digital|illustration",
    "subject": "landscape|portrait|abstract|cityscape|nature|family|fantasy",
    "technique": "oil_painting|watercolor|acrylic|photography|digital|mixed_media",
    "era": "19th_century|20th_century|contemporary",
    "movement": "impressionist|expressionist|modernist|contemporary|documentary"
  },
  "mood": {
    "primary": "peaceful|energetic|romantic|mysterious|playful|melancholic|awe_inspiring|meditative",
    "secondary": "nostalgic|bold|dreamy|adventurous|warm|intellectual|serene",
    "energy": "very_high|high|medium_high|medium|medium_low|low|very_low"
  },
  "description": {
    "short": "30자 이내 한국어 설명",
    "detailed": "100자 이내 한국어 상세 설명",
    "tags": ["태그1", "태그2", "태그3", "태그4", "태그5"]
  }
}"""


def extract_metadata_with_vision(image_bytes: bytes) -> dict:
    """Bedrock Claude Vision으로 이미지 메타데이터 추출"""
    image_b64 = base64.standard_b64encode(image_bytes).decode("utf-8")

    response = bedrock.invoke_model(
        modelId=VISION_MODEL_ID,
        body=json.dumps({
            "anthropic_version": "bedrock-2023-05-31",
            "max_tokens": 1024,
            "messages": [{
                "role": "user",
                "content": [
                    {"type": "image", "source": {"type": "base64", "media_type": "image/jpeg", "data": image_b64}},
                    {"type": "text", "text": EXTRACTION_PROMPT}
                ]
            }]
        })
    )

    result = json.loads(response["body"].read())
    text = result["content"][0]["text"]

    # JSON 파싱 (마크다운 코드블록 제거)
    if "```json" in text:
        text = text.split("```json")[1].split("```")[0]
    elif "```" in text:
        text = text.split("```")[1].split("```")[0]

    return json.loads(text.strip())


def generate_embedding(metadata: dict) -> list:
    """Bedrock Titan Embedding으로 벡터 생성"""
    text_for_embedding = " ".join([
        metadata.get("description", {}).get("detailed", ""),
        " ".join(metadata.get("description", {}).get("tags", [])),
        metadata.get("classification", {}).get("style", ""),
        metadata.get("classification", {}).get("subject", ""),
        metadata.get("mood", {}).get("primary", ""),
    ])

    response = bedrock.invoke_model(
        modelId=EMBEDDING_MODEL_ID,
        body=json.dumps({"inputText": text_for_embedding})
    )

    result = json.loads(response["body"].read())
    return result["embedding"]


def save_to_dynamodb(art_id: str, s3_key: str, metadata: dict):
    """DynamoDB에 메타데이터 저장"""
    table = dynamodb.Table(TABLE_NAME)
    table.put_item(Item={
        "art_id": art_id,
        "s3_key": s3_key,
        "metadata": metadata,
        "extracted_at": datetime.utcnow().isoformat(),
        "status": "indexed"
    })


def index_to_opensearch(art_id: str, metadata: dict, embedding: list):
    """OpenSearch Serverless에 벡터 인덱싱"""
    import urllib.request

    doc = {
        "art_id": art_id,
        "metadata": metadata,
        "embedding": embedding,
        "indexed_at": datetime.utcnow().isoformat()
    }

    # AOSS는 SigV4 서명 필요 - boto3 requests-aws4auth 사용
    from opensearchpy import OpenSearch, RequestsHttpConnection
    from requests_aws4auth import AWS4Auth

    session = boto3.Session()
    credentials = session.get_credentials()
    region = os.environ.get("AWS_REGION", "us-east-1")
    awsauth = AWS4Auth(credentials.access_key, credentials.secret_key, region, "aoss",
                       session_token=credentials.token)

    client = OpenSearch(
        hosts=[{"host": OPENSEARCH_ENDPOINT.replace("https://", ""), "port": 443}],
        http_auth=awsauth,
        use_ssl=True,
        verify_certs=True,
        connection_class=RequestsHttpConnection
    )

    client.index(index="art-metadata", id=art_id, body=doc)


def lambda_handler(event, context):
    """S3 트리거 핸들러"""
    for record in event.get("Records", []):
        bucket = record["s3"]["bucket"]["name"]
        key = urllib.parse.unquote_plus(record["s3"]["object"]["key"])

        # art_id는 파일명에서 추출 (예: arts/art-001.jpg → art-001)
        art_id = key.split("/")[-1].rsplit(".", 1)[0]

        print(f"Processing: {art_id} from s3://{bucket}/{key}")

        # S3에서 이미지 다운로드
        obj = s3.get_object(Bucket=bucket, Key=key)
        image_bytes = obj["Body"].read()

        # 메타데이터 추출
        metadata = extract_metadata_with_vision(image_bytes)
        print(f"Extracted metadata for {art_id}: {json.dumps(metadata, ensure_ascii=False)}")

        # 벡터 생성
        embedding = generate_embedding(metadata)

        # 저장
        save_to_dynamodb(art_id, key, metadata)
        index_to_opensearch(art_id, metadata, embedding)

        print(f"Successfully processed {art_id}")

    return {"statusCode": 200, "body": "OK"}
