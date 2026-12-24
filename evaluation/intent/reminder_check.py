"""V23 scheduler regression: isolated SQLite with a controlled clock, no timer or OS push."""
from datetime import datetime, timedelta
from types import ModuleType
from unittest.mock import patch, Mock
import sys
from sqlalchemy import create_engine, String, event
from sqlalchemy.orm import declarative_base, sessionmaker


def stub(name,**fields):
    obj=ModuleType(name)
    vars(obj).update(fields)
    return obj


def run(check=True):
    base=declarative_base()
    engine=create_engine('sqlite://')
    sessions=sessionmaker(engine)
    start=datetime(2026,12,25,15)
    clock=Mock()
    fake={'app.database':stub('database',Base=base,SessionLocal=sessions),
          'pgvector.sqlalchemy':stub('pgvector.sqlalchemy',Vector=String),
          'apscheduler.schedulers.background':stub('background',BackgroundScheduler=Mock())}
    stats=[]
    @event.listens_for(engine,'before_cursor_execute')
    def count(conn,cursor,stmt,*args):
        if stmt.lstrip().upper().startswith('SELECT'):
            stats.append(1)

    with patch.dict(sys.modules,fake):
        from app.models.schedule import Schedule, ScheduleStatus
        from app.models.notification import Notification
        from app.models.user import User
        from app.services import scheduler as jobs
        jobs.datetime=clock
        base.metadata.create_all(engine)

        def seed(titles):
            with sessions.begin() as s:
                for title in titles:
                    s.add(Schedule(user_id=1,title=title,start_at=start,notify_at=start-timedelta(minutes=30)))

        def tick(minutes):
            clock.now.return_value=start+timedelta(minutes=minutes)
            jobs.check_due_notifications()
            jobs.check_overdue_followups()

        def size():
            with sessions() as s:
                return s.query(Notification).count()

        with sessions.begin() as s:
            for i in (1,2):
                s.add(User(id=i,email=f"user{i}@example.invalid",hashed_password="disabled"))
        seed(['회의'])
        counts=[]
        for minute in (-31,-30,-29,-28,10,11):
            tick(minute)
            counts.append(size())
        print('cumulative notifications',counts)
        if check:
            assert counts==[0,1,1,1,2,2]
        with sessions.begin() as s:
            s.query(Schedule).update({'status':ScheduleStatus.completed})
            for title,status,notify in [('취소',ScheduleStatus.cancelled,start),('완료',ScheduleStatus.completed,start),
                                        ('예정',ScheduleStatus.pending,start+timedelta(hours=3)),
                                        ('알림 없음',ScheduleStatus.pending,None)]:
                s.add(Schedule(user_id=2,title=title,status=status,notify_at=notify,start_at=start+timedelta(hours=4)))
        before=size()
        tick(0)
        assert size()==before
        seed(['회의 '+str(i) for i in range(100)])
        stats.clear()
        clock.now.return_value=start-timedelta(minutes=20)
        jobs.check_due_notifications()
        fresh=len(stats)
        stats.clear()
        jobs.check_due_notifications()
        repeat=len(stats)
        print('100 due, SELECTs first/repeat',fresh,repeat,'new records',size()-before)
        if check:
            assert size()==before+100 and fresh<=3 and repeat<=2
            seed(['알림 어떻게 됐어요'])
            tick(-20)
            for _ in range(2):
                tick(11)
            with sessions() as s:
                assert s.query(Notification).filter_by(user_id=2).count()==0
                assert s.query(Notification).filter_by(source_id=106).count()==2
            assert size()==before+202
            seed(['시작 후 복귀'])
            tick(10)
            tick(11)
            assert size()==before+203
            seed(['시작 직후'])
            tick(2)
            tick(3)
            assert size()==before+204
            with sessions() as s:
                assert s.query(Notification).order_by(Notification.id.desc()).first().message.startswith(jobs.STARTED_PREFIX)
    engine.dispose()


if __name__=='__main__':
    run()


