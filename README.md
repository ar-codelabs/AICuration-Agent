# 🎨 Art Curation AI

시청 이력 기반 개인화 아트 큐레이션 AI 시스템
Samsung TV Art Store × AWS Bedrock

---

## 아키텍처

```
┌─────────────────────────────────────────────────────────────────┐
│  F1. 메타데이터 추출 파이프라인                                    │
│                                                                 │
│  🖼️ 아트 이미지                                                  │
│    └→ Bedrock Claude Vision (프롬프트 기반 속성 추출)              │
│         ├→ DynamoDB (art-metadata) — 메타데이터 저장              │
│         ├→ Titan Embed Text v2 → OpenSearch Serverless — 벡터 인덱싱│
│         └→ 아트 스토어 카테고리 자동 매핑 (20개 카테고리)           │
│                                                                 │
│  추출 항목: visual(색상,밝기,구도) / classification(스타일,기법,시대)│
│            mood(분위기,에너지) / description(태그,설명)            │
└─────────────────────────────────────────────────────────────────┘

┌─────────────────────────────────────────────────────────────────┐
│  F2. 개인화 큐레이션                                              │
│                                                                 │
│  📺 시청 이력 (체류시간, 배경화면, 즐겨찾기)                       │
│    ├→ DynamoDB (art-viewing-history) — 이력 저장                 │
│    └→ AgentCore Memory — 장기 선호도 학습                        │
│                                                                 │
│  🤖 Strands Agent (Claude Sonnet 4)                              │
│    ├─ Tool: get_user_preferences (Memory → DynamoDB fallback)    │
│    ├─ Tool: search_artworks (OpenSearch 키워드/벡터)              │
│    ├─ Tool: get_popular_artworks (cold start)                    │
│    └─ Tool: get_artwork_detail (DynamoDB)                        │
└─────────────────────────────────────────────────────────────────┘

┌─────────────────────────────────────────────────────────────────┐
│  검색 Before/After                                               │
│  Before: 제목만 검색 → "차분한" 0건                               │
│  After:  메타데이터 전체 검색 → "차분한" 5건                       │
└─────────────────────────────────────────────────────────────────┘
```

## 데모 웹UI (3탭)

| 탭 | 기능 |
|---|---|
| F1. 메타데이터 추출 | 이미지 클릭 → Claude Vision 3개 모델 분석 → 카테고리 매핑 |
| 검색 Before/After | 제목만 vs 메타데이터 전체 검색 비교 |
| F2. 개인화 큐레이션 | 사용자별 시청 이력 기반 맞춤 추천 (Strands Agent) |

---

## 사전 준비

### AWS 리소스 (직접 생성 필요)

| 리소스 | 용도 |
|--------|------|
| DynamoDB `art-metadata` | 작품 메타데이터 (PK: art_id) |
| DynamoDB `art-viewing-history` | 시청 이력 (PK: user_id, SK: timestamp) |
| OpenSearch Serverless 컬렉션 | 벡터 검색 인덱스 (VECTORSEARCH 타입) |
| Bedrock Agent + Memory | 개인화 에이전트 (SESSION_SUMMARY 활성화) |
| Bedrock 모델 액세스 | Claude Sonnet 4, Titan Embed Text v2 |

### 환경 변수

`.env.example`을 복사해서 `.env` 파일을 만들고 값을 채워주세요:

```bash
cp .env.example .env
# .env 파일을 열어서 실제 값 입력
```

또는 직접 환경 변수를 설정:

```bash
export AWS_REGION=us-east-1
export DYNAMODB_TABLE=art-metadata
export HISTORY_TABLE=art-viewing-history
export AOSS_HOST=<your-opensearch-endpoint>.us-east-1.aoss.amazonaws.com
export AGENT_ID=<your-bedrock-agent-id>
export AGENT_ALIAS_ID=<your-agent-alias-id>
```

> ⚠️ `.env` 파일은 `.gitignore`에 포함되어 있어 git에 올라가지 않습니다.

---

## 설치

```bash
pip3 install strands-agents strands-agents-tools opensearch-py \
  requests-aws4auth fastapi uvicorn boto3 --break-system-packages
```

---

## 데이터셋 생성 & 적재

### Step 1: 반 고흐 이미지 다운로드

```bash
python3 art-curation-ai/backend/batch/generate_art_images.py
```
또는 vggallery.com에서 직접 다운로드하여 `sample_data/images/`에 저장

### Step 2: 기존 15개 작품 → DynamoDB + OpenSearch 적재

```bash
python3 art-curation-ai/backend/batch/setup_and_load.py
```
- `sample_arts.json`의 사전 정의 메타데이터를 DynamoDB에 저장
- Titan Embed로 벡터 생성 → OpenSearch에 인덱싱

### Step 3: 반 고흐 이미지 → Claude Vision 추출 → 저장

```bash
python3 art-curation-ai/backend/batch/extract_and_index.py --vangogh
```
- 실제 이미지를 Claude Vision이 분석하여 메타데이터 자동 추출
- DynamoDB + OpenSearch에 저장

