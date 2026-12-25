from datetime import datetime, timedelta

from fastapi import APIRouter, Depends, HTTPException
from pydantic import AwareDatetime, BaseModel, Field
from sqlalchemy.orm import Session

from app.core.deps import get_db, get_current_user
from app.models.notification import Notification, NotificationSourceType
from app.models.schedule import Schedule, ScheduleStatus
from app.models.user import User
from app.schemas.schedule import ScheduleOut

router = APIRouter(prefix="/schedules", tags=["schedules"])


class ScheduleStatusUpdate(BaseModel):
    status: ScheduleStatus


class ScheduleCreate(BaseModel):
    title: str = Field(min_length=1, max_length=120)
    start_at: AwareDatetime
    reminder_minutes: int | None = Field(default=None, ge=0, le=1440)


class Board(BaseModel):
    items: list[ScheduleOut]
    upcoming: ScheduleOut | None


def wall_time(db, value):
    if db.get_bind().dialect.name == "sqlite":
        return value.astimezone().replace(tzinfo=None)
    return value


def owned(db, uid):
    return db.query(Schedule).filter(Schedule.user_id == uid)


@router.get("", response_model=list[ScheduleOut])
def list_schedules(db: Session = Depends(get_db), current_user: User = Depends(get_current_user)):
    return owned(db, current_user.id).order_by(Schedule.start_at, Schedule.id).all()


@router.get("/board", response_model=Board)
def board(start: AwareDatetime, end: AwareDatetime, db: Session = Depends(get_db),
          current_user: User = Depends(get_current_user)):
    # Browser sends the local Monday and the following Monday as UTC instants.
    if not timedelta(0) < end - start <= timedelta(days=8):
        raise HTTPException(422, "조회 기간을 확인해 주세요.")
    query = owned(db, current_user.id).order_by(Schedule.start_at, Schedule.id)
    items = query.filter(Schedule.start_at >= wall_time(db, start),
                         Schedule.start_at < wall_time(db, end),
                         Schedule.status != ScheduleStatus.cancelled).all()
    upcoming = query.filter(Schedule.status == ScheduleStatus.pending,
                            Schedule.start_at > wall_time(db, datetime.now().astimezone())).first()
    return {"items": items, "upcoming": upcoming}


@router.get("/trash", response_model=list[ScheduleOut])
def trash(db: Session = Depends(get_db), current_user: User = Depends(get_current_user)):
    return owned(db, current_user.id).filter(
        Schedule.status == ScheduleStatus.cancelled).order_by(Schedule.start_at.desc()).all()


def lock_owner(db, uid):
    # Serialize board writes before checking duplicates, including the first insert.
    if db.get_bind().dialect.name == "sqlite":
        db.query(User).filter(User.id == uid).update({User.id: User.id}, synchronize_session=False)
    else:
        db.query(User.id).filter(User.id == uid).with_for_update().one()


def target(db, uid, row_id):
    row = owned(db, uid).filter(Schedule.id == row_id).with_for_update().first()
    if row is None:
        raise HTTPException(404, "일정을 찾을 수 없어요.")
    return row


def check_duplicate(db, uid, title, start, row_id):
    if owned(db, uid).filter(Schedule.id != row_id, Schedule.title == title,
                             Schedule.start_at == start,
                             Schedule.status != ScheduleStatus.cancelled).first():
        raise HTTPException(409, "같은 시간에 같은 제목의 일정이 있어요.")


def store(db, uid, payload, row_id=None):
    title = payload.title.strip()
    if not title:
        raise HTTPException(422, "일정 제목을 입력해 주세요.")
    start = wall_time(db, payload.start_at)
    notify = (start - timedelta(minutes=payload.reminder_minutes)
              if payload.reminder_minutes is not None else None)
    lock_owner(db, uid)
    row = target(db, uid, row_id) if row_id is not None else Schedule(user_id=uid)
    if row.status == ScheduleStatus.cancelled:
        raise HTTPException(409, "삭제된 일정입니다. 휴지통에서 먼저 복원해 주세요.")
    check_duplicate(db, uid, title, start, row_id)
    if notify and notify <= wall_time(db, datetime.now().astimezone()) and notify != row.notify_at:
        raise HTTPException(422, "알림 시각이 지났어요. 시간을 바꾸거나 알림을 꺼 주세요.")
    if row_id is not None and (row.start_at != start or row.notify_at != notify):
        # A previous notification must not suppress delivery at the new time.
        db.query(Notification).filter(
            Notification.user_id == uid, Notification.source_id == row_id,
            Notification.source_type == NotificationSourceType.schedule
        ).update({Notification.source_id: None, Notification.is_read: True}, synchronize_session=False)
    if row.title != title or row.start_at != start:
        row.embedding = None
    row.title, row.start_at, row.notify_at = title, start, notify
    db.add(row)
    db.commit()
    db.refresh(row)
    return row


@router.post("", response_model=ScheduleOut, status_code=201)
def add_schedule(payload: ScheduleCreate, db: Session = Depends(get_db),
                 current_user: User = Depends(get_current_user)):
    return store(db, current_user.id, payload)


@router.put("/{schedule_id}", response_model=ScheduleOut)
def edit_schedule(schedule_id: int, payload: ScheduleCreate, db: Session = Depends(get_db),
                  current_user: User = Depends(get_current_user)):
    return store(db, current_user.id, payload, schedule_id)


@router.patch("/{schedule_id}/status", response_model=ScheduleOut)
def update_schedule_status(schedule_id: int, payload: ScheduleStatusUpdate,
                           db: Session = Depends(get_db), current_user: User = Depends(get_current_user)):
    uid = current_user.id
    lock_owner(db, uid)
    row = target(db, uid, schedule_id)
    if row.status == ScheduleStatus.cancelled and payload.status != ScheduleStatus.cancelled:
        check_duplicate(db, uid, row.title, row.start_at, schedule_id)
    row.status = payload.status
    db.commit()
    db.refresh(row)
    return row
