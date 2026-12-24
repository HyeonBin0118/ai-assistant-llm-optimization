from datetime import datetime
from types import SimpleNamespace

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import inspect, text
from sqlalchemy.orm import Session

from app.config import settings
from app.services.hybrid_intent import resolve
from app.services.rag_service import client as rag_client
from app.core.deps import get_db, get_current_user
from app.schemas.input import InputRequest, InputResponse
from app.services.llm_classifier import classify
from app.services.rag_service import classify_intent, get_embedding, rag_query
from app.models.schedule import Schedule
from app.models.expense import Expense
from app.models.todo import Todo
from app.models.user import User

router = APIRouter(prefix="/input", tags=["input"])


def _save_embedding(db: Session, table: str, record_id: int, text_for_embed: str):
    """저장된 레코드에 임베딩 업데이트."""
    try:
        embedding = get_embedding(text_for_embed)
        db.execute(
            text(f"UPDATE {table} SET embedding = CAST(:emb AS vector) WHERE id = :id"),
            {"emb": str(embedding), "id": record_id}
        )
        db.commit()
    except Exception:
        db.rollback()


def _insert(db: Session, record):
    """Use only client-supplied fields and the database-assigned primary key.
    Keep reload enabled for deployments that transform these fields on insert.
    """
    db.add(record)
    if not settings.snapshot_insert:
        db.commit()
        db.refresh(record)
        return record

    fields = {Schedule: ("title", "start_at", "notify_at"),
              Expense: ("item", "amount"), Todo: ("content",)}[type(record)]
    values = {name: getattr(record, name) for name in fields}
    db.commit()
    # SQLAlchemy retains the persistent identity even when fields expire.
    return SimpleNamespace(id=inspect(record).identity[0], **values)


@router.post("", response_model=InputResponse)
def create_input(
    payload: InputRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    # 1. 의도 분류 (저장 vs 질문)
    if settings.hybrid_intent:
        intent = resolve(payload.text, None if settings.mock_llm else rag_client)
        if intent == "clarify":
            raise HTTPException(
                status_code=422,
                detail="저장할 내용인지 조회할 내용인지 명확히 적어 주세요. 기록은 변경되지 않았습니다.",
            )
    else:
        intent = classify_intent(payload.text)

    # 2. 질문이면 RAG 파이프라인
    if intent == "query":
        answer = rag_query(db, current_user.id, payload.text)
        return InputResponse(category="query", saved_id=0, message=answer)

    # 3. 저장이면 기존 흐름
    result = classify(payload.text, db=db)

    if result.category == "schedule":
        if not result.title or not result.start_at:
            raise HTTPException(status_code=422, detail="일정 분류 결과에 제목 또는 시각이 없음")
        record = Schedule(
            user_id=current_user.id,
            title=result.title,
            start_at=result.start_at,
            notify_at=result.notify_at,
        )
        record = _insert(db, record)
        _save_embedding(db, "schedules", record.id, f"{record.title} {record.start_at.strftime('%Y-%m-%d %H:%M')}")
        msg = f"일정 등록: {record.title}"
        if record.notify_at:
            msg += f" ({record.notify_at.strftime('%m월 %d일 %H:%M')}에 알림)"
        return InputResponse(category="schedule", saved_id=record.id, message=msg)

    elif result.category == "expense":
        if result.amount is None or not result.item:
            raise HTTPException(status_code=422, detail="지출 분류 결과에 금액 또는 항목이 없음")
        record = Expense(
            user_id=current_user.id,
            item=result.item,
            amount=result.amount,
            occurred_at=datetime.now(),
        )
        record = _insert(db, record)
        _save_embedding(db, "expenses", record.id, f"{record.item} {int(record.amount)}원")
        return InputResponse(category="expense", saved_id=record.id, message=f"지출 등록: {record.item} {int(record.amount)}원")

    else:
        if not result.content:
            raise HTTPException(status_code=422, detail="투두 분류 결과에 내용이 없음")
        record = Todo(
            user_id=current_user.id,
            content=result.content,
        )
        record = _insert(db, record)
        _save_embedding(db, "todos", record.id, record.content)
        return InputResponse(category="todo", saved_id=record.id, message=f"투두 등록: {record.content}")