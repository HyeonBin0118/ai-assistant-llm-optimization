# AI 개인 비서 서비스의 LLM 호출 최적화 및 성능 검증

## Dayline · V34 음성 일정 등록과 조회

[음성 입력 사용법과 검증 범위](docs/dayline/V34.md)

기존 로컬 환경에서 Start-V34.cmd를 실행하고 데이라인 탭에서 Alt+M을 누른다. 말이 끝나면 명확한 일정은 바로 저장하고, 조회 요청은 해당 날짜를 연다. 자동 저장 후 20초간 실행 취소가 가능하다. 애매한 입력은 다시 묻는다.

## Dayline · V33.1 월간 일정 보드

Start-V33.1.cmd를 실행하면 월간 달력이 열린다. 날짜별로 앞선 일정 두 건의 제목을 표시한다. 날짜를 누르면 전체 목록을 확인할 수 있다. 음성은 전사 후 확인을 누르면 조회 또는 등록 미리보기로 이어지며, 저장은 사용자가 결정한다.

![월간 보기 테스트 화면](docs/dayline/month331.png)

[실행 방법과 로컬 검증 결과](docs/dayline/V33.md)

![V33 테스트 일정 화면](docs/dayline/board33.png)

## Dayline · V32 한국어 음성 평가

[같은 음성으로 두 설정 비교하기](docs/dayline/V32.md)

[힌트 재인식 검사와 재시도 처리](docs/dayline/V31.md)

[사용법과 측정 기준](docs/dayline/V30.md) · [합성 음성으로 검증한 화면](docs/dayline/labDone30.png)

로컬에서 Start-V32.cmd를 실행하고 20문장을 읽으면 전사 원문, 정규화한 문자 오류율, 처리 시간, 실제 추론 장치를 JSON으로 내려받을 수 있다. 평가 단독 모드는 일정 DB를 열지 않는다.

![Dayline 음성 평가 화면](docs/dayline/labStart30.png)

## Dayline · V29 로컬 음성 입력과 일정 보드

[V28·29 CPU / GPU 비교](docs/dayline/V29.md) · [V27 음성 실험과 실행법](docs/dayline/V27.md) · [V26 주간 조회 비교](docs/dayline/V26.md) · [모바일 화면](docs/dayline/mobile27.png) · [V25 기록](docs/dayline/README.md)

로그인 후 **일정 보드 열기**를 선택하면 주간 일정과 다음 일정, 완료 상태, 알림을 한 화면에서 볼 수 있다. 로컬 단독 실행판은 별도의 SQLite 파일을 사용한다.

로컬 실행판에서는 **Alt + M**으로 음성을 입력하고 전사 결과를 확인한 뒤 저장한다. 합성 음성 한 문장을 각 4번 재생한 결과 녹음 종료 후 전사 표시 중앙값은 V27 CPU 2.53초, V28 CPU 1.27초, V29 RTX 3060 0.34초였다. CPU가 기본이고 GPU는 선택 사항이다. 실제 마이크 환경은 미검증이다. 일정 1,000건 중 주간 10건을 표시하는 로컬 비교에서 p95가 55.30ms에서 7.74ms로 줄었다. 일정 10건일 때는 전체 조회가 더 빨랐다.

![Dayline 일정 보드 실제 브라우저 화면](docs/dayline/desktop27.png)

## 의도 분류와 성능 실험

[저장·조회 분류 실험과 재현 방법](evaluation/intent/README.md) · [V4 실행 코드](app/services/hybrid_intent.py)

외부 모델을 얼마나 자주 호출해야 정확한 서비스를 제공할 수 있을까? HTTP 요청 성공률과 의도 분류 정확도를 별도로 측정한다. V4는 명확한 입력을 규칙으로 분류하고 나머지만 모델에 맡긴다. 기본 설정은 기존 키워드 방식이며 V4 실험에서는 모델 호출 전까지 평가했다.

자연어로 일상을 입력하면 일정·지출·투두로 분류해 계정별로 저장하고, 백그라운드 스케줄러가 알림을 관리하는 개인 비서 SaaS 서버. pgvector 기반 RAG 파이프라인으로 저장된 개인 데이터에 대한 자연어 질의응답 기능을 제공한다.

