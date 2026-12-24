from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session
from datetime import datetime, timedelta
from pydantic import AwareDatetime, BaseModel, Field

from app.core.deps import get_db, get_current_user
from app.models.schedule import Schedule, ScheduleStatus
from app.models.user import User
from app.schemas.schedule import ScheduleOut

router = APIRouter(prefix="/schedules", tags=["schedules"])


class ScheduleStatusUpdate(BaseModel):
    status: ScheduleStatus


@router.get("", response_model=list[ScheduleOut])
def list_schedules(db: Session = Depends(get_db), current_user: User = Depends(get_current_user)):
    return db.query(Schedule).filter(Schedule.user_id == current_user.id).order_by(Schedule.start_at).all()


@router.patch("/{schedule_id}/status", response_model=ScheduleOut)
def update_schedule_status(
    schedule_id: int,
    payload: ScheduleStatusUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    schedule = (
        db.query(Schedule)
        .filter(Schedule.id == schedule_id, Schedule.user_id == current_user.id)
        .first()
    )
    if not schedule:
        raise HTTPException(status_code=404, detail="일정을 찾을 수 없음")

    schedule.status = payload.status
    db.commit()
    db.refresh(schedule)
    return schedule




class ScheduleCreate(BaseModel):
    title: str = Field(min_length=1, max_length=120)
    start_at: AwareDatetime
    reminder_minutes: int | None = Field(default=None, ge=0, le=1440)


@router.post("", response_model=ScheduleOut, status_code=201)
def add_schedule(payload: ScheduleCreate, db: Session = Depends(get_db),
                 current_user: User = Depends(get_current_user)):
    title = payload.title.strip()
    if not title:
        raise HTTPException(422, "일정 제목을 입력해 주세요.")
    start = payload.start_at
    if payload.reminder_minutes is not None:
        notify = start - timedelta(minutes=payload.reminder_minutes)
        if notify <= datetime.now(start.tzinfo):
            raise HTTPException(422, "알림 시각이 지났어요. 시간을 바꾸거나 알림을 꺼 주세요.")
    else:
        notify = None
    # SQLite drops offsets. Match the desktop scheduler's local clock.
    if db.get_bind().dialect.name == "sqlite":
        start = start.astimezone().replace(tzinfo=None)
        if notify:
            notify = notify.astimezone().replace(tzinfo=None)
    row = Schedule(user_id=current_user.id, title=title, start_at=start, notify_at=notify)
    db.add(row)
    db.commit()
    db.refresh(row)
    return row
