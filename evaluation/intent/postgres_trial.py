"""V19: temporary PostgreSQL for the V17/18 fixture router. No app DB or API key."""
import json
import os
from pathlib import Path
import secrets
import subprocess
import sys
import time
from contextlib import contextmanager
from datetime import timezone, timedelta
from unittest.mock import patch
from sqlalchemy import create_engine, event, URL
from evaluation.intent import router_lab as lab


def docker(*args, env=None, timeout=60):
    return subprocess.run(['docker', '--context', 'desktop-linux', *args],
                          env=env, check=True, timeout=timeout,
                          stdout=subprocess.PIPE, text=True).stdout.strip()


@contextmanager
def isolated():
    print("Checking local Docker Desktop...")
    docker('version','--format','{{.Server.Version}}')
    password=secrets.token_hex(24)
    name='intent-v19-'+secrets.token_hex(6)
    print("Starting disposable postgres:16 (Docker may download the image)...")
    cid=docker('run','--rm','-d','--name',name,'--tmpfs','/var/lib/postgresql/data:rw,size=512m',
               '-p','127.0.0.1::5432','-e','POSTGRES_PASSWORD','-e','POSTGRES_DB=trial',
               'postgres:16',env=dict(os.environ,POSTGRES_PASSWORD=password),timeout=600)
    try:
        host,port=docker('port',cid,'5432/tcp').split(':')
        if host!='127.0.0.1':
            raise RuntimeError("Unexpected host")
        for _ in range(90):
            try:
                docker('exec',cid,'pg_isready','-h','127.0.0.1','-U','postgres','-d','trial')
                break
            except subprocess.CalledProcessError:
                time.sleep(1)
        else:
            raise TimeoutError('PostgreSQL readiness')
        yield URL.create('postgresql+psycopg',username='postgres',password=password,
                         host=host,port=int(port),database='trial')
    finally:
        print('Removing only the temporary container',name)
        docker('stop','-t','3',cid)


def measure(url, idx, version, clients, matched, size):
    schema='run_'+str(int(idx))
    admin=create_engine(url)
    try:
        with admin.begin() as conn:
            conn.exec_driver_sql('CREATE SCHEMA '+schema)
    finally:
        admin.dispose()
    timings=[]
    def factory(*args,**kwargs):
        db=create_engine(url,pool_size=size,max_overflow=0,pool_timeout=10,
                         connect_args={'options':'-c search_path='+schema+' -c timezone=Asia/Seoul'})
        @event.listens_for(db,'before_cursor_execute')
        def before(conn,cursor,stmt,params,ctx,many):
            ctx.t0=time.perf_counter()
        @event.listens_for(db,'after_cursor_execute')
        def after(conn,cursor,stmt,params,ctx,many):
            if stmt.lstrip().upper().startswith('INSERT INTO') and 'users' not in stmt:
                timings.append((time.perf_counter()-ctx.t0)*1000)
        return db
    with patch.object(lab,'create_engine',factory):
        result=lab.run(version,clients,matched=matched)
    assert len(timings)==result['saved']
    return dict(result,insert_avg_ms=round(sum(timings)/len(timings),3),
                version=version,clients=clients,matched=matched,pool=size)


def main():
    if not __debug__:
        raise RuntimeError("Enable Python assertions")
    import psycopg
    zone=timezone(timedelta(hours=9))
    lab.START=lab.START.replace(tzinfo=zone)
    lab.ALARM=lab.ALARM.replace(tzinfo=zone)
    for t in (lab.MEETING,lab.REMINDER):
        lab.FIXTURES[t]['start_at']=lab.START
    lab.FIXTURES[lab.REMINDER]['notify_at']=lab.ALARM
    plan=[('V2',8,False,5),('V16',8,False,5)]
    variants=[('V2',8,True,5),('V16',8,True,5),('V16',8,True,10)]
    for i in range(3):
        plan.extend(variants[i:]+variants[:i])
    results=[]
    out=Path('v19-'+time.strftime('%Y%m%d-%H%M%S')+'.json')
    with isolated() as url:
        for i,scenario in enumerate(plan):
            row=measure(url,i,*scenario)
            print(i+1,'/',len(plan),row,flush=True)
            results.append(row)
    with out.open('x',encoding='utf8') as f:
        json.dump(results,f,indent=2)
    print('Finished',out)


if __name__=='__main__':
    main()