## 프로젝트 목적

1. **다중 사용자 동시성 처리** — 여러 사용자가 동시에 같은 API를 사용할 때 발생하는 DB 커넥션 풀, 트랜잭션 충돌, 락 경합 같은 백엔드 고유의 문제를 직접 경험하고 해결한다.
2. **부하 테스트 기반 성능 개선** — 최적화 없이 만든 baseline 서버에 부하를 걸어 병목을 측정하고, 캐싱 전략과 LLM 호출 최적화로 개선한 뒤 재측정해 정량적인 비교 결과를 남긴다.
3. **RAG 기반 개인 데이터 질의응답** — 저장된 개인 데이터를 pgvector로 임베딩하여 자연어 질문에 답변하는 파이프라인을 구축하고 성능 특성을 측정한다.

## 주요 기능

- 자연어 입력 → 저장/질문 의도 자동 분류 (키워드 기반, ~1ms)
  - 저장 의도: 일정 / 지출 / 투두 분류 후 저장 (임베딩 벡터 포함)
  - 질문 의도: RAG 파이프라인으로 개인 데이터 검색 후 LLM 답변 생성
- 계정별 데이터 격리 (JWT 인증)
- 자연어에 포함된 알림 시간 자동 추출 (예: "내일 3시 회의, 10분 전에 알려줘")
- 백그라운드 스케줄러 기반 알림 (APScheduler, 1분 주기)
- 지난 일정 자동 follow-up
- 대화형 웹 UI (로그인, 자연어 입력, 카테고리별 목록, 실시간 알림 폴링)

## 기술 스택

| 구분 | 사용 도구 |
|---|---|
| 백엔드 | FastAPI, SQLAlchemy, Alembic |
| 데이터베이스 | PostgreSQL + pgvector |
| 캐싱 | Redis |
| 스케줄러 | APScheduler |
| LLM | GPT-4o-mini (분류 + 답변 생성) |
| 임베딩 | text-embedding-3-small |
| 인증 | JWT (python-jose) + bcrypt |
| 프런트엔드 | HTML / Vanilla JS |
| 부하 테스트 | Locust |
| 인프라 | Docker Compose |

## 아키텍처

```
웹 UI (대화형 입력)
    │
    ▼
FastAPI 서버
    │
    ├─ 저장 의도 (키워드 매칭 ~1ms)
    │   LLM 분류 → 임베딩 생성 → DB 저장 (embedding 컬럼 포함)
    │
    └─ 질문 의도 (RAG)
        임베딩 생성 → pgvector 유사도 검색
        → 관련 데이터 컨텍스트 구성 → LLM 답변 생성
    │
    ▼
PostgreSQL (pgvector)
    ├─ schedules / expenses / todos (embedding 컬럼 포함)
    ├─ notifications
    └─ embedding_cache (LLM 분류 결과 캐시)
    ▲
    │
백그라운드 스케줄러 (APScheduler)
  - 알림 생성 (1분 주기)
  - 지난 일정 follow-up (1분 주기)
```

## 진행 상황

| Phase | 내용 | 상태 |
|---|---|---|
| 1 | 기반 셋업 + 분류 API | ✅ 완료 |
| 2 | JWT 인증 + 웹 UI | ✅ 완료 |
| 3 | 스케줄러 + 알림 | ✅ 완료 |
| 4 | Baseline 부하 테스트 | ✅ 완료 |
| 5 | 캐싱 전략 적용 및 측정 | ✅ 완료 |
| 6 | 비교 그래프 및 정리 | ✅ 완료 |
| 7 | RAG 기반 질의응답 추가 | ✅ 완료 |
| 8 | RAG 포함 부하 테스트 | ✅ 완료 |
| 9 | RAG 성능 개선 | ✅ 완료 |

세부 계획은 [PLAN.md](./PLAN.md) 참고.

---

## 부하 테스트 결과

### Phase 4~6: 캐싱 전략 비교

![Caching Strategy Comparison](loadtest/results/comparison_cache.png)

