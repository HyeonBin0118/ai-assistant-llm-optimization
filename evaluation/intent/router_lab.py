"""V17 isolated FastAPI /input regression. Run in its own process only.
Use synthetic data only. No external services, microphone or persistent database.
Only synthetic saves are exercised. The preview and confirmation UI are excluded.
"""
import sys
import time
import tempfile
import statistics
import threading
import socket
from contextlib import contextmanager
from types import ModuleType, SimpleNamespace
from unittest.mock import patch
from pathlib import Path
from datetime import datetime
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from math import ceil
import httpx
import uvicorn
from fastapi import FastAPI, Header
from sqlalchemy import create_engine, String
from sqlalchemy.orm import declarative_base, sessionmaker
from app.schemas.input import ClassificationResult
from evaluation.intent.benchmark_preflight import v16, v2

START = datetime(2026,12,25,15)
ALARM = datetime(2026,12,25,14,30)
REMINDER = "내일 오후 3시 회의 30분 전에 알려줘"
MEETING = "내일 오후 3시에 회의 있어"
ASK = "내일 오후 3시에 회의 있어?"
COST = "커피 4500원 지출"
TASK = "책 읽기"
UNKNOWN = "오늘 일정 있어"
FIXTURES = {
    REMINDER:dict(category="schedule",title="회의",start_at=START,notify_at=ALARM),
    MEETING:dict(category="schedule",title="회의",start_at=START),
    COST:dict(category="expense",item="커피",amount=4500),
    TASK:dict(category="todo",content=TASK),
}
WORK = [(t,x["category"]) for t,x in FIXTURES.items()]+[(ASK,"query"),(UNKNOWN,"clarify")]


def module(name,**fields):
    m=ModuleType(name)
    vars(m).update(fields)
    return m


@contextmanager
def serve(path, version, wal=False):
    base=declarative_base()
    engine=create_engine("sqlite:///"+Path(path).as_posix(),connect_args={"check_same_thread":False,"timeout":10})
    if wal:
        with engine.connect() as con:
            assert con.exec_driver_sql("PRAGMA journal_mode=WAL").scalar()=="wal"
    Session=sessionmaker(engine)
    def get_db():
        with Session() as db:
            yield db
    def owner(x_fixture_user:int=Header(...)):
        return SimpleNamespace(id=x_fixture_user)
    def classify(t,db=None):
        return ClassificationResult(**FIXTURES.get(t,dict(category="todo",content=t)))
    def decide(t,_client):
        action=v16(t)
        return "save" if action in ("direct","preview") else "query" if action=="query" else "clarify"
    # The benchmark sends pre-approved save fixtures. Never use as a service.
    mocks={
        "app.database":module("database",Base=base),
        "app.config":module("config",settings=SimpleNamespace(hybrid_intent=version in ("V16","V21"),
                                                 snapshot_insert=version=="V21",mock_llm=True)),
        "app.core.deps":module("deps",get_db=get_db,get_current_user=owner),
        "app.services.llm_classifier":module("llm",classify=classify),
        "app.services.rag_service":module("rag",client=None,classify_intent=v2,
                                          get_embedding=None,rag_query=lambda *a:"fixture"),
        "pgvector.sqlalchemy":module("pgvector.sqlalchemy",Vector=String),
    }
    # Fresh router and ORM classes per database; no live imports of app settings.
    with patch.dict(sys.modules,mocks):
        from app.routers import input as router
        from app.models.user import User
        from app.models.schedule import Schedule
        from app.models.expense import Expense
        from app.models.todo import Todo
        router.resolve=decide
        router._save_embedding=lambda *a:None
        base.metadata.create_all(engine)
        with Session.begin() as db:
            db.add_all([User(id=i,email=f"fixture{i}@example.invalid",hashed_password="disabled") for i in range(1,51)])
        app=FastAPI()
        app.include_router(router.router)
        with socket.socket() as sock:
            sock.bind(("127.0.0.1",0))
            server=uvicorn.Server(uvicorn.Config(app,log_level="error",access_log=False,lifespan="off"))
            thread=threading.Thread(target=server.run,kwargs={"sockets":[sock]},daemon=True)
            thread.start()
            try:
                for _ in range(500):
                    if server.started:
                        break
                    if not thread.is_alive():
                        raise RuntimeError("startup failed")
                    time.sleep(.01)
                if not server.started:
                    raise TimeoutError("test server")
                yield "http://127.0.0.1:"+str(sock.getsockname()[1]),Session,dict(schedule=Schedule,expense=Expense,todo=Todo)
            finally:
                server.should_exit=True
                thread.join(10)
                engine.dispose()


def run(version,clients,n=240,matched=False,wal=False):
    work=[(COST,'expense'),(TASK,'todo'),(ASK,'query')] if matched else WORK
    with tempfile.TemporaryDirectory() as tmp,serve(Path(tmp)/"test.sqlite",version,wal) as (url,Session,models):
        with httpx.Client(base_url=url,trust_env=False,timeout=15) as client:
            def request(i):
                t,want=work[i%len(work)]
                uid=1+i%50
                start=time.perf_counter()
                res=client.post("/input",json={"text":t},headers={"x-fixture-user":str(uid)})
                ms=1000*(time.perf_counter()-start)
                if res.status_code==422 and "명확히" in res.json().get("detail",""):
                    return (ms,uid,t,want,"clarify",0,422)
                res.raise_for_status()
                body=res.json()
                return (ms,uid,t,want,body["category"],body["saved_id"],res.status_code)
            with ThreadPoolExecutor(max_workers=clients) as pool:
                start=time.perf_counter()
                rows=list(pool.map(request,range(n)))
                elapsed=time.perf_counter()-start
        seen=set()
        with Session() as db:
            for _,uid,t,want,got,ident,_ in rows:
                if got not in models:
                    assert not ident
                    continue
                assert (got,ident) not in seen
                seen.add((got,ident))
                obj=db.get(models[got],ident)
                assert obj and obj.user_id==uid
                if got=="schedule":
                    assert obj.title=="회의" and obj.start_at==START and obj.notify_at==FIXTURES[t].get("notify_at")
                if got=="expense":
                    assert obj.item=="커피" and obj.amount==4500
                if got=="todo":
                    assert obj.content==t
            assert sum(db.query(m).count() for m in models.values())==len(seen)
        ms=sorted(x[0] for x in rows)
        result=dict(rps=round(n/elapsed,1),p50=round(statistics.median(ms),2),
              p95=round(ms[ceil(.95*n)-1],2),correct=sum(w==g for _,_,_,w,g,_,_ in rows),
              http200=sum(x[-1]==200 for x in rows),saved=len(seen),
              reminders=sum(t==REMINDER and got=="schedule" for _,_,t,_,got,_,_ in rows))
        if matched:
            assert result["saved"]==2*n//3 and result["correct"]==n and result["http200"]==n
        return result


if __name__=="__main__":
    for c in (1,8):
        for version in ("V2","V16"):
            print(version,c,run(version,c),flush=True)
    configs=[("V2",False),("V16",False),("V16",True)]
    for k in range(3):
        for v,w in configs[k:]+configs[:k]:
            print("matched",k,v,w,run(v,8,matched=True,wal=w),flush=True)
