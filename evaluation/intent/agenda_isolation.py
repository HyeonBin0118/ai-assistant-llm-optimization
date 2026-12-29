"""V27 router isolation and reminder rearming. Standalone only, temporary SQLite."""
import os
import tempfile
import unittest
from datetime import datetime, timedelta
from pathlib import Path

from fastapi import HTTPException


def main():
    with tempfile.TemporaryDirectory() as folder:
        os.environ["DATABASE_URL"] = "sqlite:///" + (Path(folder) / "isolated.db").as_posix()
        os.environ["SECRET_KEY"] = "test-only"
        from app.database import Base, engine, SessionLocal
        from app.models.user import User
        from app.routers.schedules import (add_schedule, board, edit_schedule, trash,
                                          update_schedule_status, ScheduleCreate, ScheduleStatusUpdate)
        from app.routers.notifications import list_notifications, mark_as_read
        from app.services.scheduler import _enqueue

        if engine.url.get_backend_name() != "sqlite" or Path(engine.url.database).resolve() != (Path(folder) / "isolated.db").resolve():
            raise RuntimeError("Test requires an isolated SQLite file.")
        test = unittest.TestCase()
        try:
            Base.metadata.create_all(engine)
            with SessionLocal() as db:
                a, b = [User(id=i, email=f"test{i}@example.invalid", hashed_password="disabled") for i in (1, 2)]
                db.add_all([a, b])
                db.commit()
                week = (datetime.now().astimezone() + timedelta(days=2)).replace(
                    hour=0, minute=0, second=0, microsecond=0)
                boundary = week + timedelta(days=7)
                def payload(start, title="회의"):
                    return ScheduleCreate(title=title, start_at=start, reminder_minutes=10)
                aid = add_schedule(payload(week), db, a).id
                bid = add_schedule(payload(week), db, b).id
                later = add_schedule(payload(boundary, "다음 주"), db, a).id
                def ids(user):
                    return [row.id for row in board(week, boundary, db, user)["items"]]
                test.assertEqual(ids(a), [aid])
                test.assertEqual(ids(b), [bid])
                def forbidden(fn, *args):
                    with test.assertRaises(HTTPException) as caught:
                        fn(*args, db, b)
                    test.assertEqual(caught.exception.status_code, 404)
                    db.rollback()
                cancel = ScheduleStatusUpdate(status="cancelled")
                forbidden(edit_schedule, aid, payload(boundary))
                forbidden(update_schedule_status, aid, cancel)
                def tick(start):
                    db.rollback()
                    _enqueue(start.replace(tzinfo=None) - timedelta(minutes=10), followup=False)
                    db.expire_all()
                tick(week)
                test.assertEqual(len(list_notifications(True, db, a)), 1)
                test.assertEqual(len(list_notifications(True, db, b)), 1)
                forbidden(mark_as_read, list_notifications(True, db, a)[0].id)
                moved = week + timedelta(hours=6)
                edit_schedule(aid, payload(moved, "변경된 회의"), db, a)
                test.assertEqual(list_notifications(True, db, a), [])
                tick(moved)
                tick(moved)
                notices = list_notifications(True, db, a)
                test.assertEqual(len(notices), 1)
                test.assertIn("변경된 회의", notices[0].message)
                test.assertEqual(len(list_notifications(True, db, b)), 1)
                update_schedule_status(aid, cancel, db, a)
                test.assertEqual(ids(a), [])
                test.assertEqual(board(week, boundary, db, a)["upcoming"].id, later)
                test.assertEqual([r.id for r in trash(db, a)], [aid])
                test.assertEqual(trash(db, b), [])
                test.assertEqual(ids(b), [bid])
                print("PASS: two owners, week boundary, scoped writes, unread isolation, rearm, trash")
        finally:
            engine.dispose()


if __name__ == "__main__":
    main()
