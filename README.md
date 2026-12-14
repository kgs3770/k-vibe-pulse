# K-Vibe Pulse — K-콘텐츠 글로벌 반응 분석 대시보드

X·Reddit 등 글로벌 소셜 플랫폼에서 수집한 해외 반응 멘션을 작품별로
분석해, 영화·드라마/웹툰/웹소설 카테고리별 랭킹과 감정 분포, 국가별
버즈량, 캐릭터 선호도, 회차별 반응 변곡점을 보여주는 백엔드 API와
대시보드입니다.

> ⚠️ 대시보드에 표시되는 데이터는 **샘플 데이터**입니다. 실제 X/Reddit
> 수집 데이터가 아니며, 화면에도 "샘플 데이터" 배지가 표시됩니다.

## 문제 정의 / 기획 배경

K-콘텐츠의 해외 반응은 X, Reddit 같은 플랫폼에 흩어져 있고, 작품을
만드는 쪽에서는 "어느 나라에서, 어떤 캐릭터가, 몇 화에서 반응이
터졌는지"를 한눈에 보기 어렵습니다. 이 프로젝트는 해외 멘션을 수집해
작품 단위로 집계하는 분석 백엔드를 구현합니다.

이 프로젝트는 2026년 6월 레버리지히어로 AI 바이브 코딩 빌더 과제전형에
제출했던 "K-Vibe Pulse (K-콘텐츠 글로벌 반응 AI 분석 대시보드)"의
아이디어를, 목업 데이터 화면이 아니라 **수집 → 분류 → 집계 → 조회가
실제로 동작하는 백엔드 중심 구조로 재구현**한 포트폴리오 프로젝트입니다.

## 주요 기능

- **수집(ingestion) API**: 단건/벌크 멘션 수집, `X-API-Key` 인증,
  `external_id` 기준 멱등성(재수집 시 중복 없이 건너뜀)
- **감성 분류**: 수집 시점에 규칙 기반 영문 감성 분류(부정어·강조 부사
  처리)와 캐릭터 키워드 태깅 자동 수행
- **분석 API**: 작품 랭킹, KPI(누적 멘션·긍정 지수·긍정/부정 수),
  감정 분포, 일별 긍정 지수 추이, 플랫폼 분포, 국가별 버즈량과
  전주 대비 성장률, 캐릭터 선호도 매트릭스(사분면), 회차별 버즈와
  스파이크 탐지, 원문+번역 소셜 피드(필터·페이지네이션)
- **대시보드**: FastAPI가 서빙하는 정적 페이지(외부 CDN 없음, 인라인
  SVG 차트). 카테고리 탭, 랭킹, KPI 카드, 감정 도넛, 추이 라인,
  플랫폼 바, 국가 테이블, 캐릭터 매트릭스, 회차 차트(스파이크 표시),
  3초마다 갱신되는 피드
- **운영 요소**: `/health`, 구조화 JSON 요청 로그, 통일된 오류 응답
  `{"error": {"code", "message"}}`, Docker/docker-compose

## 아키텍처

```
수집 클라이언트 ──POST /api/mentions[/bulk] (X-API-Key)──┐
                                                        ▼
                                              ┌──────────────────┐
                                              │  FastAPI          │
                                              │  - 감성 분류      │
                                              │  - 캐릭터 태깅    │
                                              │  - 분석 집계      │
                                              └────────┬─────────┘
                                                       │ SQLAlchemy 2.0
                                                       ▼
                                              ┌──────────────────┐
                                              │  SQLite (기본)    │
                                              │  works/characters │
                                              │  mentions         │
                                              └──────────────────┘
대시보드(정적 HTML/JS) ──GET /api/works/...──▶ 분석 API
```

## 데이터 모델

| 테이블 | 설명 |
|---|---|
| `works` | 작품. 카테고리(영화·드라마/웹툰/웹소설), 제목, 평점. (카테고리, 제목) 유일 |
| `characters` | 작품별 캐릭터. 실제 출연진 이름이 아닌 역할 라벨(주인공/서브 주인공/악역/조연)과 태깅용 키워드 |
| `mentions` | 해외 반응 멘션. 플랫폼(x/reddit), 국가 코드, 작성자, 영문 원문, 번역문, 회차, 게시 시각, `external_id`(유일), 감성/감성 점수 |
| `mention_characters` | 멘션-캐릭터 태깅 연결 |

