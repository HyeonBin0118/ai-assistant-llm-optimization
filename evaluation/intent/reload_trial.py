"""V20. Factorial comparison of pool size and post-commit reload, fixture router only."""
from contextlib import ExitStack
from datetime import timezone, timedelta
import json
from pathlib import Path
from statistics import median
import time
from unittest.mock import patch

from sqlalchemy import create_engine, event
from sqlalchemy.orm import Session, sessionmaker
from evaluation.intent.postgres_trial import isolated, lab


def measure(url, idx, size, fast, matched=True, n=480):
    schema='round_'+str(int(idx))
    if url is not None:
        admin=create_engine(url)
        try:
            with admin.begin() as con:
                con.exec_driver_sql('CREATE SCHEMA '+schema)
        finally:
            admin.dispose()
    samples={k:[] for k in ('connect','commit','refresh','insert')}
    def elapsed(k,start):
        samples[k].append(1000*(time.perf_counter()-start))

    class TrialSession(Session):
        def commit(self):
            self.measured=any(x.__tablename__ in ('expenses','todos','schedules') for x in self.new)
            start=time.perf_counter()
            super().commit()
            if self.measured:
                elapsed('commit',start)

        def refresh(self,obj,*a,**kw):
            if not getattr(self,'measured',False):
                return super().refresh(obj,*a,**kw)
            if fast:
                # Only the known fields of these just-inserted fixture rows are used.
                assert obj.id is not None
                return
            start=time.perf_counter()
            super().refresh(obj,*a,**kw)
            elapsed('refresh',start)

    def factory(*args,**kwargs):
        opts=dict(pool_size=size,max_overflow=0,pool_timeout=10)
        if url is None:
            db=create_engine(*args,**kwargs,**opts)
        else:
            db=create_engine(url,**opts,connect_args={'options':'-c search_path='+schema+' -c timezone=Asia/Seoul'})
        with ExitStack() as pool:
            for _ in range(size):
                pool.enter_context(db.connect())
        original=db.connect
        def connect():
            start=time.perf_counter()
            con=original()
            # Only include HTTP worker threads, excluding setup and verification.
            if lab.threading.current_thread() is not lab.threading.main_thread():
                elapsed('connect',start)
            return con
        db.connect=connect

        @event.listens_for(db,'before_cursor_execute')
        def before(conn,cursor,stmt,params,ctx,many):
            ctx.t0=time.perf_counter()

        @event.listens_for(db,'after_cursor_execute')
        def after(conn,cursor,stmt,params,ctx,many):
            if stmt.lstrip().upper().startswith('INSERT INTO') and 'users' not in stmt:
                elapsed('insert',ctx.t0)
        return db

    def sessions(engine):
        return sessionmaker(engine,class_=TrialSession,expire_on_commit=not fast)
    with patch.object(lab,'create_engine',factory), patch.object(lab,'sessionmaker',sessions):
        result=lab.run('V16',8,n=n,matched=matched)
    assert len(samples['insert'])==len(samples['commit'])==result['saved']
    assert len(samples['refresh'])==(0 if fast else result['saved'])
    assert result['correct']==n and samples['connect']
    if not matched:
        assert result['reminders']==n//6 and result['saved']==n*2//3
    for k,values in samples.items():
        result[k+'_count']=len(values)
        result[k+'_avg_ms']=round(sum(values)/len(values),3) if values else None
        result[k+'_p95_ms']=round(sorted(values)[lab.ceil(len(values)*.95)-1],3) if values else None
    return dict(result,pool=size,skip_reload=fast,matched=matched,n=n)


def main():
    if not __debug__:
        raise RuntimeError('Assertions required')
    import psycopg
    zone=timezone(timedelta(hours=9))
    lab.START=lab.START.replace(tzinfo=zone)
    lab.ALARM=lab.ALARM.replace(tzinfo=zone)
    for t in (lab.MEETING,lab.REMINDER):
        lab.FIXTURES[t]['start_at']=lab.START
    lab.FIXTURES[lab.REMINDER]['notify_at']=lab.ALARM
    configs=[(5,False),(10,False),(5,True),(10,True)]
    plan=[(5,False,False,240),(5,True,False,240)]
    for order in ((0,1,3,2),(1,2,0,3),(2,3,1,0),(3,0,2,1)):
        plan.extend((*configs[i],True,480) for i in order)
    out=Path('v20-'+time.strftime('%Y%m%d-%H%M%S')+'.json')
    results=[]
    with isolated() as url:
        for i,params in enumerate(plan):
            row=measure(url,i,*params)
            results.append(row)
            print(i+1,'/',len(plan),'pool',row['pool'],'skip_reload',row['skip_reload'],
                  'RPS',row['rps'],'p95',row['p95'],'correct',row['correct'],flush=True)
    with out.open('x',encoding='utf8') as f:
        json.dump(results,f,indent=2)
    for size,fast in configs:
        group=[x for x in results if x['matched'] and (x['pool'],x['skip_reload'])==(size,fast)]
        print(size,fast,{k:round(median(x[k] for x in group),3) for k in ('rps','p95','connect_avg_ms','commit_avg_ms')})
    print('Finished',out)


if __name__=='__main__':
    main()
