from datetime import datetime, timedelta

from sqlalchemy.orm import Session

from app.database import SessionLocal
from app.models.schedule import Schedule, ScheduleStatus
from app.models.notification import Notification, NotificationSourceType

scheduler = None


DUE_PREFIX = "곧 일정이 시작돼요: "
STARTED_PREFIX = "이미 시작된 일정이에요: "
FOLLOWUP_SUFFIX = "' 일정 어떻게 됐어요? 완료 또는 취소로 표시해주세요."


def _enqueue(now, *, followup):
    """Lock candidates, then recheck in a fresh READ COMMITTED statement."""
    db: Session = SessionLocal()
    try:
        match = (Notification.message.endswith(FOLLOWUP_SUFFIX) if followup
                 else (Notification.message.startswith(DUE_PREFIX) |
                       Notification.message.startswith(STARTED_PREFIX) |
                       Notification.message.endswith(FOLLOWUP_SUFFIX)))
        exists = db.query(Notification.id).filter(
            Notification.source_type == NotificationSourceType.schedule,
            Notification.source_id == Schedule.id,
            Notification.user_id == Schedule.user_id,
            match,
        ).exists()
        cutoff = now - timedelta(minutes=10)
        when = ([Schedule.start_at <= cutoff] if followup else
                [Schedule.notify_at.isnot(None), Schedule.notify_at <= now, Schedule.start_at > cutoff])
        pending = db.query(Schedule).filter(
            Schedule.status == ScheduleStatus.pending, *when, ~exists
        )
        ids = [r.id for r in pending.with_entities(Schedule.id).order_by(
            Schedule.id).with_for_update(skip_locked=True).all()]
        if not ids:
            return
        for schedule, started in pending.add_columns(Schedule.start_at <= now).filter(
                Schedule.id.in_(ids)).all():
            prefix = STARTED_PREFIX if started else DUE_PREFIX
            message = (f"'{schedule.title}{FOLLOWUP_SUFFIX}" if followup else
                       f"{prefix}{schedule.title} ({schedule.start_at.strftime('%H:%M')})")
            db.add(Notification(user_id=schedule.user_id,
                                source_type=NotificationSourceType.schedule,
                                source_id=schedule.id, message=message))
        db.commit()
    finally:
        db.close()


def check_due_notifications():
    _enqueue(datetime.now(), followup=False)


def check_overdue_followups():
    _enqueue(datetime.now(), followup=True)


def start_scheduler():
    global scheduler
    from apscheduler.schedulers.background import BackgroundScheduler
    scheduler = BackgroundScheduler()
    scheduler.add_job(check_due_notifications, "interval", minutes=1, id="check_due_notifications")
    scheduler.add_job(check_overdue_followups, "interval", minutes=1, id="check_overdue_followups")
    scheduler.start()


def stop_scheduler():
    scheduler.shutdown(wait=False)
