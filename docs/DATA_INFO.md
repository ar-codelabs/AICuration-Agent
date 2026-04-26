# 📊 데이터 속성 정보

이 문서는 프로젝트에서 사용하는 모든 데이터의 스키마, 저장 위치, 생성 방법을 정의합니다.

---

## 1. 아트 작품 메타데이터

### 저장 위치
- **DynamoDB**: `art-metadata` (PK: `art_id`)
- **OpenSearch Serverless**: `art-metadata` 인덱스

### 소스 파일
- `sample_data/sample_arts.json` — 사전 정의 15개 작품
- Claude Vision 실시간 추출 — 반 고흐 6개 작품

### 스키마

```json
{
  "art_id": "vangogh-001",
  "title": "별이 빛나는 밤",
  "artist": "빈센트 반 고흐",
  "category": ["별", "밤하늘", "소용돌이", "사이프러스"],
  "image_file": "vangogh-001.jpg",
  "source": "claude_vision_extracted | predefined",
  "extracted_at": "2026-04-01T12:00:00",
  "status": "indexed",
  "metadata": {
    "visual": {
      "dominant_colors": ["#1B3A6B", "#F4D03F", "#2E4057"],
      "color_tone": "bold",
      "brightness": "low",
      "contrast": "very_high",
      "composition": "dynamic"
    },
    "classification": {
      "style": "post_impressionism",
      "subject": "landscape",
      "technique": "oil_painting",
      "era": "19th_century",
      "movement": "post_impressionist"
    },
    "mood": {
      "primary": "mysterious",
      "secondary": "turbulent",
      "energy": "high"
    },
    "description": {
      "short": "소용돌이치는 하늘과 밝은 별들이 있는 야경",
      "detailed": "소용돌이치는 밤하늘 아래 사이프러스 나무와 작은 마을이...",
      "tags": ["별", "밤하늘", "소용돌이", "사이프러스", "마을", "달"]
    },
    "title_guess": "별이 빛나는 밤",
    "artist_guess": "빈센트 반 고흐"
  }
}
```

### 메타데이터 추출 항목 상세

| 카테고리 | 필드 | 타입 | 설명 | 허용 값 |
|---------|------|------|------|--------|
| **visual** | dominant_colors | string[] | 주요 색상 HEX 3개 | `#RRGGBB` |
| | color_tone | string | 색감 톤 | warm, cool, neutral, bold, pastel, monochrome, neon |
| | brightness | string | 밝기 | very_bright, bright, medium, low, very_low |
| | contrast | string | 대비 | very_high, high, medium, low, very_low |
| | composition | string | 구도 | rule_of_thirds, centered, symmetrical, diagonal, minimalist, dynamic, impressionist_blur |
| **classification** | style | string | 화풍 | impressionism, post_impressionism, realism, abstract, pop_art, minimalism, photography, digital, expressionism |
| | subject | string | 주제 | landscape, portrait, abstract, cityscape, nature, family, fantasy, still_life, seascape |
| | technique | string | 기법 | oil_painting, watercolor, acrylic, photography, digital, mixed_media |
| | era | string | 시대 | 19th_century, early_20th_century, mid_20th_century, contemporary |
| | movement | string | 사조 | impressionist, post_impressionist, expressionist, modernist, contemporary |
| **mood** | primary | string | 주요 분위기 | peaceful, energetic, romantic, mysterious, playful, melancholic, awe_inspiring, meditative, intense, joyful |
| | secondary | string | 보조 분위기 | nostalgic, bold, dreamy, adventurous, warm, intellectual, serene, turbulent |
| | energy | string | 에너지 | very_high, high, medium_high, medium, medium_low, low, very_low |
| **description** | short | string | 한줄 설명 | 30자 이내 한국어 |
| | detailed | string | 상세 설명 | 100자 이내 한국어 |
| | tags | string[] | 태그 | 5-7개 한국어 키워드 |

### 아트 스토어 카테고리 매핑 (20개)

Claude가 추출한 메타데이터를 기반으로 아래 카테고리에 자동 매핑:

```
풍경, 추상적인, 역동적인, 현대적인, 팝아트, 인물화,
차분한, 자연친화적인, 클래식한, 봄에 어울리는, 여름을 담은,
겨울 분위기의, 사진 예술, 디지털 아트, 유화, 여행,
가족, 사랑을 다룬, 아이들을 위한, 내셔널 지오그래픽
```

---

## 2. 시청 이력 데이터

### 저장 위치
- **DynamoDB**: `art-viewing-history` (PK: `user_id`, SK: `timestamp`)
- **AgentCore Memory**: `mem-{user_id}` (SESSION_SUMMARY)