번역문은 수집 시점에 제공받는 필드입니다. 이 프로젝트가 자동 번역(AI
번역)을 수행하지 않습니다.

## 수집 API와 멱등성

수집 API는 `X-API-Key` 헤더가 필요합니다. 키는 환경 변수
`INGEST_API_KEY`로 설정하며, 개발용 기본값은
`dev-ingest-key-change-me`입니다. **운영 환경에서는 반드시 교체하세요.**

같은 `external_id`로 다시 수집하면 새 레코드를 만들지 않고 건너뛰며,
응답의 `skipped_count`로 알려줍니다. 벌크 요청 안의 중복도 마찬가지라,
수집 클라이언트가 실패 후 재시도해도 데이터가 중복되지 않습니다.

수집 시점에 두 가지가 자동 수행됩니다.

1. **감성 분류**: 영문 사전 기반 분류. 부정어(not/never 등)가 감성
   단어 앞 3토큰 안에 있으면 극성을 뒤집고("not good" → 부정), 강조
   부사(very/really 등)는 가중치를 1.5배로 키웁니다. 점수 합이
   +0.5 초과면 positive, -0.5 미만이면 negative, 그 사이는 neutral.
2. **캐릭터 태깅**: 작품 캐릭터의 키워드가 본문에 등장하면 태깅합니다.
   겹치는 매치는 더 긴 키워드를 우선합니다("second lead"가 매치되면
   그 안의 "lead"로 주인공까지 태깅하지 않음).

## 분석 지표 정의

- **긍정 지수**: `(긍정 멘션 × 100 + 중립 멘션 × 50) / 전체 멘션`,
  0~100. 중립을 절반으로 반영해 표본이 적을 때의 과민한 변동을 줄입니다.
- **전주 대비 성장률(WoW)**: 해당 작품의 최신 멘션 시각을 기준 시점으로,
  최근 7일 버즈량을 그 이전 7일과 비교한 변화율(%). 이전 구간이
  0건이면 `null`을 반환합니다.
- **회차 스파이크**: 회차별 버즈량이 `평균 + 1.5 × 표준편차`(모표준편차)를
  초과하면 스파이크로 표시합니다.
- **캐릭터 사분면**: 캐릭터별 멘션 수와 긍정률의 중앙값으로 나눠
  인기·호감 / 화제·논란 / 숨은 호감 / 관심 낮음으로 분류합니다.

## API 예시

```bash
# 샘플 데이터 시드 (작품 15개 + 멘션 600건, 멱등)
curl -X POST localhost:8000/api/admin/seed -H "X-API-Key: dev-ingest-key-change-me"

# 멘션 수집
curl -X POST localhost:8000/api/mentions \
  -H "X-API-Key: dev-ingest-key-change-me" -H "Content-Type: application/json" \
  -d '{"work_id":1,"platform":"x","country":"US","author_handle":"global_fan_1",
       "original_text":"I love the lead, amazing episode!","translated_text":"주인공 너무 좋아요, 대단한 회차예요!",
       "episode":8,"posted_at":"2026-06-04T10:00:00","external_id":"x-12345"}'

# 랭킹 / KPI / 국가별 버즈 / 피드
curl "localhost:8000/api/works?category=웹툰"
curl localhost:8000/api/works/1/summary
curl localhost:8000/api/works/1/countries
curl "localhost:8000/api/works/1/feed?platform=reddit&sentiment=positive&limit=10"
```

| 엔드포인트 | 설명 |
|---|---|
| `POST /api/mentions`, `POST /api/mentions/bulk` | 멘션 수집 (API 키, 멱등) |
| `POST /api/admin/seed` | 샘플 데이터 시드 (API 키, 멱등) |
| `GET /api/works?category=` | 카테고리별 작품 랭킹 |
| `GET /api/works/{id}/summary` | KPI (누적 멘션, 긍정 지수, 긍정/부정/중립 수) |
| `GET /api/works/{id}/sentiment` | 감정 분포 비율 |
| `GET /api/works/{id}/sentiment/trend?start_date=&end_date=` | 일별 긍정 지수 추이 |
| `GET /api/works/{id}/platforms` | X vs Reddit 분포 |
| `GET /api/works/{id}/countries` | 국가별 버즈량·점유율·전주 대비 성장률 |
| `GET /api/works/{id}/characters` | 캐릭터 선호도 매트릭스 |
| `GET /api/works/{id}/episodes` | 회차별 버즈·스파이크 |
| `GET /api/works/{id}/feed` | 소셜 피드 (platform/sentiment/country 필터, 페이지네이션) |
| `GET /`, `GET /dashboard` | 대시보드 |
| `GET /health` | 헬스체크 |

