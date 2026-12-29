"""V21/22. Paired, paced /input test with one DB/schema per arm. Run standalone."""
import json
import random
import time
import threading
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from datetime import timedelta, timezone
from math import ceil
from pathlib import Path
from unittest.mock import patch

import httpx
from sqlalchemy import create_engine, event
from evaluation.intent.postgres_trial import lab, isolated


def trial(url, version, seconds=300, users=50, ramp=2):
    counts=Counter()
    lock=threading.Lock()
    schema={'V16':'original','V21':'snapshot'}[version]
    if url is not None:
        admin=create_engine(url)
        try:
            with admin.begin() as conn:
                conn.exec_driver_sql('CREATE SCHEMA '+schema)
        finally:
            admin.dispose()

    def factory(*args,**kwargs):
        opts=dict(pool_size=5,max_overflow=0,pool_timeout=10)
        if url is None:
            engine=create_engine(*args,**kwargs,**opts)
        else:
            engine=create_engine(url,**opts,connect_args={
                'options':'-c search_path='+schema+' -c timezone=Asia/Seoul'})
        @event.listens_for(engine,'before_cursor_execute')
        def count(conn,cursor,stmt,params,ctx,many):
            if threading.current_thread() is not threading.main_thread():
                with lock:
                    counts[stmt.strip().split()[0].upper()]+=1
        return engine

    def send(uid):
        rng=random.Random(42+uid)
        log=[]
        deadline=start+seconds
        time.sleep(max(0,start+(uid-1)/ramp-time.perf_counter()))
        while time.perf_counter()<deadline:
            t,want=lab.WORK[(uid-1+len(log))%len(lab.WORK)]
            before=time.perf_counter()
            got='error'
            ident=0
            try:
                res=client.post('/input',json={'text':t},headers={'x-fixture-user':str(uid)})
                body=res.json()
                if res.status_code==422 and '명확히' in body.get('detail',''):
                    got='clarify'
                elif res.status_code==200:
                    got=body['category']
                    ident=body['saved_id']
            except (httpx.HTTPError,KeyError,ValueError):
                pass
            log.append((int((before-start)//60),1000*(time.perf_counter()-before),
                        uid,t,want,got,ident))
            time.sleep(max(0,min(deadline-time.perf_counter(),rng.uniform(1,3))))
        return log

    def summary(rows):
        latency=sorted(r[1] for r in rows)
        return dict(n=len(rows),correct=sum(r[4]==r[5] for r in rows),
                    p95_ms=round(latency[ceil(.95*len(rows))-1],2),
                    p50_ms=round(latency[ceil(.50*len(rows))-1],2),
                    errors=sum(r[5]=='error' for r in rows))

    with lab.tempfile.TemporaryDirectory() as tmp, patch.object(lab,'create_engine',factory), lab.serve(
            Path(tmp)/'trial.sqlite',version) as (addr,Session,models):
        with httpx.Client(base_url=addr,trust_env=False,timeout=15) as client:
            start=time.perf_counter()
            with ThreadPoolExecutor(max_workers=users) as pool:
                tasks=[pool.submit(send,i+1) for i in range(users)]
                while not all(f.done() for f in tasks):
                    time.sleep(min(10,seconds))
                    print(version,'seconds',round(time.perf_counter()-start),flush=True)
                rows=[r for f in tasks for r in f.result()]
        seen=set()
        alarms=0
        with Session() as db:
            dbrows={(k,o.id):o for k,m in models.items() for o in db.query(m).all()}
            for _,_,uid,t,want,got,ident in rows:
                if got not in models:
                    assert not ident
                    continue
                key=(got,ident)
                assert key not in seen
                seen.add(key)
                obj=dbrows[key]
                assert obj.user_id==uid
                expected=lab.FIXTURES[t]
                if got=='schedule':
                    assert (obj.title,obj.start_at,obj.notify_at)==(
                        expected['title'],expected['start_at'],expected.get('notify_at'))
                    alarms+=int(obj.notify_at is not None)
                elif got=='expense':
                    assert obj.item==expected['item'] and obj.amount==expected['amount']
                else:
                    assert obj.content==expected['content']
            assert seen==set(dbrows)
        def details(batch):
            # Break down by the expected action, even if a response fails.
            info=summary(batch)
            info['by_action']={k:summary([r for r in batch if r[4]==k])
                               for k in sorted({r[4] for r in batch})}
            return info
        return dict(version=version,seconds=seconds,users=users,sql=dict(counts),
                    saved=len(seen),alarms=alarms,total=details(rows),
                    minutes=[details([r for r in rows if r[0]==m]) for m in sorted(set(r[0] for r in rows))])


def main(reverse=False):
    if not __debug__:
        raise RuntimeError('Assertions required')
    import psycopg
    tz=timezone(timedelta(hours=9))
    for t in (lab.MEETING,lab.REMINDER):
        lab.FIXTURES[t]['start_at']=lab.START.replace(tzinfo=tz)
    lab.FIXTURES[lab.REMINDER]['notify_at']=lab.ALARM.replace(tzinfo=tz)
    order=('V21','V16') if reverse else ('V16','V21')
    out=Path(('v22-' if reverse else 'v21-')+time.strftime('%Y%m%d-%H%M%S')+'.json')
    results=[]
    with isolated() as url:
        for v in order:
            row=trial(url,v)
            results.append(row)
            print(v,row['total'],row['sql'],flush=True)
            out.write_text(json.dumps(results,indent=2),encoding='utf8')
    print('Finished',out)


if __name__=='__main__':
    main()