### Step 4: 시청 이력 → AgentCore Memory 적재

```bash
python3 art-curation-ai/backend/batch/load_memory.py
```
- `dummy_viewing_logs.json`의 5명 사용자 시청 이력을 적재
- DynamoDB + AgentCore Memory 동시 저장

---

## 실행

```bash
python3 art-curation-ai/backend/api/server.py
# → http://localhost:8000
```

---

## 데이터셋 현황

> 📊 데이터 스키마 상세: [docs/DATA_INFO.md](docs/DATA_INFO.md)
>
> ⚠️ **아래 데이터는 모두 PoC 데모용 샘플 데이터입니다.**
> 실제 삼성 아트 스토어 작품이 아닌, 공개 도메인 이미지(반 고흐)와 가상의 시청 이력으로 구성되어 있습니다.

### 작품 데이터 (sample_arts.json + Claude Vision 추출)

| 구분 | 개수 | 소스 |
|------|:---:|------|
| 기존 아트 작품 | 15개 | 사전 정의 메타데이터 (sample_arts.json) |
| 반 고흐 작품 | 6개 | Claude Vision 실제 추출 (vangogh-001~006.jpg) |
| **합계** | **21개** | DynamoDB + OpenSearch 저장 |

### 반 고흐 작품 목록

| ID | 작품명 | Claude Vision 추출 결과 |
|---|---|---|
| vangogh-001 | 별이 빛나는 밤 | style: post_impressionism, mood: mysterious |
| vangogh-002 | 해바라기 | style: post_impressionism, mood: joyful |
| vangogh-003 | 아를의 침실 | style: post_impressionism, mood: peaceful |
| vangogh-004 | 자화상 | style: post_impressionism, mood: melancholic |
| vangogh-005 | 까마귀가 있는 밀밭 | style: impressionism, mood: melancholic |
| vangogh-006 | 꽃병의 장미들 | style: post_impressionism, mood: joyful |

### 사용자 시청 이력 (dummy_viewing_logs.json)

| 사용자 | 프로필 | 선호 | 비선호 |
|--------|--------|------|--------|
| user-A | 클래식 풍경 | 풍경, 유화, 클래식 | 추상, 팝아트 |
| user-B | 현대/역동적 | 역동적, 현대, 추상 | 차분한, 풍경 |
| user-C | 여행/사진 | 여행, 사진, 다큐 | 디지털, 추상 |
| user-D | 가족/힐링 | 가족, 차분한, 봄 | 역동적, 현대 |
| user-E | 신규 (cold start) | — | — |

### 수집 데이터 항목

| 항목 | 설명 | 선호도 판단 |
|------|------|------------|
| duration | 체류 시간 (초) | ≥120초 선호, ≤15초 비선호 |
| wallpaper_set | 배경화면 설정 여부 | 강한 선호 |
| favorited | 즐겨찾기 여부 | 강한 선호 |

---

## AWS 서비스 구성

| 서비스 | 용도 |
|--------|------|
| Bedrock Claude Sonnet 4 | 이미지 메타데이터 추출 (Vision) + 큐레이션 에이전트 |
| Bedrock Titan Embed Text v2 | 1024차원 벡터 임베딩 |
| OpenSearch Serverless | 벡터 검색 + 키워드 검색 인덱스 |
| DynamoDB | 메타데이터 저장 + 시청 이력 저장 |
| AgentCore Memory | 사용자 선호도 장기 기억 (SESSION_SUMMARY) |
| Strands SDK | AI 에이전트 프레임워크 (4개 Tool) |

---

## 프로젝트 구조

```
art-curation-ai/
├── sample_data/
│   ├── sample_arts.json            # 15개 아트 작품 메타데이터
│   ├── dummy_viewing_logs.json     # 5명 사용자 시청 이력
│   └── images/                     # 반 고흐 jpg + SVG 플레이스홀더
├── backend/
│   ├── agent/
│   │   └── curation_agent.py       # Strands Agent + 4개 Tool
│   ├── api/
│   │   └── server.py               # FastAPI 서버 (3탭 UI + API)
│   ├── batch/
│   │   ├── setup_and_load.py       # 작품 데이터 DynamoDB+OpenSearch 적재
│   │   ├── extract_and_index.py    # 이미지 → Claude Vision → 저장
│   │   ├── load_memory.py          # 시청 이력 → AgentCore Memory 적재
│   │   └── generate_art_images.py  # SVG 플레이스홀더 생성
│   └── lambda/                     # (프로덕션용) Lambda 핸들러
├── frontend/
│   ├── index.html                  # 데모 웹UI (3탭)
│   └── app.js                      # UI 로직
├── infrastructure/
│   └── stack.py                    # CDK 스택
├── presentation/                   # 발표 자료
│   ├── slides.md
│   ├── architecture.mmd
│   └── *.md (스크립트)
├── .gitignore
├── requirements.txt
└── README.md
```