## 실행 방법

### 로컬

```bash
python3 -m venv .venv
.venv/bin/pip install -r requirements.txt
.venv/bin/python -m app.seed          # 샘플 데이터 시드 (선택)
.venv/bin/uvicorn app.main:app --reload
# http://localhost:8000 에서 대시보드 확인
```

### Docker

```bash
docker compose up --build
```

### 환경 변수

| 변수 | 기본값 | 설명 |
|---|---|---|
| `DATABASE_URL` | `sqlite:///./k_vibe_pulse.db` | DB 연결 문자열 |
| `INGEST_API_KEY` | `dev-ingest-key-change-me` | 수집/시드 API 키. 운영에서 교체 필수 |

## 테스트

```bash
.venv/bin/pip install pytest httpx ruff
.venv/bin/python -m pytest -q   # 29개 테스트
.venv/bin/ruff check .
```

감성 분류(긍정/부정/중립/부정어/강조), 수집 인증·멱등성, 캐릭터
태깅, KPI·추이·플랫폼·국가 성장률 계산, 캐릭터 사분면, 스파이크
탐지, 피드 필터·페이지네이션, 시드 멱등성, 대시보드 서빙을 검증합니다.

## 설계 결정

- **집계는 조회 시점에 계산**: 멘션 수가 포트폴리오 규모에서는 사전
  집계 테이블 없이 조회 시 계산이 단순하고 정확합니다. 데이터가 커지면
  일별 집계 테이블로 분리하는 것이 다음 단계입니다.
- **규칙 기반 감성 분류**: 외부 AI API 키 없이 재현 가능하게 동작하고,
  분류 근거(점수)를 설명할 수 있습니다. 대신 반어·맥락은 놓칩니다.
- **external_id 멱등성**: 수집 재시도가 안전하도록 원본 플랫폼의 ID를
  유일 키로 씁니다.
- **역할 라벨 캐릭터**: 실제 출연진 이름을 지어내지 않기 위해
  주인공/악역 같은 역할 라벨과 영문 키워드로 태깅합니다.
- **결정적 시드**: 고정 RNG 시드로 샘플 데이터를 만들어 분석 결과를
  재현할 수 있게 했습니다.

## 한계

- 실제 X/Reddit 수집은 연동하지 않았습니다. 공식 API 키 발급과 플랫폼
  정책(수집·재배포 제한) 검토가 필요하며, 이 프로젝트는 수집 API를
  받는 쪽(ingestion)까지만 구현합니다.
- 시드 데이터는 템플릿으로 만든 샘플이라 실제 반응 분포와 다릅니다.
- 감성 분류는 사전 기반이라 반어, 신조어, 다국어 멘션은 분류하지
  못합니다. AI 모델이 아닙니다.
- 번역은 수집 시 제공받는 필드이며 자동 번역을 하지 않습니다.
- SQLite 기본 구성이라 동시 쓰기가 많은 운영 환경에는 부적합합니다.
  `DATABASE_URL` 교체로 PostgreSQL 등을 쓸 수 있습니다.
- 실사용자/운영 경험이 없는 포트폴리오용 프로젝트입니다.

## AI 코딩 도구 활용 및 검증

이 프로젝트는 AI 코딩 도구(Muse)로 생성했습니다. 생성된 코드는
pytest 29개 테스트, Ruff 정적 검사, 실제 uvicorn 서버를 띄운 스모크
테스트(시드 → KPI/피드 조회 → 대시보드 HTML 확인)로 검증했습니다.
원본 아이디어는 2026년 6월 과제 제출작에서 가져왔고, 지표 정의와
한계 표기는 사실대로 적었습니다.
