"""V13. One local, temporary SQLite database per run. Synthetic data only."""
import sqlite3
import tempfile
import threading
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from contextlib import closing
from pathlib import Path


def setup(path):
    with closing(sqlite3.connect(path)) as db, db:
        db.executescript("""
        CREATE TABLE pending(id INTEGER PRIMARY KEY, owner TEXT, session TEXT,
            body TEXT, made INTEGER, state TEXT);
        CREATE TABLE records(request INTEGER PRIMARY KEY, owner TEXT, body TEXT);
        """)
        db.executemany("INSERT INTO pending VALUES (?, 'A', 'S', ?, 100, 'new')",
                       [(i, 'synthetic-'+str(i)) for i in range(1,9)])


def decide(path,ident,user,session,now,yes,fail=False):
    with closing(sqlite3.connect(path,timeout=5)) as db, db:
        db.execute("BEGIN IMMEDIATE")
        row=db.execute("SELECT body,made,state FROM pending WHERE id=? AND owner=? AND session=?",
                       (ident,user,session)).fetchone()
        if not row or row[2]!='new' or now<row[1]:
            return 'reject'
        state='expired' if now-row[1]>300 else ('saved' if yes is True else 'cancelled')
        db.execute("UPDATE pending SET state=? WHERE id=?", (state,ident))
        if state=='saved':
            if fail:
                raise RuntimeError('simulated interruption before insert')
            db.execute("INSERT INTO records VALUES (?,?,?)",(ident,user,row[0]))
        return state


def run():
    with tempfile.TemporaryDirectory() as tmp:
        path=Path(tmp)/'trial.db'
        setup(path)
        for ident,count in enumerate((2,8,32),1):
            barrier=threading.Barrier(count,timeout=10)
            def worker(i):
                barrier.wait()
                return decide(path,ident,'A','S',101,True)
            with ThreadPoolExecutor(max_workers=count) as pool:
                outcomes=Counter(pool.map(worker,range(count)))
            assert outcomes=={'saved':1,'reject':count-1}
            print(count,dict(outcomes))
        assert decide(path,4,'B','S',101,True)=='reject'
        assert decide(path,4,'A','Z',101,True)=='reject'
        assert decide(path,4,'A','S',101,False)=='cancelled'
        assert decide(path,4,'A','S',102,True)=='reject'
        assert decide(path,5,'A','S',401,True)=='expired'
        assert decide(path,6,'A','S',400,True)=='saved'
        try:
            decide(path,7,'A','S',101,True,fail=True)
        except RuntimeError:
            pass
        else:
            raise AssertionError('missing injected error')
        assert decide(path,7,'A','S',102,True)=='saved'
        assert decide(path,8,'A','S',99,True)=='reject'
        with closing(sqlite3.connect(path)) as db:
            result=db.execute("SELECT * FROM records ORDER BY request").fetchall()
            assert result==[(i,'A','synthetic-'+str(i)) for i in (1,2,3,6,7)]
            print('verified',len(result),'records')


if __name__=='__main__':
    run()
