"""V24. Standalone PostgreSQL contention check. No actual timer or desktop toast."""
import json
import time
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime,timedelta,timezone
from pathlib import Path
from threading import Barrier
from unittest.mock import patch,Mock
import sys

from sqlalchemy import String,create_engine
from sqlalchemy.orm import sessionmaker,declarative_base
from evaluation.intent.postgres_trial import isolated
from evaluation.intent.reminder_check import stub


def check(url):
    base=declarative_base()
    engine=create_engine(url,pool_size=8,max_overflow=0,connect_args={'options':'-c timezone=Asia/Seoul'})
    sessions=sessionmaker(engine)
    start=datetime(2026,12,25,15,tzinfo=timezone(timedelta(hours=9)))
    clock=Mock()
    fake={'app.database':stub('database',Base=base,SessionLocal=sessions),
          'pgvector.sqlalchemy':stub('pgvector.sqlalchemy',Vector=String),
          'apscheduler.schedulers.background':stub('background',BackgroundScheduler=Mock())}
    results=[]
    try:
        with patch.dict(sys.modules,fake):
            from app.models.schedule import Schedule
            from app.models.notification import Notification
            from app.models.user import User
            from app.services import scheduler as jobs
            jobs.datetime=clock
            base.metadata.create_all(engine)
            with sessions.begin() as s:
                s.add_all([User(id=i,email=f"user{i}@example.invalid",hashed_password="disabled") for i in (1,2)])
                s.flush()
                for i in range(1,101):
                    s.add(Schedule(id=i,user_id=1+i%2,title=f"회의 {i}",start_at=start,
                                   notify_at=start-timedelta(minutes=30)))
            for offset,workers,expected in [(-31,1,0),(-30,8,100),(-29,8,100),(10,8,200),(11,8,200)]:
                clock.now.return_value=start+timedelta(minutes=offset)
                gate=Barrier(workers,timeout=15)
                def task(i):
                    gate.wait()
                    jobs.check_due_notifications()
                    jobs.check_overdue_followups()
                t=time.perf_counter()
                with ThreadPoolExecutor(max_workers=workers) as pool:
                    list(pool.map(task,range(workers)))
                ms=round(1000*(time.perf_counter()-t),2)
                with sessions() as s:
                    rows=s.query(Notification).all()
                    actual=Counter((n.user_id,n.source_id,n.message) for n in rows)
                wanted=Counter()
                for i in range(1,101):
                    if expected:
                        wanted[1+i%2,i,f"곧 일정이 시작돼요: 회의 {i} (15:00)"]+=1
                    if expected==200:
                        wanted[1+i%2,i,f"'회의 {i}' 일정 어떻게 됐어요? 완료 또는 취소로 표시해주세요."]+=1
                row=dict(offset=offset,workers=workers,ms=ms,records=len(rows),
                         extra=sum((actual-wanted).values()),missing=sum((wanted-actual).values()))
                print(row,flush=True)
                results.append(row)
    finally:
        engine.dispose()
    return results


def main():
    with isolated() as url:
        results=check(url)
    out=Path('v24-'+time.strftime('%Y%m%d-%H%M%S')+'.json')
    out.write_text(json.dumps(results,indent=2),encoding='utf8')
    if any(r['extra'] or r['missing'] for r in results):
        raise RuntimeError('Notification mismatch; see '+str(out))
    print('Finished',out)


if __name__=='__main__':
    main()
