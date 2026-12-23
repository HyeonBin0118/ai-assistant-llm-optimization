import re

from sqlalchemy import text
from openai import OpenAI
from app.config import settings

client = OpenAI(api_key=settings.openai_api_key) if settings.openai_api_key else None

# 시간 표현이 있는 일정 진술과 조회 질문을 구분한다.
_CLOCK = re.compile(r"\d{1,2}시(?!간)(?:\d{1,2}분|반)?")
_REMINDER = re.compile(r"(?:\d+|한|두|세)(?:분|시간)전에(?:알려줘|알림|알려주세요)$")
_QUERY = re.compile(
    r"어때|얼마|알려줘|알려주세요|뭐야|뭐가?있|정리해줘|요약해줘|보여줘|"
    r"알고싶어|궁금해|뭐했어|몇(?:번|개|시|건|원)|어디서|언제|어떻게|"
    r"합계|평균|총|많이|적게|자주|무슨|어떤|있나요|있니|있을까"
)

RAG_PROMPT = """너는 사용자의 개인 비서야. 아래 데이터를 바탕으로 사용자의 질문에 친근하게 답변해.

[관련 데이터]
{context}

[질문]
{question}

데이터에 없는 내용은 "해당 데이터가 없어요"라고 말해. 있는 데이터만 바탕으로 답변해."""


def classify_intent(text_input: str) -> str:
    """명시적인 조회 표현을 우선하고, 시각이 없는 '있어'는 조회로 본다."""
    text = re.sub(r"\s+", "", text_input).rstrip(".!。！")
    if text.endswith(("?", "？")):
        return "query"
    # 수량이 명시된 지출이나 반복 습관을 기록하는 문장도 있다.
    if re.search(r"총\d+(?:만|천)?원(?:썼어|결제|지출)$", text) or re.search(
        r"(?:많이|적게|자주).+기$", text
    ):
        return "save"
    has_time = bool(_CLOCK.search(text))
    if has_time and _REMINDER.search(text):
        return "save"
    if _QUERY.search(text):
        return "query"
    if "있어" in text:
        if has_time and text.endswith(("있어", "있어요")):
            return "save"
        return "query"
    return "save"


def get_embedding(text_input: str) -> list[float]:
    response = client.embeddings.create(
        model="text-embedding-3-small",
        input=text_input,
    )
    return response.data[0].embedding


def search_relevant_data(db, user_id: int, question: str) -> str:
    """pgvector로 관련 데이터 검색 후 컨텍스트 문자열 생성."""
    embedding = get_embedding(question)
    embedding_str = str(embedding)

    results = []

    # 지출 검색
    expenses = db.execute(text("""
        SELECT item, amount, occurred_at,
               1 - (embedding <=> CAST(:emb AS vector)) AS sim
        FROM expenses
        WHERE user_id = :uid AND embedding IS NOT NULL
          AND 1 - (embedding <=> CAST(:emb AS vector)) >= 0.3
        ORDER BY embedding <=> CAST(:emb AS vector)
        LIMIT 5
    """), {"emb": embedding_str, "uid": user_id}).fetchall()

    for r in expenses:
        results.append(f"[지출] {r.item} {int(r.amount)}원 ({r.occurred_at.strftime('%m/%d')})")

    # 일정 검색
    schedules = db.execute(text("""
        SELECT title, start_at, status,
               1 - (embedding <=> CAST(:emb AS vector)) AS sim
        FROM schedules
        WHERE user_id = :uid AND embedding IS NOT NULL
          AND 1 - (embedding <=> CAST(:emb AS vector)) >= 0.3
        ORDER BY embedding <=> CAST(:emb AS vector)
        LIMIT 5
    """), {"emb": embedding_str, "uid": user_id}).fetchall()

    for r in schedules:
        results.append(f"[일정] {r.title} ({r.start_at.strftime('%m/%d %H:%M')}, {r.status})")

    # 투두 검색
    todos = db.execute(text("""
        SELECT content, is_done,
               1 - (embedding <=> CAST(:emb AS vector)) AS sim
        FROM todos
        WHERE user_id = :uid AND embedding IS NOT NULL
          AND 1 - (embedding <=> CAST(:emb AS vector)) >= 0.3
        ORDER BY embedding <=> CAST(:emb AS vector)
        LIMIT 5
    """), {"emb": embedding_str, "uid": user_id}).fetchall()

    for r in todos:
        status = "완료" if r.is_done else "진행중"
        results.append(f"[투두] {r.content} ({status})")

    if not results:
        return "관련 데이터 없음"

    return "\n".join(results)


def generate_answer(question: str, context: str) -> str:
    """검색된 컨텍스트를 바탕으로 LLM 답변 생성."""
    if client is None:
        return f"관련 데이터: {context}"

    response = client.chat.completions.create(
        model="gpt-4o-mini",
        messages=[
            {
                "role": "user",
                "content": RAG_PROMPT.format(context=context, question=question),
            }
        ],
    )
    return response.choices[0].message.content


def rag_query(db, user_id: int, question: str) -> str:
    """질문 의도 처리 전체 파이프라인."""
    context = search_relevant_data(db, user_id, question)
    return generate_answer(question, context)