### 소스 파일
- `sample_data/dummy_viewing_logs.json`

### 스키마

```json
{
  "user_id": "user-A",
  "timestamp": "2026-04-01T12:00:00-art-001",
  "art_id": "art-001",
  "duration": 245,
  "wallpaper_set": true,
  "favorited": false
}
```

### 필드 상세

| 필드 | 타입 | 설명 | 선호도 판단 |
|------|------|------|------------|
| user_id | string | 사용자 ID | — |
| timestamp | string | 감상 시각 (ISO 8601) | — |
| art_id | string | 작품 ID | — |
| duration | number | 체류 시간 (초) | ≥120초 → 선호, ≤15초 → 비선호 |
| wallpaper_set | boolean | 배경화면 설정 여부 | true → 강한 선호 (가중치 2배) |
| favorited | boolean | 즐겨찾기 여부 | true → 강한 선호 (가중치 2배) |

### 사용자별 데이터 요약

| 사용자 | 이벤트 수 | 강한 선호 | 선호 | 비선호 | 프로필 |
|--------|:--------:|:--------:|:----:|:-----:|--------|
| user-A | 8 | 2 (배경화면) | 3 | 3 | 클래식 풍경 |
| user-B | 8 | 2 (즐겨찾기) | 3 | 3 | 현대/역동적 |
| user-C | 8 | 1 (배경화면) | 4 | 3 | 여행/사진 |
| user-D | 8 | 2 (즐겨찾기) | 3 | 3 | 가족/힐링 |
| user-E | 0 | — | — | — | 신규 (cold start) |

---

## 3. OpenSearch 인덱스 매핑

### 인덱스: `art-metadata`

```json
{
  "settings": { "index": { "knn": true } },
  "mappings": {
    "properties": {
      "art_id":    { "type": "keyword" },
      "title":     { "type": "text" },
      "artist":    { "type": "text" },
      "category":  { "type": "keyword" },
      "embedding": {
        "type": "knn_vector",
        "dimension": 1024,
        "method": { "name": "hnsw", "space_type": "cosinesimil", "engine": "faiss" }
      },
      "metadata": {
        "properties": {
          "description": {
            "properties": {
              "short":    { "type": "text" },
              "detailed": { "type": "text" },
              "tags":     { "type": "keyword" }
            }
          },
          "classification": {
            "properties": {
              "style":     { "type": "keyword" },
              "subject":   { "type": "keyword" },
              "technique": { "type": "keyword" },
              "era":       { "type": "keyword" },
              "movement":  { "type": "keyword" }
            }
          },
          "mood": {
            "properties": {
              "primary":   { "type": "keyword" },
              "secondary": { "type": "keyword" },
              "energy":    { "type": "keyword" }
            }
          },
          "visual": {
            "properties": {
              "color_tone": { "type": "keyword" },
              "brightness": { "type": "keyword" },
              "contrast":   { "type": "keyword" }
            }
          }
        }
      }
    }
  }
}
```

### 검색 방식

| 방식 | 필드 | 용도 |
|------|------|------|
| 키워드 검색 (multi_match) | title, category, artist, metadata.description.tags, metadata.mood.primary, metadata.classification.style | Before/After 비교, Agent search_artworks Tool |
| 벡터 검색 (kNN) | embedding (1024차원) | 의미 기반 유사 작품 검색 (확장용) |

---

## 4. AgentCore Memory

### 구조

| 항목 | 값 |
|------|-----|
| Memory ID | `mem-{user_id}` (예: mem-user-A) |
| Memory Type | SESSION_SUMMARY |
| 저장 방식 | invoke_agent + memoryId 파라미터 |
| 조회 방식 | get_agent_memory API |
| Fallback | DynamoDB art-viewing-history 직접 분석 |

### 이벤트 형식 (Memory에 적재되는 텍스트)

```
user-A가 '프로방스의 오후'(풍경, 유화, 클래식한, 봄에 어울리는) 작품을
245초 시청. 배경화면설정: True. 즐겨찾기: False. 선호도: 강한 선호
```

---

## 5. 데이터 흐름 요약

```
[이미지 파일]
  → Claude Vision (프롬프트 기반 JSON 추출)
  → DynamoDB art-metadata + OpenSearch art-metadata (벡터 포함)

[시청 이력 JSON]
  → DynamoDB art-viewing-history
  → AgentCore Memory (invoke_agent → SESSION_SUMMARY)

[추천 요청]
  → Strands Agent
    → get_user_preferences: Memory 조회 → DynamoDB fallback
    → search_artworks: OpenSearch multi_match
    → get_popular_artworks: DynamoDB scan (cold start)
  → 개인화 추천 응답
```