| 버전 | 설명 | /input p50 | /input p95 | 캐시 히트율 | RPS | 에러율 |
|---|---|---|---|---|---|---|
| no_cache | 캐싱 없음 | 1,500ms | 2,800ms | - | 16.9 | 2.2% |
| exact_cache | Redis 완전 일치 캐싱 | 1,300ms | 2,100ms | 11.5% | 18.7 | 4.1% |
| embedding_naive | Redis 임베딩 O(N) 스캔 | 4,600ms | 15,000ms | N/A | 5.0 | 4.5% |
| **embedding_pgvector** | **pgvector HNSW 인덱스** | **1,600ms** | **2,800ms** | **18.2%** | **19.0** | **3.5%** |

**개선 과정:**
- 완전 일치 캐싱(exact_cache): 히트율 11.5%로 효과 제한적. 표현이 달라지면 캐시 미스 발생
- 임베딩 naive: Redis 전체 키 순차 스캔(O(N))으로 캐시가 쌓일수록 LLM보다 느려지는 역효과
- pgvector: HNSW 인덱스 기반 O(log N) 검색으로 교체하여 히트율 18.2%, 응답시간 안정화

### Phase 7~9: RAG 파이프라인 추가 및 최적화

[변경 전 Locust 원본](loadtest/results/rag/requests.csv) · [변경 후 Locust 원본](loadtest/results/rag_optimized/requests.csv)

| 의도 분류 | /input p50 | /input p95 | 전체 RPS | 전체 실패 | /input 실패 |
|---|---:|---:|---:|---:|---:|
| LLM | 2.8초 | 5.1초 | 12.82 | 440/3850 | 440/1880 |
| 키워드 | 2.1초 | 3.6초 | 15.01 | 42/4505 | 42/2240 |

이전 그래프와 계획서의 수치를 원본 CSV 기준으로 다시 집계했다. 변경 후 HTTP 500 오류는 388건에서 0건으로 감소했다. 외부 API 한도 초과는 추정 원인이다. 잘못된 경로로 처리돼도 HTTP 성공으로 집계될 수 있어 기능 정확도는 별도로 평가한다.

### 한계 및 개선 여지

5분 부하 테스트는 콜드 스타트 상태 기준이다. OpenAI API 일일 요청 한도(RPD 10,000건)로 인해 5분으로 제한했으며, 50명 동시 사용자 기준 약 2,500건의 LLM 호출이 발생한다. 실제 서비스에서 캐시가 충분히 쌓이면 pgvector 캐싱 히트율이 40~60%까지 올라갈 것으로 예상된다.

추가 개선 방향:
- **비동기 임베딩 저장** — 저장 시 임베딩 생성을 백그라운드로 분리해 응답시간 단축
- **DB 인덱스 최적화** — user_id + created_at 복합 인덱스로 조회 API 개선
- **CI/CD** — GitHub Actions 기반 자동 배포

---

## 실행 방법

### 사전 준비

```bash
cp .env.example .env
```

주요 환경변수:
- `DATABASE_URL` — PostgreSQL 접속 정보
- `OPENAI_API_KEY` — OpenAI API 키
- `MOCK_LLM` — 부하 테스트 시 LLM 호출 모킹 여부 (`true` / `false`)

### 서버 실행

```bash
docker compose up --build -d
```

- 웹 UI: `http://localhost:8000/static/login.html`
- API 문서: `http://localhost:8000/docs`

### 마이그레이션

```bash
set DATABASE_URL=postgresql://postgres:postgres@localhost:5432/ai_assistant
alembic upgrade head
docker compose exec db psql -U postgres -d ai_assistant -c "CREATE EXTENSION IF NOT EXISTS vector;"
```

### 부하 테스트

각 버전 측정 전 초기화 순서:
```bash
docker compose down -v
docker compose up -d db redis
alembic upgrade head
docker compose exec db psql -U postgres -d ai_assistant -c "CREATE EXTENSION IF NOT EXISTS vector;"
docker compose up --build -d
docker compose exec redis redis-cli flushall
docker compose exec redis redis-cli config resetstat
cd loadtest && python create_test_users.py && cd ..
```

Locust 실행:
```bash
locust -f loadtest/locustfile.py --host=http://localhost:8000
```

`http://localhost:8089` 접속 후 Users: 50, Ramp up: 2, Run time: 5m 설정.

## 라이선스

MIT
